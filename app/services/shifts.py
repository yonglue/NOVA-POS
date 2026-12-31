"""收银班次生命周期：开班、现金流动、关班锁定。

每个收银员固定自己的钱箱：同一 operator 最多一个 OPEN 班次，多人可同时开班。
POS 第一笔交易会兜底自动开本人的班，
避免收银员忘点“开班”导致单据没有班次归属；正式交接仍应在日结页填期初备用金。
"""
from __future__ import annotations

import json
import logging
from datetime import datetime, timedelta
from typing import Optional

from fastapi import HTTPException
from sqlalchemy import and_, func, or_, update
from sqlalchemy.exc import IntegrityError
from sqlmodel import Session, select

from app.models import (
    CashMovement,
    CashRegisterSession,
    Client,
    ClientPaymentAllocation,
    ClientPaymentRecord,
    Order,
    OrderRefundRecord,
    _VENEZUELA_TZ,
)
from app.services import fx
from app.services.audit import audit_detail, log_action
from app.services.devices import assert_device_ready
from app.services.refund_math import refund_breakdown
from app.services.shift_summary import compute_period_summary
from app.utils.formatting import format_money_ve
from app.terminal import (
    current_device_id,
    current_device_register_code,
    current_terminal_id,
    current_terminal_label,
    terminal_is_override,
)

logger = logging.getLogger(__name__)

TIME_FORMATS = ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M")

# 班中现金动作分类：既用于界面选择，也用于审计与后续全局流水筛选。
MOVEMENT_CATEGORY_LABELS = {
    "OPENING_FLOAT": "Reposición de fondo",
    "WITHDRAWAL": "Retiro de efectivo",
    "DEPOSIT": "Depósito en caja fuerte",
    "CHANGE": "Vuelto",
    "ADJUSTMENT": "Ajuste",
    "EXPENSE": "Gasto",
    "OTHER": "Otro",
}
MOVEMENT_CATEGORIES = tuple(MOVEMENT_CATEGORY_LABELS)


def movement_category_label(category: str) -> str:
    return MOVEMENT_CATEGORY_LABELS.get((category or "").strip().upper(), "Otro")


def now_ve() -> datetime:
    return datetime.now(_VENEZUELA_TZ).replace(tzinfo=None)


def format_ve(value: datetime) -> str:
    return value.strftime("%Y-%m-%d %H:%M:%S")


def close_boundary(value: datetime) -> datetime:
    """关账截止时刻：向上取整到整秒，落库与汇总共用这一个值。

    `closed_at` 只存到秒。如果签账时用带微秒的当前时刻、事后重算用截断后的
    `closed_at`，同一秒内成交的单就会在重算里被漏掉，差异恰好等于那张票。
    取整到下一秒、再用同一个值写库和算账，两次结果才必然一致。
    """
    if value.microsecond:
        return value.replace(microsecond=0) + timedelta(seconds=1)
    return value


def parse_ve(value: Optional[str]) -> Optional[datetime]:
    if not value:
        return None
    for fmt in TIME_FORMATS:
        try:
            return datetime.strptime(value, fmt)
        except ValueError:
            continue
    return None


def get_open_shift(
    session: Session,
    operator: Optional[str] = None,
    terminal_id: Optional[str] = None,
) -> Optional[CashRegisterSession]:
    """当前 OPEN 班次。

    一抽屉一人：传入 operator 时只返回该账号自己的 OPEN 班次；再传 terminal_id
    （或请求上下文里带了 X-Terminal-Id）时，只认该终端的钱箱，两个终端不会共用
    同一个抽屉。terminal_id 为空的历史班次对所有终端可见，避免升级后卡死。
    """
    tid = current_terminal_id() if terminal_id is None else terminal_id
    query = select(CashRegisterSession).where(CashRegisterSession.status == "OPEN")
    if operator:
        query = query.where(CashRegisterSession.operator == operator)
    if tid:
        query = query.where(
            or_(
                CashRegisterSession.terminal_id == tid,
                CashRegisterSession.terminal_id == "",
            )
        )
    return session.exec(query.order_by(CashRegisterSession.id.desc())).first()


def get_open_shift_for_operator(
    session: Session,
    operator: str,
) -> Optional[CashRegisterSession]:
    """该账号在任何终端上的 OPEN 班次（用于开班去重，查询当前班次仍按终端走）。"""
    return session.exec(
        select(CashRegisterSession)
        .where(
            CashRegisterSession.status == "OPEN",
            CashRegisterSession.operator == operator,
        )
        .order_by(CashRegisterSession.id.desc())
    ).first()


