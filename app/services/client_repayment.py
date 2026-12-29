"""
客户还款与欠款核销核心业务服务。
⚠️ 注意：此模块内部绝对不能调用 session.commit()。
"""
from decimal import Decimal, ROUND_HALF_UP
import json
from typing import Optional, Sequence, Tuple
from sqlalchemy import func, cast, Numeric, Float
from sqlmodel import Session, select, update
from app.utils.formatting import format_money_ve
from app.models import Client, Order, ClientPaymentRecord, ClientPaymentAllocation, OrderRefundRecord
from app.services.aging import utc_to_ve_date
from app.services.audit import AuditDetail, audit_detail
from app.schemas import ClientPaymentPayload
from app.i18n import t
from fastapi import HTTPException


# 单笔与混合支付共用的玻利瓦尔币种/渠道名（旧版单笔曾把 CASH_BS 漏掉）。
_BS_CODES = {"BS", "VES", "PAGO_MOVIL", "TRANSFER_BS", "CASH_BS"}


def resolve_client(session: Session, payload: ClientPaymentPayload) -> Client:
    """双键兼容查找客户：优先用 ID，否则用名字"""
    if getattr(payload, 'client_id', None):
        client = session.get(Client, payload.client_id)
    else:
        client = session.exec(select(Client).where(Client.name == payload.client_name)).first()
        
    if not client:
        raise HTTPException(status_code=404, detail=t("CLIENT_NOT_FOUND"))
    return client


def calculate_amount_usd_eq(payload: ClientPaymentPayload, bcv_rate: Decimal) -> Decimal:
    """根据混合支付明细或单笔金额，计算折合的美元总额"""
    d_bcv_rate = Decimal(str(bcv_rate))
    if d_bcv_rate <= 0:
        raise HTTPException(status_code=400, detail=t("FX_RATE_UNAVAILABLE"))
    amount_usd_eq = Decimal("0.00")

    # 1. 混合支付
    if payload.splits and len(payload.splits) > 0:
        # 与 POS 收款同口径：各渠道先精确累加，最后整单只舍入一次。
        # 逐笔舍入会在混合 Bs/USD 时和 POS 差 1 分，留下核销尾差。
        total = Decimal("0.00")
        for split in payload.splits:
            if split.amount is None or split.amount <= 0:
                continue
            d_amt = Decimal(str(split.amount))
            declared = str(split.currency or "").upper()
            method = str(split.method or "").strip().upper()
            # 渠道硬校验：玻利瓦尔渠道（Pago Móvil / 转账 / Bs 现金）不允许声明成
            # USD/USDT 面值入账，否则一笔 Bs 转账按 1:1 冲成美元，欠款被 36 倍核销。
            if declared in ("USD", "USDT") and method in _BS_CODES:
                raise HTTPException(
                    status_code=400,
                    detail=(
                        "Canal de pago en bolívares no puede declararse en USD/USDT: "
                        f"{split.method}."
                    ),
                )
            if declared in ("BS", "VES"):
                is_bs = True
            elif declared in ("USD", "USDT"):
                is_bs = False
            else:
                is_bs = method in _BS_CODES
            if is_bs:
                total += d_amt / d_bcv_rate
            else:
                total += d_amt
        amount_usd_eq = total.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    # 2. 兼容旧版单笔支付
    else:
        if payload.amount_paid is None or payload.amount_paid <= 0:
            raise HTTPException(status_code=400, detail=t("REPAYMENT_AMOUNT_POSITIVE"))
        d_amount_paid = Decimal(str(payload.amount_paid))
        curr = (payload.currency or "USD").upper()
        if curr in _BS_CODES:
            amount_usd_eq = (d_amount_paid / d_bcv_rate).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        else:
            amount_usd_eq = d_amount_paid.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)

    return amount_usd_eq


def deduct_debt_atomic(session: Session, client: Client, amount_usd_eq: Decimal) -> None:
    """数据库层防并发脏写：原子扣减客户欠款"""
    current_debt_dec = Decimal(str(client.debt))
    if amount_usd_eq > current_debt_dec:
        raise HTTPException(
            status_code=400,
            detail=t(
                "CLIENT_REPAY_EXCEEDED",
                amount=format_money_ve(amount_usd_eq),
                debt=format_money_ve(client.debt),
            )
        )

    updated = session.exec(
        update(Client)
        .where(Client.id == client.id, Client.debt >= float(amount_usd_eq))
        .values(debt=cast(func.round(cast(Client.debt - float(amount_usd_eq), Numeric), 2), Float))
    )
    if updated.rowcount != 1:
        raise HTTPException(status_code=400, detail=t("CLIENT_REPAY_FAILED"))


