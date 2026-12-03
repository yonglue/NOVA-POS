"""
客户还款与欠款核销核心业务服务。
⚠️ 注意：此模块内部绝对不能调用 session.commit()。
"""
from decimal import Decimal, ROUND_HALF_UP
import json
from typing import Tuple, Optional
from sqlalchemy import func, cast, Numeric, Float
from sqlmodel import Session, select, update
from app.models import Client, Order, ClientPaymentRecord, ClientPaymentAllocation, OrderRefundRecord
from app.services.aging import utc_to_ve_date
from app.schemas import ClientPaymentPayload
from app.i18n import t
from fastapi import HTTPException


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
            if split.method.upper() in ["BS", "VES", "PAGO_MOVIL", "TRANSFER_BS", "CASH_BS"]:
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
        if curr in ["BS", "VES", "PAGO_MOVIL", "TRANSFER_BS"]:
            amount_usd_eq = (d_amount_paid / d_bcv_rate).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        else:
            amount_usd_eq = d_amount_paid.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)

    return amount_usd_eq


def client_debt_bill_rate(
    session: Session, client: Client, target_order_id: Optional[int] = None
) -> Decimal:
    """欠款的票面汇率：未付清订单按剩余美元加权的订单汇率。

    记账以美元为准，客户当初按什么汇率买的，就按什么汇率收 Bs。
    这样汇率怎么涨跌，客户付的 Bs 数和店里收的美元数都不变，
    既不多收也不亏；而不是拿今天的行情去重算昨天的单。
    """
    if target_order_id:
        target = session.get(Order, target_order_id)
        if target is not None and target.client_id == client.id:
            order_rate = Decimal(str(target.bcv_rate or 0))
            if order_rate > 0:
                return order_rate

    orders = session.exec(
        select(Order)
        .where(Order.client_id == client.id)
        .where(Order.payment_status != "PAID")
        .where(Order.status.notin_(["REFUNDED", "CANCELLED"]))
        .order_by(Order.id.asc())
    ).all()
    if not orders:
        return Decimal("0.00")

    order_ids = [o.id for o in orders]
    reversed_debt: dict[int, float] = {}
    for record in session.exec(
        select(OrderRefundRecord).where(OrderRefundRecord.order_id.in_(order_ids))
    ).all():
        reversed_debt[record.order_id] = reversed_debt.get(record.order_id, 0.0) + float(
            record.reversed_debt_usd or 0
        )

    total_usd = Decimal("0.00")
    total_bs = Decimal("0.00")
    for order in orders:
        order_rate = Decimal(str(order.bcv_rate or 0))
        if order_rate <= 0:
            continue
        unpaid = (
            Decimal(str(order.total_usd or 0))
            - Decimal(str(order.paid_amount_usd or 0))
            - Decimal(str(reversed_debt.get(order.id, 0.0)))
        )
        if unpaid <= 0:
            continue
        total_usd += unpaid
        total_bs += unpaid * order_rate

    if total_usd <= 0:
        return Decimal("0.00")
    return (total_bs / total_usd).quantize(Decimal("0.0001"), rounding=ROUND_HALF_UP)


def client_debt_bill_rates(
    session: Session, client_ids: list[int]
) -> dict[int, float]:
    """批量版：每个客户的票面加权汇率，供客户列表一次算完，避免 N+1 查询。"""
    if not client_ids:
        return {}
    orders = session.exec(
        select(Order)
        .where(Order.client_id.in_(client_ids))
        .where(Order.payment_status != "PAID")
        .where(Order.status.notin_(["REFUNDED", "CANCELLED"]))
    ).all()
    if not orders:
        return {}

    order_ids = [o.id for o in orders if o.id]
    reversed_debt: dict[int, float] = {}
    if order_ids:
        for record in session.exec(
            select(OrderRefundRecord).where(OrderRefundRecord.order_id.in_(order_ids))
        ).all():
            reversed_debt[record.order_id] = reversed_debt.get(record.order_id, 0.0) + float(
                record.reversed_debt_usd or 0
            )

    totals: dict[int, list] = {}
    for order in orders:
        order_rate = Decimal(str(order.bcv_rate or 0))
        if order_rate <= 0 or order.client_id is None:
            continue
        unpaid = (
            Decimal(str(order.total_usd or 0))
            - Decimal(str(order.paid_amount_usd or 0))
            - Decimal(str(reversed_debt.get(order.id, 0.0)))
        )
        if unpaid <= 0:
            continue
        bucket = totals.setdefault(order.client_id, [Decimal("0.00"), Decimal("0.00")])
        bucket[0] += unpaid
        bucket[1] += unpaid * order_rate

    return {
        client_id: float((bs / usd).quantize(Decimal("0.0001"), rounding=ROUND_HALF_UP))
        for client_id, (usd, bs) in totals.items()
        if usd > 0
    }