def _create_shift(
    session: Session,
    actor_name: str,
    opening_float_usd: float = 0.0,
    opening_float_bs: float = 0.0,
    notes: str = "",
    auto: bool = False,
    operator_name: Optional[str] = None,
    pending_float: Optional[bool] = None,
    terminal_id: Optional[str] = None,
    terminal_label: Optional[str] = None,
    counted: Optional[bool] = None,
    handover_from_id: Optional[int] = None,
) -> CashRegisterSession:
    assert_device_ready()
    rate = float(fx.get_effective_rate(session=session).rate)
    opened = now_ve()
    pending = auto if pending_float is None else bool(pending_float)
    tid = current_terminal_id() if terminal_id is None else terminal_id
    from app.services.store_context import safe_terminal_attribution

    store_id, ledger_id = safe_terminal_attribution(session)
    shift = CashRegisterSession(
        store_id=store_id,
        ledger_id=ledger_id,
        opened_at=format_ve(opened),
        closed_at=None,
        status="OPEN",
        opened_by=actor_name,
        operator=operator_name or actor_name,
        terminal_id=tid or "",
        terminal_label=(current_terminal_label() if terminal_label is None else terminal_label) or "",
        bcv_rate_snapshot=rate,
        opening_float_usd=max(0.0, float(opening_float_usd or 0)),
        opening_float_bs=max(0.0, float(opening_float_bs or 0)),
        opened_automatically=auto,
        opening_float_pending=pending,
        opening_counted=(not pending) if counted is None else bool(counted),
        handover_from_id=handover_from_id,
        notes=notes or ("Apertura automática; fondo de caja pendiente" if auto else ""),
    )
    session.add(shift)
    session.flush()

    if current_device_id() and terminal_is_override():
        log_action(
            session,
            operator_name or actor_name,
            "system",
            "TERMINAL_OVERRIDE",
            audit_detail(
                'Equipo {v} vinculado a {v2} abrió caja con terminal explícito {tid}',
                v=current_device_id(),
                v2=current_device_register_code() or '-',
                tid=tid,
            ),
        )

    # 审计批次4.12 #11：终端号来自客户端，无法强校验；退而求其次做检测——
    # 同一操作员一个营业日内在 ≥3 个不同终端开过班时留审计告警，
    # 供店长识别伪造终端号拆散日结的行为。
    try:
        day = (shift.opened_at or "")[:10]
        if day and tid:
            distinct = session.exec(
                select(func.count(func.distinct(CashRegisterSession.terminal_id))).where(
                    CashRegisterSession.operator == (operator_name or actor_name),
                    CashRegisterSession.terminal_id != "",
                    func.substr(CashRegisterSession.opened_at, 1, 10) == day,
                )
            ).one()
            if int(distinct or 0) >= 3:
                log_action(
                    session,
                    operator_name or actor_name,
                    "system",
                    "SHIFT_MULTI_TERMINAL_WARNING",
                    audit_detail(
                        'Caja abierta en 3+ terminales el {day}: terminal actual {tid}',
                        day=day,
                        tid=tid,
                    ),
                )
    except Exception:
        pass
    return shift


def reclaim_shift_terminal(
    session: Session,
    shift: CashRegisterSession,
    *,
    terminal_id: str,
    terminal_label: str = "",
    actor_name: str,
    actor_role: str = "system",
) -> CashRegisterSession:
    """把本账号开在别的终端上的 OPEN 抽屉认领到当前终端。

    场景：终端号存在浏览器 localStorage，换源/清缓存/换浏览器后重开会拿到
    新终端号，旧抽屉就成了「看得见（管理列表）但用不了（POS 判定未开班）」
    的孤儿。收银员明确点「认领」后才执行，并写审计留痕。
    """
    if shift.status != "OPEN":
        raise HTTPException(status_code=409, detail="Solo se puede reclamar una caja abierta.")
    tid = (terminal_id or "").strip()
    if not tid:
        raise HTTPException(status_code=400, detail="No se pudo identificar este terminal.")
    old_tid = (shift.terminal_id or "").strip()
    if old_tid == tid:
        return shift
    shift.terminal_id = tid
    shift.terminal_label = (terminal_label or "").strip()
    session.add(shift)
    log_action(
        session,
        actor_name,
        actor_role,
        "SHIFT_TERMINAL_RECLAIM",
        audit_detail(
            'Caja #{id} reclamada por el terminal {tid} (antes: {v}); operador {operator}',
            id=shift.id,
            tid=tid,
            v=old_tid or '-',
            operator=shift.operator,
        ),
    )
    session.flush()
    return shift


def open_shift(
    session: Session,
    actor_name: str,
    opening_float_usd: float = 0.0,
    opening_float_bs: float = 0.0,
    notes: str = "",
    terminal_id: Optional[str] = None,
    terminal_label: Optional[str] = None,
) -> tuple[CashRegisterSession, bool]:
    """开班；同一账号已有 OPEN 班次时复用，绝不再开第二个抽屉。

    终端号是前端 localStorage 生成的，换浏览器/换访问地址就会变；如果只按
    (operator, terminal_id) 去重，同一个收银员能在不同终端上无限开钱箱，
    期初备用金也会重复入账。这里改为按 operator 全局去重：
    - 同一终端：原样返回已有班次（接口幂等，双击不会开两个）；
    - 不同终端：409 明确告知钱箱开在哪个终端，必须先关再开。
    """
    assert_device_ready()
    existing = get_open_shift_for_operator(session, actor_name)
    if existing:
        tid = current_terminal_id() if terminal_id is None else terminal_id
        if existing.terminal_id and tid and existing.terminal_id != tid:
            raise HTTPException(
                status_code=409,
                detail=(
                    f"Ya tiene una caja abierta en otro terminal (#{existing.id}). "
                    "Ciérrela antes de abrir otra."
                ),
            )
        return existing, False
    try:
        return (
            _create_shift(
                session,
                actor_name,
                opening_float_usd,
                opening_float_bs,
                notes,
                terminal_id=terminal_id,
                terminal_label=terminal_label,
                counted=True,
            ),
            True,
        )
    except IntegrityError:
        session.rollback()
        existing = get_open_shift_for_operator(session, actor_name)
        if existing:
            return existing, False
        raise