def _order_unpaid_usd(order: Order, refund_debt: dict[int, float]) -> Decimal:
    return (
        Decimal(str(order.total_usd))
        - Decimal(str(order.paid_amount_usd))
        - Decimal(str(refund_debt.get(order.id, 0.0)))
    )


def _ordered_unpaid_orders(
    unpaid_orders: Sequence[Order], target_order_id: Optional[int]
) -> list[Order]:
    """指定单优先，其余按到期日 FIFO（无到期日排最后）。

    自动冲抵按到期日升序（审计批次1 F2）：锁内统一重排，不能按创建顺序冲，
    否则先开的长账期单会吞掉后开的短账期单的回款。
    """
    if target_order_id:
        target = next((o for o in unpaid_orders if o.id == target_order_id), None)
        others = [o for o in unpaid_orders if o.id != target_order_id]
        others.sort(key=lambda o: (o.due_date is None, o.due_date or "", o.id))
        return ([target] if target else []) + others
    return sorted(unpaid_orders, key=lambda o: (o.due_date is None, o.due_date or "", o.id))


def plan_allocations(
    orders: Sequence[Order],
    refund_debt: dict[int, float],
    amount_usd_eq: Decimal,
    *,
    target_order_id: Optional[int] = None,
    manual_allocations: Optional[list] = None,
) -> list[tuple[Order, Decimal, str]]:
    """纯计划：决定这笔钱冲哪些单、各冲多少，不写库。

    手改核销必须原样落账，不做自动补位；自动模式按传入顺序（到期日 FIFO）冲抵。
    金额/归属不合法直接抛 400，调用方负责事务回滚。
    """
    orders = _ordered_unpaid_orders(list(orders), target_order_id)
    allocations: list[tuple[Order, Decimal, str]] = []

    # ── 手改核销：收银员指定的行必须原样落账，不做任何自动补位 ──
    if manual_allocations is not None:
        by_id = {o.id: o for o in orders}
        seen: set[int] = set()
        applied = Decimal("0.00")
        for item in manual_allocations:
            order_id = int(item["order_id"])
            amount = Decimal(str(item["amount_usd"])).quantize(
                Decimal("0.01"), rounding=ROUND_HALF_UP
            )
            if amount <= Decimal("0.00"):
                continue
            if order_id in seen:
                raise HTTPException(
                    status_code=400,
                    detail="La misma factura aparece dos veces en las aplicaciones.",
                )
            seen.add(order_id)
            order = by_id.get(order_id)
            if order is None:
                raise HTTPException(
                    status_code=400,
                    detail="Solo se puede aplicar a facturas pendientes de este cliente.",
                )
            unpaid_amt = _order_unpaid_usd(order, refund_debt)
            if unpaid_amt <= Decimal("0.00"):
                raise HTTPException(
                    status_code=400,
                    detail=f"La factura {order.order_no} ya no tiene saldo pendiente.",
                )
            if amount - unpaid_amt > Decimal("0.005"):
                raise HTTPException(
                    status_code=400,
                    detail=f"El monto aplicado a {order.order_no} supera su saldo pendiente.",
                )
            allocations.append((order, amount, "MANUAL"))
            applied += amount
        if applied - amount_usd_eq > Decimal("0.005"):
            raise HTTPException(
                status_code=400,
                detail="La suma de las aplicaciones supera el monto recibido.",
            )
        return allocations

    # ── FIFO 自动冲抵 ──
    remaining_pay = amount_usd_eq
    for order in orders:
        if remaining_pay <= Decimal("0.00"):
            break
        unpaid_amt = _order_unpaid_usd(order, refund_debt)
        if unpaid_amt <= Decimal("0.00"):
            continue
        pay_for_this = min(remaining_pay, unpaid_amt)
        allocations.append(
            (
                order,
                pay_for_this,
                "TARGET" if target_order_id == order.id else "FIFO",
            )
        )
        remaining_pay -= pay_for_this

    return allocations


def apply_allocations(
    session: Session,
    allocations: Sequence[tuple[Order, Decimal, str]],
    refund_debt: dict[int, float],
    payment_record: Optional[ClientPaymentRecord] = None,
) -> Decimal:
    """把计划写入订单与核销明细，返回实际核销掉的美元合计。"""
    applied = Decimal("0.00")
    for order, amount, allocation_type in allocations:
        o_total = Decimal(str(order.total_usd))
        o_paid = Decimal(str(order.paid_amount_usd))
        refunded = Decimal(str(refund_debt.get(order.id, 0.0)))
        # 精确口径（审计批次1 F10）：不再豁免 1 分钱，实收多少记多少，
        # 否则 paid_amount 与核销明细/钱箱三者各差 1 分，账龄出现幽灵余额。
        order.paid_amount_usd = float(
            (o_paid + amount).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        )
        if o_paid + amount + refunded >= o_total:
            order.payment_status = "PAID"
        else:
            order.payment_status = "PARTIAL"
        session.add(order)
        if payment_record is not None:
            session.add(
                ClientPaymentAllocation(
                    payment_id=payment_record.id,
                    order_id=order.id,
                    amount_usd=float(amount),
                    effective_date=utc_to_ve_date(payment_record.timestamp),
                    allocation_type=allocation_type,
                    reconstructed=False,
                )
            )
        applied += amount
    return applied