def deduct_debt_atomic(session: Session, client: Client, amount_usd_eq: Decimal) -> None:
    """数据库层防并发脏写：原子扣减客户欠款"""
    current_debt_dec = Decimal(str(client.debt))
    if amount_usd_eq > current_debt_dec:
        raise HTTPException(
            status_code=400,
            detail=t("CLIENT_REPAY_EXCEEDED", amount=f"{amount_usd_eq:.2f}", debt=f"{client.debt:.2f}")
        )

    updated = session.exec(
        update(Client)
        .where(Client.id == client.id, Client.debt >= float(amount_usd_eq))
        .values(debt=cast(func.round(cast(Client.debt - float(amount_usd_eq), Numeric), 2), Float))
    )
    if updated.rowcount != 1:
        raise HTTPException(status_code=400, detail=t("CLIENT_REPAY_FAILED"))


def allocate_payment_to_orders(
    session: Session,
    client: Client,
    amount_usd_eq: Decimal,
    target_order_id: Optional[int],
    payment_record: Optional[ClientPaymentRecord] = None,
) -> None:
    """FIFO 与 定向核销：将金额分配到未付清的订单上，并写入核销明细账。"""
    remaining_pay = amount_usd_eq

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

    if target_order_id:
        target_order = next((o for o in unpaid_orders if o.id == target_order_id), None)
        others = [o for o in unpaid_orders if o.id != target_order_id]
        others.sort(key=lambda o: (o.due_date is None, o.due_date or "", o.id))
        unpaid_orders = ([target_order] if target_order else []) + others

    refund_debt = {}
    order_ids = [o.id for o in unpaid_orders]
    if order_ids:
        for record in session.exec(
            select(OrderRefundRecord).where(OrderRefundRecord.order_id.in_(order_ids))
        ).all():
            refund_debt[record.order_id] = refund_debt.get(record.order_id, 0.0) + float(
                record.reversed_debt_usd or 0
            )

    # 分配金额
    for o in unpaid_orders:
        if remaining_pay <= Decimal("0.00"): 
            break
        
        o_total = Decimal(str(o.total_usd))
        o_paid = Decimal(str(o.paid_amount_usd))
        refunded_debt = Decimal(str(refund_debt.get(o.id, 0.0)))
        unpaid_amt = o_total - o_paid - refunded_debt

        if unpaid_amt <= Decimal("0.00"):
            continue

        pay_for_this = min(remaining_pay, unpaid_amt)
        o.paid_amount_usd = float(o_paid + pay_for_this)
        # paid_at_sale_usd remains the immutable amount collected at checkout.

        if o_paid + pay_for_this + refunded_debt >= o_total - Decimal("0.01"):
            o.payment_status = "PAID"
            o.paid_amount_usd = float(o_total - refunded_debt)
        else:
            o.payment_status = "PARTIAL"
            
        remaining_pay -= pay_for_this
        session.add(o)

        if payment_record is not None:
            # 汇率差：客户按还款日汇率付 Bs 冲这张单，相对订单原汇率多收/少收的 Bs。
            # 只记账，不改欠款余额（余额本来就以 USD 为准）。
            pay_rate = Decimal(str(payment_record.bcv_rate or 0))
            order_rate = Decimal(str(o.bcv_rate or 0))
            if pay_rate > 0 and order_rate > 0:
                payment_record.fx_diff_bs = float(
                    (
                        Decimal(str(payment_record.fx_diff_bs or 0))
                        + (pay_rate - order_rate) * pay_for_this
                    ).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
                )
                session.add(payment_record)
            session.add(ClientPaymentAllocation(
                payment_id=payment_record.id,
                order_id=o.id,
                amount_usd=float(pay_for_this),
                effective_date=utc_to_ve_date(payment_record.timestamp),
                allocation_type="TARGET" if target_order_id == o.id else "FIFO",
                reconstructed=False,
            ))


def build_payment_record_and_log(
    payload: ClientPaymentPayload,
    client: Client,
    amount_usd_eq: Decimal,
    bcv_rate: Decimal,
    shift_id: Optional[int] = None,
    operator: str = "",
) -> Tuple[ClientPaymentRecord, str]:
    """生成流水记录对象与审计日志字符串"""
    if payload.splits and len(payload.splits) > 0:
        detail_str = ", ".join([f"{s.method}: {s.amount}" for s in payload.splits])
        record_method = "Pago_Mixto"
        record_notes = f"[{detail_str} | 汇率: {bcv_rate}] {payload.notes or ''}"
        record_ref = ""
        log_details = f"Pago mixto del cliente {client.name}: {detail_str} (equivalente a ${amount_usd_eq:.2f} USD)"
        payment_splits = json.dumps(
            [
                {"method": s.method, "amount": float(s.amount)}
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
        log_details = f"Pago recibido de {client.name}: {payload.amount_paid} {curr} (equivalente a ${amount_usd_eq:.2f} USD)"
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