def open_shift_for_operator(
    session: Session,
    operator_name: str,
    actor_name: str,
    opening_float_usd: float = 0.0,
    opening_float_bs: float = 0.0,
    notes: str = "",
    terminal_id: Optional[str] = None,
    terminal_label: Optional[str] = None,
) -> tuple[CashRegisterSession, bool]:
    """管理员代指定收银员开班。

    钱箱归属 `operator_name`，`opened_by` 留实际执行管理员；期初备用金由
    代开人当场录入，因此不需要进入“待补”状态。
    """
    existing = get_open_shift_for_operator(session, operator_name)
    if existing:
        return existing, False
    try:
        return (
            _create_shift(
                session,
                actor_name,
                opening_float_usd,
                opening_float_bs,
                notes,
                auto=False,
                operator_name=operator_name,
                terminal_id=terminal_id,
                terminal_label=terminal_label,
                counted=True,
            ),
            True,
        )
    except IntegrityError:
        session.rollback()
        existing = get_open_shift_for_operator(session, operator_name)
        if existing:
            return existing, False
        raise


def ensure_open_shift(session: Session, actor_name: str) -> CashRegisterSession:
    """[已废弃] 兜底自动开班，仅供历史调用方/测试使用。

    正式流程必须由收银员点钞后调用 open_shift；POS 与客户收款已改为
    require_open_shift，没有开启的钱箱直接 409，不再静默建班次。
    """
    shift = get_open_shift(session, actor_name)
    if shift:
        return shift
    try:
        return _create_shift(session, actor_name, auto=True)
    except IntegrityError:
        session.rollback()
        shift = get_open_shift(session, actor_name)
        if shift:
            return shift
        raise


def _previous_closed_shift(
    session: Session, operator_name: str
) -> Optional[CashRegisterSession]:
    return session.exec(
        select(CashRegisterSession)
        .where(
            CashRegisterSession.operator == operator_name,
            CashRegisterSession.status == "CLOSED",
        )
        .order_by(CashRegisterSession.closed_at.desc(), CashRegisterSession.id.desc())
    ).first()


def ensure_daily_shift(session: Session, actor_name: str) -> CashRegisterSession:
    """[已废弃] 旧版“每日自动开班”入口，现等价于 require_open_shift。"""
    return require_open_shift(session, actor_name)


def simple_mode_shift_for_sale(session: Session, actor_name: str) -> Optional[CashRegisterSession]:
    """极简模式下的销售/收款钱箱：只认当日本人且仍为 OPEN 的班次。

    找不到返回 None（单据 shift_id 落空）；跨日遗留 OPEN 班次也不报错、
    不挂旧班次，避免极简模式被昨天没关的钱箱卡死。
    """
    from app.services.receivables import business_today

    shift = get_open_shift(session, actor_name)
    if shift is None or shift.status != "OPEN":
        return None
    if (shift.opened_at or "")[:10] != business_today().strftime("%Y-%m-%d"):
        return None
    return shift


def require_open_shift(session: Session, actor_name: str) -> CashRegisterSession:
    """取本人当前终端上已开启的钱箱；没有就 409，绝不自动建班次。

    自动开班会让期初现金凭空沿用上一班实盘，收银员从未点过钞，
    出了问题也追不到人。现在必须由收银员在开班时自己点清抽屉。

    顺带回收卡死的 CLOSING：上个关账进程被杀时班次停在 CLOSING，
    这里把超过两分钟的退回 OPEN，收银员不会因此用不了钱箱。
    """
    assert_device_ready()
    release_stale_closing(session, actor_name)
    shift = get_open_shift(session, actor_name)
    if shift is None:
        raise HTTPException(
            status_code=409,
            detail="Debe abrir la caja antes de operar (cuente el fondo inicial).",
        )
    return shift


def current_shift_for_sale(session: Session, actor_name: str) -> CashRegisterSession:
    """结账用的钱箱：必须是一个此刻确实还 OPEN 的班次。

    关账先把班次置 CLOSING 并提交。如果这一单在读到 OPEN 之后、入库之前
    正好撞上关账，这里复检库里的真实状态并拒绝，避免把单挂到已关的班次上
    （那种单签账时算不进、事后重算又冒出来）。收银员重新开班后即可重试。
    """
    shift = require_open_shift(session, actor_name)
    session.refresh(shift)
    if shift.status != "OPEN":
        raise HTTPException(
            status_code=409,
            detail="La caja se está cerrando. Abra la caja de nuevo e intente otra vez.",
        )
    return shift


def update_opening_float(
    session: Session,
    shift: CashRegisterSession,
    opening_float_usd: Optional[float],
    opening_float_bs: Optional[float],
    notes: Optional[str] = None,
) -> CashRegisterSession:
    if shift.status != "OPEN":
        raise HTTPException(status_code=409, detail="La caja ya está cerrada")
    if opening_float_usd is not None:
        shift.opening_float_usd = max(0.0, float(opening_float_usd))
    if opening_float_bs is not None:
        shift.opening_float_bs = max(0.0, float(opening_float_bs))
    if opening_float_usd is not None or opening_float_bs is not None:
        # 显式补录/修改期初即视为已确认钱箱底数，解除自动开班的待补状态。
        shift.opening_float_pending = False
    if notes is not None:
        shift.notes = notes
    session.add(shift)
    session.flush()
    return shift