def allocate_payment_to_orders(
    session: Session,
    client: Client,
    amount_usd_eq: Decimal,
    target_order_id: Optional[int],
    payment_record: Optional[ClientPaymentRecord] = None,
    manual_allocations: Optional[list] = None,
) -> Decimal:
    """将金额分配到未付清的订单上，并写入核销明细账。

    manual_allocations 为空时按 FIFO 自动冲；给了就严格按给定行冲，
    返回实际核销掉的美元合计——超出部分由调用方作为找零退给客户。
    """
    # 固定按订单 ID 顺序加锁，避免不同 target_order_id 的并发回款互相死锁；
    # 拿到锁后再按到期日重排为 FIFO。
    unpaid_orders = session.exec(
        select(Order)
        .where(Order.client_id == client.id)
        .where(Order.payment_status != "PAID")
        .where(Order.status.notin_(["REFUNDED", "CANCELLED"]))
        .order_by(Order.id.asc())
        .with_for_update()
    ).all()

    orders = list(unpaid_orders)

    refund_debt: dict[int, float] = {}
    order_ids = [o.id for o in orders]
    if order_ids:
        for record in session.exec(
            select(OrderRefundRecord).where(OrderRefundRecord.order_id.in_(order_ids))
        ).all():
            refund_debt[record.order_id] = refund_debt.get(record.order_id, 0.0) + float(
                record.reversed_debt_usd or 0
            )

    allocations = plan_allocations(
        orders,
        refund_debt,
        amount_usd_eq,
        target_order_id=target_order_id,
        manual_allocations=manual_allocations,
    )
    return apply_allocations(session, allocations, refund_debt, payment_record)

def build_payment_record_and_log(
    payload: ClientPaymentPayload,
    client: Client,
    amount_usd_eq: Decimal,
    bcv_rate: Decimal,
    shift_id: Optional[int] = None,
    operator: str = "",
) -> Tuple[ClientPaymentRecord, AuditDetail]:
    """生成流水记录对象与审计日志字符串"""
    if payload.splits and len(payload.splits) > 0:
        detail_str = ", ".join([f"{s.method}: {s.amount}" for s in payload.splits])
        record_method = "Pago_Mixto"
        record_notes = f"[{detail_str} | 汇率: {bcv_rate}] {payload.notes or ''}"
        record_ref = ""
        log_details = audit_detail(
            "Pago mixto del cliente {client}: {detail} (equivalente a ${amount} USD)",
            client=client.name,
            detail=detail_str,
            amount=format_money_ve(amount_usd_eq),
        )
        payment_splits = json.dumps(
            [
                {
                    "method": s.method,
                    "amount": float(s.amount),
                    "currency": (s.currency or "").upper() or None,
                }
                for s in payload.splits
                if s.amount is not None and s.amount > 0
            ],
            ensure_ascii=False,
        )
        original_currency = "USD"
        original_amount = float(amount_usd_eq)
    else:
        curr = (payload.currency or "USD").upper()
        record_method = payload.payment_method or "Cash_USD"
        record_notes = f"[{curr} 原币: {payload.amount_paid} | 汇率: {bcv_rate}] {payload.notes or ''}"
        record_ref = payload.reference_no or ""
        log_details = audit_detail(
            "Pago recibido de {client}: {paid} {currency} (equivalente a ${amount} USD)",
            client=client.name,
            paid=payload.amount_paid,
            currency=curr,
            amount=format_money_ve(amount_usd_eq),
        )
        payment_splits = None
        original_currency = curr
        original_amount = float(payload.amount_paid or 0)

    record = ClientPaymentRecord(
        client_id=client.id,
        client_name=client.name,
        amount_usd=float(amount_usd_eq),
        payment_method=record_method,
        reference_no=record_ref,
        notes=record_notes,
        shift_id=shift_id,
        operator=operator or "",
        bcv_rate=float(bcv_rate),
        original_currency=original_currency,
        original_amount=original_amount,
        payment_splits=payment_splits,
    )
    return record, log_details
