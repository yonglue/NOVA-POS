"""库存出入库流水：列表 / 新增（联动库存）/ 删除（回滚库存）。"""

from typing import Optional
from datetime import datetime, timezone
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException, Header
from app.i18n import t
from pydantic import BaseModel, Field
import re
from sqlalchemy import func
from sqlalchemy.exc import IntegrityError
from sqlmodel import Session, select, update

from app.database import get_session
from app.deps import Actor, RequirePermission, can_view_cost # 🌟 引入细粒度权限
from app.models import Product, InventoryTransaction, OperationRequest
from app.schemas import PositiveQuantity
from app.services.audit import audit_detail, log_action
from app.services.inventory_kind import classify_inventory_kind
from app.services.inventory_time import parse_ve_date, ve_day_start_utc, ve_day_end_utc
from app.services.quantity import qty
from app.services.stock import StockLine, apply_stock_lines
from app.services.inventory_balance import (
    apply_balance_delta,
    get_default_warehouse_id,
    get_or_create_balance,
)
from app.services.idempotency import (
    commit_idempotent,
    operation_key,
    replay_or_conflict,
)

router = APIRouter(tags=["进销存"])


# 🌟 定义专属的请求载荷（防止因为模型必填字段缺失导致 422 报错）
class ManualTransactionPayload(BaseModel):
    type: str
    part_code: str
    part_name: str
    quantity: PositiveQuantity = Field(le=10_000_000)
    unit_price: float = Field(ge=0, allow_inf_nan=False)
    customer_or_supplier: Optional[str] = ""
    # 幂等键：一次手工调整生成一次；双击/网络重试不得产生第二条流水（审计批次2 G3）
    request_id: Optional[str] = Field(default=None, max_length=64)


def _resolve_part_by_code(session: Session, code: str) -> Product:
    """手工流水没有 brand 字段：同编码多品牌时必须拒绝，不能任选一行改库存。"""
    matches = session.exec(select(Product).where(Product.code == code)).all()
    if not matches:
        raise HTTPException(
            status_code=404,
            detail=t("TX_PRODUCT_CODE_NOT_FOUND", code=code),
        )
    if len(matches) > 1:
        raise HTTPException(
            status_code=400,
            detail=t("TX_CODE_AMBIGUOUS", code=code),
        )
    if not matches[0].is_active:
        raise HTTPException(
            status_code=409,
            detail={"code": "PART_ARCHIVED", "message": t("PART_ARCHIVED", code=code)},
        )
    return matches[0]