def add_movement(
    session: Session,
    shift: CashRegisterSession,
    *,
    movement_type: str,
    amount: float,
    currency: str,
    exchange_rate: float,
    reference: str,
    notes: str,
    created_by: str,
    category: str = "",
) -> CashMovement:
    if shift.status != "OPEN":
        raise HTTPException(status_code=409, detail="La caja ya está cerrada")
    movement_type = (movement_type or "").upper()
    if movement_type not in ("CASH_IN", "CASH_OUT"):
        raise HTTPException(status_code=400, detail="Tipo de movimiento inválido")
    category = (category or "").strip().upper()
    if category and category not in MOVEMENT_CATEGORIES:
        raise HTTPException(status_code=400, detail="Categoría de movimiento inválida")
    currency = (currency or "USD").upper()
    if currency not in ("USD", "BS", "VES"):
        raise HTTPException(status_code=400, detail="Moneda inválida")
    if amount <= 0:
        raise HTTPException(status_code=400, detail="El monto debe ser positivo")

    movement = CashMovement(
        shift_id=shift.id,
        movement_type=movement_type,
        category=category,
        terminal_id=shift.terminal_id or current_terminal_id(),
        amount=float(amount),
        currency="BS" if currency in ("BS", "VES") else "USD",
        exchange_rate=float(exchange_rate or 0),
        reference=reference or "",
        notes=notes or "",
        created_by=created_by,
    )
    session.add(movement)
    session.flush()
    return movement


def list_movements(session: Session, shift: CashRegisterSession) -> list[CashMovement]:
    return session.exec(
        select(CashMovement)
        .where(CashMovement.shift_id == shift.id)
        .order_by(CashMovement.id.asc())
    ).all()


def build_shift_summary(
    session: Session,
    shift: CashRegisterSession,
    *,
    end_ve: Optional[datetime] = None,
) -> dict:
    start = parse_ve(shift.opened_at) or parse_ve(shift.closed_at) or now_ve()
    # 开着的班次不能把 closed_at（历史脏数据/自动默认值）当成截止时间，
    # 否则当天的销售、收款会全部落在窗口之外，汇总恒为 0。调用方传来的
    # end_ve 也不能截断 OPEN：开着的班次一直算到此刻。
    if shift.status == "OPEN":
        end = now_ve()
        if end <= start:
            end = start + timedelta(minutes=1)
    else:
        end = end_ve or parse_ve(shift.closed_at) or now_ve()
        if end <= start:
            end = now_ve()
        if end <= start:
            end = start + timedelta(minutes=1)
    # 已关班次的 USD 折算必须用关班时锁定的快照，不能用今天的汇率回算历史。
    if shift.status == "CLOSED" and float(shift.bcv_rate_snapshot or 0) > 0:
        rate = float(shift.bcv_rate_snapshot)
    else:
        rate = float(fx.get_effective_rate(session=session).rate)
    summary = compute_period_summary(
        session,
        start_ve=start,
        end_ve=end,
        fallback_rate=rate,
        expense_window="created_at",
        refund_mode="refund_records",
        shift_id=shift.id,
        opening_float_usd=shift.opening_float_usd,
        opening_float_bs=shift.opening_float_bs,
    )
    summary.update(
        {
            "shift_id": shift.id,
            "opened_at": shift.opened_at,
            "closed_at": shift.closed_at,
            "status": shift.status,
            "opened_by": shift.opened_by,
            "closed_by": shift.closed_by,
            "opened_automatically": bool(shift.opened_automatically),
            "opening_float_pending": bool(shift.opening_float_pending),
            "authorized_by": shift.authorized_by,
            "difference_reason": shift.difference_reason,
            "notes": shift.notes,
        }
    )
    return summary


SCOPE_DEFS = (
    ("fiscal", "Facturación"),
    ("detal", "Detal"),
    ("mayor", "Mayor"),
)


def build_scope_summary(
    session: Session,
    shift: CashRegisterSession,
    *,
    end_ve: Optional[datetime] = None,
) -> list[dict]:
    """Shared shift, module-level read-only subtotals.

    Facturación only sees fiscal orders. Detal/Mayor cierres stay their own
    channel; the Total row is the physical drawer that is actually closed.
    """
    start = parse_ve(shift.opened_at) or parse_ve(shift.closed_at) or now_ve()
    if shift.status == "OPEN":
        end = now_ve()
    else:
        end = end_ve or parse_ve(shift.closed_at) or now_ve()
    if end <= start:
        end = start + timedelta(minutes=1)

    # 回款按归属取：挂在本班的回款不看时间窗下边界；历史无班次的老数据只算给本人。
    pay_stmt = select(ClientPaymentRecord).where(
        ClientPaymentRecord.timestamp < end + timedelta(hours=4),
        ClientPaymentRecord.voided_at.is_(None),
    )
    if shift.id is not None:
        shift_operator = (getattr(shift, "operator", "") or "").strip()
        if shift_operator:
            pay_stmt = pay_stmt.where(
                or_(
                    ClientPaymentRecord.shift_id == shift.id,
                    and_(
                        ClientPaymentRecord.shift_id.is_(None),
                        ClientPaymentRecord.operator == shift_operator,
                        ClientPaymentRecord.timestamp >= start + timedelta(hours=4),
                    ),
                )
            )
        else:
            pay_stmt = pay_stmt.where(ClientPaymentRecord.shift_id == shift.id)
    else:
        pay_stmt = pay_stmt.where(
            ClientPaymentRecord.timestamp >= start + timedelta(hours=4)
        )
    payments = session.exec(pay_stmt).all()
    payment_ids = [p.id for p in payments if p.id is not None]
    allocations = (
        session.exec(
            select(ClientPaymentAllocation).where(
                ClientPaymentAllocation.payment_id.in_(payment_ids)
            )
        ).all()
        if payment_ids
        else []
    )
    allocation_order_ids = {a.order_id for a in allocations}
    order_channels = {}
    if allocation_order_ids:
        rows = session.exec(
            select(Order.id, Order.sales_channel, Order.sale_mode).where(
                Order.id.in_(allocation_order_ids)
            )
        ).all()
        for order_id, channel, sale_mode in rows:
            order_channels[order_id] = channel or sale_mode or "detal"

    post_sale_by_channel = {key: 0.0 for key, _ in SCOPE_DEFS}
    for allocation in allocations:
        channel = order_channels.get(allocation.order_id, "detal")
        if channel in post_sale_by_channel:
            post_sale_by_channel[channel] += float(allocation.amount_usd or 0)

    # 一次性拉取本班订单与退款，在内存按渠道分组，避免按 4 个维度重复查库。
    order_stmt = select(Order).where(
        Order.created_at < end,
        Order.status.notin_(["CANCELLED", "OPENING"]),
    )
    if shift.id is not None:
        # 与班次汇总同口径：归属优先，时间窗只兜底未绑定班次的老单。
        order_stmt = order_stmt.where(
            or_(
                Order.shift_id == shift.id,
                and_(Order.shift_id.is_(None), Order.created_at >= start),
            )
        )
    else:
        order_stmt = order_stmt.where(Order.created_at >= start)
    all_orders = session.exec(order_stmt).all()

    # 关键：退款按“退款发生班次”归属，不能再用本班订单 id 过滤。
    # 否则上一班开单、这一班退货时，退款会从 cierre 里凭空消失。
    refund_stmt = (
        select(OrderRefundRecord, Order)
        .join(Order, Order.id == OrderRefundRecord.order_id)
        .where(OrderRefundRecord.created_at < end)
    )
    if shift.id is not None:
        refund_stmt = refund_stmt.where(OrderRefundRecord.shift_id == shift.id)
    else:
        refund_stmt = refund_stmt.where(OrderRefundRecord.created_at >= start)
    all_refund_rows = session.exec(refund_stmt).all()

    result = []
    for key, label in (*SCOPE_DEFS, ("total", "Total")):
        if key == "total":
            orders = all_orders
            key_refunds = [refund for refund, _order in all_refund_rows]
        elif key == "fiscal":
            # Facturación 只统计税控正单；在税控收银台卖出的内部单
            # 虽然也记在 fiscal 渠道，但不属于这里的流水。
            orders = [
                o
                for o in all_orders
                if o.sales_channel == "fiscal" and o.document_kind == "FISCAL_INVOICE"
            ]
            key_refunds = [
                refund
                for refund, order in all_refund_rows
                if (order.sales_channel or order.sale_mode or "detal") == "fiscal"
                and order.document_kind == "FISCAL_INVOICE"
            ]
        else:
            orders = [o for o in all_orders if o.sales_channel == key]
            key_refunds = [
                refund
                for refund, order in all_refund_rows
                if (order.sales_channel or order.sale_mode or "detal") == key
            ]

        sales_usd = sum(float(o.total_usd or 0) for o in orders)
        sales_base_usd = sum(float(o.base_amount_usd or 0) for o in orders)
        paid_at_sale_usd = sum(float(getattr(o, "paid_at_sale_usd", 0) or 0) for o in orders)
        tickets = sum(1 for o in orders if o.status != "REFUNDED")

        refunds_usd = sum(float(r.refund_amount_usd or 0) for r in key_refunds)
        refund_base_usd = (
            float(refund_breakdown(session, key_refunds)["base"])
            if key_refunds
            else 0.0
        )
        returned_paid_usd = sum(float(r.returned_paid_usd or 0) for r in key_refunds)

        if key == "total":
            post_sale_usd = sum(float(p.amount_usd or 0) for p in payments)
        else:
            post_sale_usd = post_sale_by_channel[key]
        collected_usd = paid_at_sale_usd + post_sale_usd - returned_paid_usd
        result.append(
            {
                "key": key,
                "label": label,
                "sales_usd": round(sales_usd, 2),
                "sales_base_usd": round(sales_base_usd, 2),
                "refunds_usd": round(refunds_usd, 2),
                "refund_base_usd": round(refund_base_usd, 2),
                # 净销售额 = 不含税销售额 − 退货的不含税部分；允许负数，
                # 跨班退货时本班只显示一笔负数冲销。
                "net_sales_usd": round(sales_base_usd - refund_base_usd, 2),
                "collected_usd": round(collected_usd, 2),
                "tickets": tickets,
            }
        )
    return result


def apply_summary_to_shift(shift: CashRegisterSession, summary: dict) -> None:
    channels = summary["expected_cash_drawer"]
    totals = summary["summary"]
    shift.total_base_amount_usd = float(
        totals.get(
            "total_net_sales_usd",
            round(
                float(totals["total_sales_usd"])
                - float(totals["total_iva_usd"])
                - float(totals["total_igtf_usd"]),
                2,
            ),
        )
    )
    shift.total_iva_amount_usd = float(totals["total_iva_usd"])
    shift.total_igtf_amount_usd = float(totals["total_igtf_usd"])
    shift.total_revenue_usd = float(totals["total_sales_usd"])
    shift.bcv_rate_snapshot = float(summary["bcv_rate"])
    shift.system_cash_usd = float(channels["cashUsd"])
    shift.system_cash_bs = float(channels["cashBs"])
    shift.system_card_pos = float(channels["cardPos"])
    shift.system_biopago = float(channels["biopago"])
    shift.system_pago_movil = float(channels["pagoMovil"])
    shift.system_transfer_bs = float(channels["transfer"])
    shift.system_zelle = float(channels["zelle"])
    shift.system_usdt = float(channels["usdt"])


SNAPSHOT_VERSION = 1