# 🌟 加锁：必须拥有查看历史流水的权限
@router.get("/api/transactions")
def get_transactions(
    page: int = 1,
    page_size: int = 20,
    tx_type: Optional[str] = None,
    q: Optional[str] = None,
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
    min_amount: Optional[float] = None,
    category: Optional[str] = None,
    max_amount: Optional[float] = None,
    session: Session = Depends(get_session),
    # 4.12 #18 用户拍板：流水读取恢复 transactions:history（不再放宽到 parts:view）。
    actor: Actor = Depends(RequirePermission("transactions:history")),
):
    if not can_view_cost(actor) and (min_amount is not None or max_amount is not None):
        raise HTTPException(
            status_code=403,
            detail=t("AUTH_PERMISSION_MISSING", permission="data:cost_view"),
        )
    # 1) 基础过滤（ALL / OUT / IN）
    base = select(InventoryTransaction)
    if category and category != "ALL":
        base = base.join(Product, Product.id == InventoryTransaction.part_id).where(Product.category == category)
    if tx_type == "OUT":
        base = base.where(
            InventoryTransaction.type.notin_(["IN", "PURCHASE_RECEIVE"])
        )
    elif tx_type == "IN":
        base = base.where(
            InventoryTransaction.type.in_(["IN", "PURCHASE_RECEIVE"])
        )
        
    # 2) 智能模糊搜索（忽略特殊字符如 - 和空格）
    if q:
        # 清洗查询词：去除非字母数字字符，转大写
        clean_q = re.sub(r'[^A-Z0-9]', '', q.upper())
        search = f"%{clean_q}%"
        
        # 在 SQL 层面清洗字段：去 - 去空格，并转大写
        clean_code = func.upper(func.replace(func.replace(InventoryTransaction.part_code, '-', ''), ' ', ''))
        clean_name = func.upper(func.replace(func.replace(InventoryTransaction.part_name, '-', ''), ' ', ''))
        clean_cust = func.upper(func.replace(func.replace(InventoryTransaction.customer_or_supplier, '-', ''), ' ', ''))
        
        base = base.where(
            clean_code.like(search) |
            clean_name.like(search) |
            clean_cust.like(search)
        )

    # 3) 日期范围过滤：落库 timestamp 是 UTC naive，按 Caracas 营业日切日
    start_day = end_day = None
    if start_date:
        try:
            start_day = parse_ve_date(start_date, "start_date")
        except ValueError:
            raise HTTPException(status_code=400, detail="start_date must be YYYY-MM-DD")
    if end_date:
        try:
            end_day = parse_ve_date(end_date, "end_date")
        except ValueError:
            raise HTTPException(status_code=400, detail="end_date must be YYYY-MM-DD")
    if start_day and end_day and start_day > end_day:
        raise HTTPException(status_code=400, detail="start_date must be <= end_date")
    if start_day:
        base = base.where(InventoryTransaction.timestamp >= ve_day_start_utc(start_day))
    if end_day:
        base = base.where(InventoryTransaction.timestamp < ve_day_end_utc(end_day))

    # 4) 金额区间过滤
    if min_amount is not None:
        base = base.where(InventoryTransaction.total_amount >= min_amount)
    if max_amount is not None:
        base = base.where(InventoryTransaction.total_amount <= max_amount)

    # 2) 总数（用于分页）
    total = session.exec(
        select(func.count()).select_from(base.subquery())
    ).one()

    # 3) 全量汇总（不受分页/过滤影响，始终返回全部数据的进出总额）
    summary_rows = session.exec(
        select(InventoryTransaction.type, func.sum(InventoryTransaction.total_amount))
        .group_by(InventoryTransaction.type)
    ).all()
    summary = {"in_total": 0.0, "out_total": 0.0}
    for t, s in summary_rows:
        s = float(s or 0)
        if t in ("IN", "PURCHASE_RECEIVE"):
            summary["in_total"] += s
        else:
            summary["out_total"] += s

    # 4) 当前页
    page = max(1, page)
    page_size = max(1, min(page_size, 100))
    items = session.exec(
        base.order_by(InventoryTransaction.id.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
    ).all()

    item_payloads = [item.model_dump() for item in items]
    if not can_view_cost(actor):
        for item in item_payloads:
            item.pop("unit_price", None)
            item.pop("total_amount", None)
        summary = {}
    return {
        "items": item_payloads,
        "total": total,
        "page": page,
        "page_size": page_size,
        "summary": summary,
    }


# 🌟 加锁：必须拥有管理库存的权限
@router.post("/api/transactions")
def create_transaction(
    payload: ManualTransactionPayload, # 🌟 改为接收自定义载荷
    actor: Actor = Depends(RequirePermission("parts:stock_adjust")),
    session: Session = Depends(get_session),
    x_request_id: Optional[str] = Header(default=None, alias="X-Request-Id"),
    x_store_id: Optional[str] = Header(default=None, alias="X-Store-Id"),
):
    # 🌟 校验类型合法性
    if payload.type not in ("IN", "OUT"):
        raise HTTPException(status_code=400, detail=t("TX_INVALID_TYPE"))
    if payload.quantity <= 0:
        raise HTTPException(status_code=400, detail=t("TX_QTY_POSITIVE"))

    # 幂等：双击/网络重试同一 request_id 只落一条流水（审计批次2 G3）。
    idem_key = operation_key("manual_transaction", payload.request_id or x_request_id)
    replayed = replay_or_conflict(session, idem_key, "manual_transaction", payload)
    if replayed is not None:
        return replayed

    part = _resolve_part_by_code(session, payload.part_code)
    from app.services.store_context import resolve_request_warehouse
    _store, warehouse_id = resolve_request_warehouse(session, actor, x_store_id)

    try:
        # D1：锁行、负库存校验、结余、流水与审计统一交给 stock service。
        applied = apply_stock_lines(
            session,
            actor=actor,
            lines=[
                StockLine(
                    part_id=part.id,
                    quantity=payload.quantity,
                    direction=payload.type,
                    unit_price=payload.unit_price,
                    customer_or_supplier=payload.customer_or_supplier or "",
                    batch_no=f"MANUAL-{uuid4().hex[:12].upper()}",
                    audit_label="Movimiento manual",
                )
            ],
            require_active=True,
            warehouse_id=warehouse_id,
        )
        new_tx = applied.transactions[0]

        if idem_key:
            result, replayed = commit_idempotent(
                session, idem_key, "manual_transaction", payload,
                {"status": "success", "id": new_tx.id},
            )
            if replayed:
                return result
        else:
            session.commit()
        session.refresh(new_tx)
        if not can_view_cost(actor):
            payload_out = new_tx.model_dump()
            payload_out.pop("unit_price", None)
            payload_out.pop("total_amount", None)
            return payload_out
        return new_tx
    except HTTPException:
        session.rollback()
        raise
    except Exception:
        session.rollback()
        raise


# 🌟 加锁：必须拥有管理库存的权限（流水删除是非常敏感的操作）
def _transaction_reversal_exists(session: Session, tx_id: int) -> bool:
    """是否已经为这条流水写过反向行。不允许对同一原流水重复撤销。"""
    return session.exec(
        select(InventoryTransaction.id).where(
            InventoryTransaction.customer_or_supplier == f"REVERSAL de transacción #{tx_id}",
            InventoryTransaction.reason == f"Anulación de transacción #{tx_id}",
        )
    ).first() is not None


@router.delete("/api/transactions/{tx_id}")
def delete_transaction(
    tx_id: int,
    actor: Actor = Depends(RequirePermission("parts:stock_adjust")),
    session: Session = Depends(get_session),
    x_request_id: Optional[str] = Header(default=None, alias="X-Request-Id"),
):
    idem_key = operation_key("transaction_reversal", x_request_id)
    idem_payload = {"tx_id": tx_id}
    replayed = replay_or_conflict(
        session, idem_key, "transaction_reversal", idem_payload
    )
    if replayed is not None:
        return replayed

    # 锁原流水：同一 tx 的并发撤销必须串行，不能都读到“尚无反向行”。
    tx = session.exec(
        select(InventoryTransaction)
        .where(InventoryTransaction.id == tx_id)
        .with_for_update()
    ).first()
    if not tx:
        raise HTTPException(status_code=404, detail=t("TX_NOT_FOUND"))

    # 等锁期间首个请求可能已经提交：锁后复检，同 request_id 回放，不重复记账。
    replayed = replay_or_conflict(
        session, idem_key, "transaction_reversal", idem_payload
    )
    if replayed is not None:
        return replayed

    if tx.type not in ("IN", "OUT"):
        raise HTTPException(
            status_code=400,
            detail=t("TX_DELETE_ONLY_MANUAL"),
        )

    # 只有真正的手工流水可 Anular。盘点/批量/导入/商品编辑都有各自单据，
    # 单行反冲会把批次拆散；反向流水也不能再反向，避免无尽链条。
    kind = tx.kind or classify_inventory_kind(
        tx.type, tx.customer_or_supplier, tx.batch_no, tx.reason
    )
    system_prefixes = (
        "Ajuste de inventario",
        "Edición de producto",
        "Importación",
        "Carga inicial",
        "REVERSAL",
        "Ingreso rápido móvil",
    )
    counterparty = (tx.customer_or_supplier or "").strip()
    batch_no = (tx.batch_no or "").strip()
    # D1 起手工流水也带 MANUAL- 批次号；其他批次仍只能走各自单据流程。
    if (
        kind not in ("in", "out")
        or (batch_no and not batch_no.startswith("MANUAL-"))
        or counterparty.startswith(system_prefixes)
    ):
        raise HTTPException(
            status_code=400,
            detail=t("TX_DELETE_ONLY_MANUAL"),
        )

    if _transaction_reversal_exists(session, tx.id):
        raise HTTPException(
            status_code=409,
            detail={
                "code": "TX_ALREADY_REVERSED",
                "message": f"El movimiento #{tx.id} ya fue revertido",
            },
        )

    # 数据库级单次标记：即使 SQLite 忽略 FOR UPDATE，唯一键竞争也只允许
    # 一个撤销事务成功；失败方回滚后按同 request_id 回放或返回 409。
    try:
        session.add(
            OperationRequest(
                key=f"inventory_reversal_guard:{tx.id}",
                operation="transaction_reversal_guard",
                payload_hash=str(tx.id),
                result_json="{}",
            )
        )
        session.flush()
    except IntegrityError:
        session.rollback()
        replayed = replay_or_conflict(
            session, idem_key, "transaction_reversal", idem_payload
        )
        if replayed is not None:
            return replayed
        raise HTTPException(
            status_code=409,
            detail={
                "code": "TX_ALREADY_REVERSED",
                "message": f"El movimiento #{tx.id} ya fue revertido",
            },
        )

    # 审计批次4.12 #15：先锁行再读 stock，反冲流水的 balance_after
    # 才不会被并发销售/收货夹在读取与更新之间造成结余漂移。
    # 优先用不可变的 part_id；商品改过编码 也不能按旧快照 part_code 找错商品。
    if tx.part_id is not None:
        part = session.exec(
            select(Product).where(Product.id == tx.part_id).with_for_update()
        ).first()
        if part is None:
            raise HTTPException(
                status_code=409,
                detail={"code": "TX_PART_NOT_FOUND", "message": t("TX_PART_CHANGED")},
            )
    else:
        # 兼容 part_id 为空的历史流水：只有这种情况才按编码回退。
        matches = session.exec(
            select(Product).where(Product.code == tx.part_code).with_for_update()
        ).all()
        if len(matches) > 1:
            raise HTTPException(
                status_code=400,
                detail=t("TX_ROLLBACK_AMBIGUOUS", code=tx.part_code),
            )
        if not matches:
            raise HTTPException(
                status_code=409,
                detail={"code": "TX_PART_NOT_FOUND", "message": t("TX_PART_CHANGED")},
            )
        part = matches[0]
    old_stock = new_stock = None

    if part:
        warehouse_id = tx.warehouse_id or get_default_warehouse_id(session)
        balance = get_or_create_balance(session, part, warehouse_id)
        old_stock = qty(balance.qty or 0)
        if tx.type == "OUT":
            # 删除出库单，意味着把货退回来，库存增加
            apply_balance_delta(
                session,
                part,
                delta=qty(tx.quantity),
                warehouse_id=warehouse_id,
                check_available=False,
            )
            new_stock = old_stock + qty(tx.quantity)
        elif tx.type == "IN":
            # 删除入库单意味着把货拿走；库存不足时整单拒绝，不能悄悄扣成 0。
            if old_stock < qty(tx.quantity):
                session.rollback()
                raise HTTPException(
                    status_code=409,
                    detail=t("TX_ROLLBACK_INSUFFICIENT_STOCK", stock=old_stock, qty=tx.quantity),
                )
            try:
                apply_balance_delta(
                    session,
                    part,
                    delta=-qty(tx.quantity),
                    warehouse_id=warehouse_id,
                )
            except HTTPException:
                session.rollback()
                raise HTTPException(status_code=409, detail=t("TX_ROLLBACK_INSUFFICIENT_STOCK", stock=old_stock, qty=tx.quantity))
            new_stock = old_stock - qty(tx.quantity)

        # 审计批次2 G4：不再物理删除流水（kardex 出现空洞、审计链断裂），
        # 而是保留原行并写一条等额反向流水，账本连续且可追责。
        reversal = InventoryTransaction(
            part_id=part.id,
            part_code=tx.part_code,
            part_name=tx.part_name,
            type="OUT" if tx.type == "IN" else "IN",
            quantity=tx.quantity,
            balance_after=new_stock,
            unit_price=tx.unit_price,
            total_amount=tx.total_amount,
            customer_or_supplier=f"REVERSAL de transacción #{tx.id}",
            operator=actor.username,
            warehouse_id=warehouse_id,
            reason=f"Anulación de transacción #{tx.id}",
            timestamp=datetime.now(timezone.utc).replace(tzinfo=None),
        )
        session.add(reversal)
        session.flush()
        log_action(
            session=session,
            username=actor.username,
            role=actor.role,
            action="UPDATE_STOCK",
            details=(
                audit_detail(
                    'Inventario revertido al anular transacción: {name} (Código: {part_code}), stock anterior: {old_stock} -> stock nuevo: {new_stock} (transacción #{id} anulada con contrapartida)',
                    name=part.name,
                    part_code=tx.part_code,
                    old_stock=old_stock,
                    new_stock=new_stock,
                    id=tx.id,
                )
            ),
        )
    result = {
        "status": "success",
        "message": "Transaction reversed and stock rolled back.",
        "reversal_id": reversal.id if part else None,
    }
    result, replayed = commit_idempotent(
        session, idem_key, "transaction_reversal", idem_payload, result
    )
    if replayed:
        return result
    return result