def closed_snapshot(shift: CashRegisterSession) -> Optional[dict]:
    """已关班次冻结的展示快照；没有快照（旧数据）返回 None。"""
    raw = getattr(shift, "close_snapshot_json", None)
    if not raw:
        return None
    try:
        data = json.loads(raw)
    except (TypeError, ValueError):
        return None
    return data if isinstance(data, dict) else None


def closed_snapshot_summary(shift: CashRegisterSession) -> Optional[dict]:
    """已关班次回读冻结的 summary；旧数据无快照时返回 None 交给调用方兜底。"""
    snap = closed_snapshot(shift)
    if not snap:
        return None
    summary = snap.get("summary")
    if not isinstance(summary, dict):
        return None
    out = dict(summary)
    if snap.get("difference_usd") is not None:
        out.setdefault("difference_usd", snap["difference_usd"])
    out.setdefault("close_reason", snap.get("close_reason", "") or "")
    out.setdefault("no_arqueo", bool(snap.get("no_arqueo")))
    return out


def freeze_closed_snapshot(
    session: Session,
    shift: CashRegisterSession,
    summary: dict,
    *,
    difference_usd: Optional[float] = None,
) -> None:
    """关班时把展示所需数据冻结落库（方案 B：签过字就不再漂移）。

    审计页仍按当前单据重算并对比这份快照，属于显式核对，不走这里。
    """
    closed_at = parse_ve(shift.closed_at)
    try:
        scope_summary = build_scope_summary(session, shift, end_ve=closed_at)
    except Exception:
        logger.exception("关班快照：scope_summary 生成失败 shift_id=%s", shift.id)
        scope_summary = []
    receivable = session.exec(select(func.coalesce(func.sum(Client.debt), 0))).one()
    payload = {
        "version": SNAPSHOT_VERSION,
        "summary": summary,
        "scope_summary": scope_summary,
        "receivable_usd": round(float(receivable or 0), 2),
        "close_reason": getattr(shift, "close_reason", "") or "",
        "no_arqueo": (getattr(shift, "close_reason", "") or "") == "TRASPASO",
    }
    if difference_usd is not None:
        payload["difference_usd"] = round(float(difference_usd), 2)
    shift.close_snapshot_json = json.dumps(payload, ensure_ascii=False, default=str)


CLOSING_STALE_SECONDS = 120


def _require_closable(shift: CashRegisterSession) -> None:
    """只有 OPEN 的班次能关；正在关的给明确提示，不要"已关闭"。"""
    if shift.status == "CLOSING":
        raise HTTPException(status_code=409, detail="El turno se está cerrando")
    if shift.status != "OPEN":
        raise HTTPException(status_code=409, detail="La caja ya está cerrada")


def _claim_closing(session: Session, shift: CashRegisterSession) -> datetime:
    """两阶段关账第一步：原子占坑。

    用 CAS 把 status 从 OPEN 改成 CLOSING 并立即提交：别的收银会话的
    get_open_shift 马上看不到这个钱箱，新单不会再挂进来；同时只会有一个
    关账请求拿到 rowcount=1，另一个 409，不会重复结账。
    """
    boundary = close_boundary(now_ve())
    result = session.exec(
        update(CashRegisterSession)
        .where(
            CashRegisterSession.id == shift.id,
            CashRegisterSession.status == "OPEN",
        )
        .values(status="CLOSING", closed_at=format_ve(boundary))
    )
    session.commit()
    session.refresh(shift)
    if (result.rowcount or 0) != 1:
        if shift.status == "CLOSING":
            raise HTTPException(status_code=409, detail="El turno se está cerrando")
        raise HTTPException(status_code=409, detail="La caja ya está cerrada")
    return boundary


def _abort_closing(session: Session, shift: CashRegisterSession) -> None:
    """关账中途失败：退回 OPEN，别把班次卡在 CLOSING。"""
    session.rollback()
    session.refresh(shift)
    shift.status = "OPEN"
    shift.closed_at = None
    session.add(shift)
    session.commit()


def release_stale_closing(session: Session, operator: Optional[str] = None) -> int:
    """回收卡死的 CLOSING（进程被杀/断电留下的），返回修复条数。

    关账只在算完汇总、写完全部字段后才提交，所以卡住的班次一定没有
    写入过实盘数字，退回 OPEN 是安全的。
    """
    query = select(CashRegisterSession).where(CashRegisterSession.status == "CLOSING")
    if operator:
        query = query.where(CashRegisterSession.operator == operator)
    fixed = 0
    for row in session.exec(query).all():
        claimed = parse_ve(row.closed_at)
        if claimed is None or (now_ve() - claimed).total_seconds() >= CLOSING_STALE_SECONDS:
            row.status = "OPEN"
            row.closed_at = None
            session.add(row)
            fixed += 1
    if fixed:
        # 共享事务里绝不能 commit：POS 结账已在 prepare_order_items 里扣过
        # 库存/写流水，这里的 commit 会把半张订单永久提交。改由调用方
        # 在事务末尾统一 commit / 失败 rollback。
        session.flush()
    return fixed


def close_shift(
    session: Session,
    shift: CashRegisterSession,
    *,
    actor_name: str,
    actuals: dict[str, float],
    notes: str = "",
    authorized_by: str = "",
    difference_reason: str = "",
    operator_name: Optional[str] = None,
) -> tuple[CashRegisterSession, dict]:
    _require_closable(shift)
    if shift.opening_float_pending:
        raise HTTPException(
            status_code=409,
            detail="Registre el fondo de caja antes de cerrar el turno",
        )

    closed = _claim_closing(session, shift)
    try:
        summary = build_shift_summary(session, shift, end_ve=closed)
        apply_summary_to_shift(shift, summary)

        channels = summary["expected_cash_drawer"]
        rate = float(summary["bcv_rate"]) or 1.0
        difference_usd = 0.0
        for key, actual in actuals.items():
            system = float(channels.get(key, 0) or 0)
            diff = float(actual or 0) - system
            difference_usd += (
                diff / rate
                if key in ("cashBs", "cardPos", "biopago", "pagoMovil", "transfer")
                else diff
            )

        if abs(difference_usd) > 0.01 and not (authorized_by or "").strip():
            raise HTTPException(
                status_code=400,
                detail="Hay diferencia de caja: indique quién autoriza o el motivo",
            )

        shift.actual_cash_usd = float(actuals.get("cashUsd", 0))
        shift.actual_cash_bs = float(actuals.get("cashBs", 0))
        shift.actual_card_pos = float(actuals.get("cardPos", 0))
        shift.actual_biopago = float(actuals.get("biopago", 0))
        shift.actual_pago_movil = float(actuals.get("pagoMovil", 0))
        shift.actual_transfer_bs = float(actuals.get("transfer", 0))
        shift.actual_zelle = float(actuals.get("zelle", 0))
        shift.actual_usdt = float(actuals.get("usdt", 0))
        # 代关时钱箱仍归原收银员；operator 不因管理员操作而转移。
        shift.operator = operator_name or actor_name
        shift.closed_by = actor_name
        shift.authorized_by = (authorized_by or "").strip()
        shift.difference_reason = (difference_reason or "").strip()
        shift.opening_float_pending = False
        shift.notes = notes or ""
        shift.status = "CLOSED"
        freeze_closed_snapshot(session, shift, summary, difference_usd=difference_usd)
        session.add(shift)
        session.flush()
    except Exception:
        _abort_closing(session, shift)
        raise

    summary["difference_usd"] = round(difference_usd, 2)

    # 终端日结：关班成功后按「营业日 + 终端」重算当天那一行（幂等）。
    # 失败不能回滚已完成的关班——日结是派生数据，下次关班或手动重算会补上。
    try:
        from app.services.daily_settlement import rebuild_terminal_day

        day = (shift.opened_at or "")[:10]
        if day:
            rebuild_terminal_day(session, day, shift.terminal_id or "")
    except Exception:
        logger.exception("终端日结重算失败 shift_id=%s", shift.id)

    return shift, summary


CLOSE_REASON_TAKEOVER = "TRASPASO"


def force_close_shift(
    session: Session,
    shift: CashRegisterSession,
    *,
    actor_name: str,
    reason: str = "",
    operator_name: Optional[str] = None,
) -> tuple[CashRegisterSession, dict]:
    """坏机接管/后台强制关班：只冻结 X 截账快照，不做 arqueo。

    实盘字段保持 0 且 close_reason=TRASPASO，报告端据此显示「Cierre parcial」
    并隐藏 arqueo 栏位；同一抽屉最终只在新班次做一次实际清点。
    """
    _require_closable(shift)
    closed = _claim_closing(session, shift)
    try:
        summary = build_shift_summary(session, shift, end_ve=closed)
        apply_summary_to_shift(shift, summary)
        # 明确不是实盘：不写任何 actual_*，只保留系统 X 快照
        shift.actual_cash_usd = 0.0
        shift.actual_cash_bs = 0.0
        shift.actual_card_pos = 0.0
        shift.actual_biopago = 0.0
        shift.actual_pago_movil = 0.0
        shift.actual_transfer_bs = 0.0
        shift.actual_zelle = 0.0
        shift.actual_usdt = 0.0
        shift.operator = operator_name or shift.operator or actor_name
        shift.closed_by = actor_name
        shift.authorized_by = actor_name
        shift.difference_reason = (reason or "").strip()
        shift.opening_float_pending = False
        shift.close_reason = CLOSE_REASON_TAKEOVER
        shift.notes = (reason or "").strip() or "Cierre parcial por traspaso de equipo"
        shift.status = "CLOSED"
        freeze_closed_snapshot(session, shift, summary, difference_usd=None)
        session.add(shift)
        session.flush()
    except Exception:
        _abort_closing(session, shift)
        raise

    summary["difference_usd"] = None
    summary["close_reason"] = CLOSE_REASON_TAKEOVER
    summary["no_arqueo"] = True
    try:
        from app.services.daily_settlement import rebuild_terminal_day

        day = (shift.opened_at or "")[:10]
        if day:
            rebuild_terminal_day(session, day, shift.terminal_id or "")
    except Exception:
        logger.exception("终端日结重算失败 shift_id=%s", shift.id)
    return shift, summary


def takeover_shift(
    session: Session,
    source: CashRegisterSession,
    *,
    actor_name: str,
    actor_role: str = "system",
    terminal_id: str,
    terminal_label: str = "",
    opening_float_usd: float = 0.0,
    opening_float_bs: float = 0.0,
    notes: str = "",
) -> tuple[CashRegisterSession, CashRegisterSession, dict]:
    """坏机接管：源班截账后，在目标终端为同一收银员续开新班。"""
    operator_name = (source.operator or source.opened_by or actor_name).strip()
    source_id = source.id
    source_terminal = source.terminal_id or ""
    source_shift, summary = force_close_shift(
        session,
        source,
        actor_name=actor_name,
        reason=notes or "Traspaso por cambio de equipo",
        operator_name=operator_name,
    )
    new_shift = _create_shift(
        session,
        actor_name,
        opening_float_usd,
        opening_float_bs,
        notes=notes or f"Traspaso desde caja #{source_id}",
        auto=False,
        operator_name=operator_name,
        terminal_id=terminal_id,
        terminal_label=terminal_label,
        counted=True,
        handover_from_id=source_id,
    )
    session.add(new_shift)
    session.flush()
    log_action(
        session,
        actor_name,
        actor_role,
        "SHIFT_TAKEOVER",
        audit_detail(
            'Traspaso de caja #{old} ({tid}) a #{new} ({ntid}); operador {operator}; fondo ${opening_float_usd} / Bs {opening_float_bs}; ejecutado por {username}',
            old=source_id,
            tid=source_terminal or "-",
            new=new_shift.id,
            ntid=terminal_id or "-",
            operator=operator_name,
            opening_float_usd=format_money_ve(float(opening_float_usd)),
            opening_float_bs=format_money_ve(float(opening_float_bs)),
            username=actor_name,
        ),
    )
    return source_shift, new_shift, summary


def close_cash_shift(
    session: Session,
    shift: CashRegisterSession,
    *,
    actor_name: str,
    actual_cash_usd: float,
    actual_cash_bs: float,
    actual_card_pos: Optional[float] = None,
    actual_biopago: Optional[float] = None,
    actual_pago_movil: Optional[float] = None,
    notes: str = "",
    authorized_by: str = "",
    difference_reason: str = "",
) -> tuple[CashRegisterSession, dict]:
    """每日 Cierre：按 POS 的四个收款渠道核对实际到账。

    Punto de venta / Pago Móvil 平时是系统自动入账，但日结仍要求核对，
    避免 POS 成交了、银行侧没到账却直接关账。未传电子渠道金额的旧客户端
    仍按系统金额归档，保持兼容。
    """
    _require_closable(shift)

    closed = _claim_closing(session, shift)
    try:
        summary = build_shift_summary(session, shift, end_ve=closed)
        apply_summary_to_shift(shift, summary)

        channels = summary["expected_cash_drawer"]
        rate = float(summary["bcv_rate"]) or 1.0
        expected = {
            "cashUsd": float(channels.get("cashUsd", 0) or 0),
            "cashBs": float(channels.get("cashBs", 0) or 0),
            "cardPos": float(channels.get("cardPos", 0) or 0),
            "biopago": float(channels.get("biopago", 0) or 0),
            "pagoMovil": float(channels.get("pagoMovil", 0) or 0),
            "transfer": float(channels.get("transfer", 0) or 0),
            "zelle": float(channels.get("zelle", 0) or 0),
            "usdt": float(channels.get("usdt", 0) or 0),
        }
        actual = {
            "cashUsd": float(actual_cash_usd or 0),
            "cashBs": float(actual_cash_bs or 0),
            "cardPos": expected["cardPos"] if actual_card_pos is None else float(actual_card_pos or 0),
            "biopago": expected["biopago"] if actual_biopago is None else float(actual_biopago or 0),
            "pagoMovil": expected["pagoMovil"] if actual_pago_movil is None else float(actual_pago_movil or 0),
            "transfer": expected["transfer"],
            "zelle": expected["zelle"],
            "usdt": expected["usdt"],
        }
        difference_usd = round(
            (actual["cashUsd"] - expected["cashUsd"])
            + (actual["cashBs"] - expected["cashBs"]) / rate
            + (actual["cardPos"] - expected["cardPos"]) / rate
            + (actual["biopago"] - expected["biopago"]) / rate
            + (actual["pagoMovil"] - expected["pagoMovil"]) / rate
            + (actual["transfer"] - expected["transfer"]) / rate
            + (actual["zelle"] - expected["zelle"])
            + (actual["usdt"] - expected["usdt"]),
            2,
        )

        if abs(difference_usd) > 0.01 and not (difference_reason or "").strip():
            raise HTTPException(
                status_code=400,
                detail="Hay diferencia en el cierre: indique el motivo antes de cerrar",
            )

        shift.actual_cash_usd = actual["cashUsd"]
        shift.actual_cash_bs = actual["cashBs"]
        shift.actual_card_pos = actual["cardPos"]
        shift.actual_biopago = actual["biopago"]
        shift.actual_pago_movil = actual["pagoMovil"]
        shift.actual_transfer_bs = actual["transfer"]
        shift.actual_zelle = actual["zelle"]
        shift.actual_usdt = actual["usdt"]
        shift.closed_by = actor_name
        shift.authorized_by = (authorized_by or "").strip()
        shift.difference_reason = (difference_reason or "").strip()
        shift.opening_float_pending = False
        shift.notes = (notes or "").strip() or "Cierre diario de caja"
        shift.status = "CLOSED"
        freeze_closed_snapshot(session, shift, summary, difference_usd=difference_usd)
        session.add(shift)
        session.flush()
    except Exception:
        _abort_closing(session, shift)
        raise

    summary["difference_usd"] = difference_usd
    summary["cash_difference"] = {
        "expected_usd": round(expected["cashUsd"], 2),
        "expected_bs": round(expected["cashBs"], 2),
        "actual_usd": round(actual["cashUsd"], 2),
        "actual_bs": round(actual["cashBs"], 2),
        "difference_usd": difference_usd,
    }
    try:
        from app.services.daily_settlement import rebuild_terminal_day

        day = (shift.opened_at or "")[:10]
        if day:
            rebuild_terminal_day(session, day, shift.terminal_id or "")
    except Exception:
        logger.exception("终端日结重算失败 shift_id=%s", shift.id)

    return shift, summary
