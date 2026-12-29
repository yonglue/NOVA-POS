"""工资付款路由：按员工登记付款与逆转，并维护期间/员工的付款状态。

事务口径（与 HANDBOOK 一致）：
- 同一工资项付款用行锁串行化，幂等键在拿到锁后二次校验；
- 现金付款必须绑定操作员自己的 OPEN 班次；
- 逆转只改状态，不删除付款记录，全部逆转后期间回到 APPROVED。
"""

from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlmodel import Session, select

from app.utils.formatting import format_money_ve
from app.database import get_session
from app.deps import Actor, RequirePermission
from app.models import PayrollItem, PayrollPayment, PayrollPeriod
from app.services import shifts
from app.services.audit import audit_detail, log_action
from app.services.fx import get_effective_rate
from app.services.idempotency import commit_idempotent, operation_key, replay_or_conflict
from app.services.payroll_format import (
    money as _money,
    money_in_usd as _money_in_usd,
    normalize_payment_method as _normalize_payment_method,
    now_label as _now,
    text as _text,
    validate_currency as _validate_currency,
)
from app.services.payroll_periods import (
    _period_summary,
    _post_period_cost,
    _serialize_item_full,
    _serialize_payroll_payment,
)


router = APIRouter(tags=["工资 Nómina"])


class PaymentReversalPayload(BaseModel):
    reason: str


class PaymentPayload(BaseModel):
    reference: Optional[str] = None
    amount: Optional[float] = None
    currency: Optional[str] = None
    payment_method: Optional[str] = None
    bcv_rate: Optional[float] = None
    shift_id: Optional[int] = None
    request_id: Optional[str] = None



@router.post("/api/payroll/periods/{period_id}/items/{item_id}/payment")
def register_item_payment(
    period_id: int,
    item_id: int,
    payload: PaymentPayload,
    session: Session = Depends(get_session),
    actor: Actor = Depends(RequirePermission("payroll:pay")),
):
    req_id = (payload.request_id or "").strip() or None
    idem_key = operation_key("payroll_payment", req_id)
    idem_payload = {
        "period_id": period_id,
        "item_id": item_id,
        **payload.model_dump(exclude={"request_id"}, mode="json"),
    }
    replayed = replay_or_conflict(session, idem_key, "payroll_payment", idem_payload)
    if replayed is not None:
        return replayed

    period = session.exec(
        select(PayrollPeriod)
        .where(PayrollPeriod.id == period_id)
        .with_for_update()
    ).first()
    if not period:
        raise HTTPException(status_code=404, detail="Período no encontrado")
    if period.status != "APPROVED":
        raise HTTPException(status_code=400, detail="Solo se registran pagos en un período aprobado")

    # 行锁串行化同一工资项的并发付款/重试；没有它，两笔请求会同时通过余额校验。
    item = session.exec(
        select(PayrollItem)
        .where(PayrollItem.id == item_id, PayrollItem.period_id == period_id)
        .with_for_update()
    ).first()
    if not item:
        raise HTTPException(status_code=404, detail="Empleado no encontrado en este período")

    # 并发同 request_id：等锁期间首笔可能已经提交，拿到锁后必须再查一次幂等记录。
    replayed = replay_or_conflict(session, idem_key, "payroll_payment", idem_payload)
    if replayed is not None:
        return replayed
    legal = period.calculation_mode == "VE_LEGAL"
    if legal:
        payment_currency = _validate_currency(payload.currency or "VES")
        net = round(float(item.net_ves if payment_currency == "VES" else item.net_usd or 0), 2)
        paid = round(float(item.paid_ves if payment_currency == "VES" else item.paid_usd or 0), 2)
    else:
        payment_currency = _validate_currency(item.currency)
        net = round(float(item.net_salary or 0), 2)
        paid = round(float(item.paid_amount or 0), 2)
    remaining = round(net - paid, 2)
    if remaining <= 0:
        if legal:
            raise HTTPException(
                status_code=400,
                detail=f"No hay saldo pendiente en {payment_currency}",
            )
        return {
            "period": _period_summary(session, period),
            "item": _serialize_item_full(session, item),
            "payment": None,
        }

    # 旧版已审批但未过账的周期，在首次付款前补记成本；新周期审批时已过账。
    if period.cost_status != "POSTED":
        _post_period_cost(session, period, actor)

    amount = remaining if payload.amount is None else _money(payload.amount, "Monto de pago")
    if amount <= 0:
        raise HTTPException(status_code=400, detail="El monto del pago debe ser mayor que cero")
    if amount > remaining + 0.009:
        raise HTTPException(
            status_code=400,
            detail=f"El monto supera el saldo pendiente ({payment_currency} {format_money_ve(remaining)})",
        )

    payment_method = _normalize_payment_method(
        _text(payload.payment_method or item.payment_method, 40), payment_currency
    )
    if not payment_method:
        raise HTTPException(status_code=400, detail="Indique la forma de pago")

    bcv_rate = float(payload.bcv_rate or item.bcv_rate or period.bcv_rate or 0)
    if bcv_rate <= 0:
        try:
            bcv_rate = float(get_effective_rate().rate or 0)
        except Exception:
            bcv_rate = 0.0
    if payment_currency == "VES" and bcv_rate <= 0:
        raise HTTPException(status_code=400, detail="Indique la tasa BCV para pagos en bolívares")

    affects_cash = payment_method in ("CASH_USD", "CASH_BS")
    shift = None
    if affects_cash:
        shift = shifts.get_open_shift(session, actor.username)
        if payload.shift_id and (not shift or shift.id != payload.shift_id):
            raise HTTPException(
                status_code=400,
                detail="El pago en efectivo debe usar tu propia caja abierta",
            )
        if not shift:
            raise HTTPException(
                status_code=400,
                detail="Abre una caja antes de registrar un pago en efectivo",
            )

    amount_usd = round(amount, 2) if payment_currency == "USD" else _money_in_usd(amount, "VES", bcv_rate)
    payment = PayrollPayment(
        period_id=period.id,
        item_id=item.id,
        employee_id=item.employee_id,
        staff_id=item.staff_id,
        staff_username=item.staff_username,
        amount=amount,
        currency=payment_currency,
        amount_usd=amount_usd,
        bcv_rate=round(bcv_rate, 4),
        payment_method=payment_method,
        reference=_text(payload.reference, 120),
        shift_id=shift.id if shift else None,
        affects_cash=affects_cash,
        status="ACTIVE",
        paid_at=_now(),
        paid_by=actor.username,
    )
    session.add(payment)

    if legal:
        if payment_currency == "VES":
            item.paid_ves = round(paid + amount, 2)
        else:
            item.paid_usd = round(paid + amount, 2)
        # paid_amount 继续表示 VES 实付，旧界面/旧报表不会被 USD 金额污染。
        item.paid_amount = round(float(item.paid_ves or 0), 2)
        ves_done = float(item.net_ves or 0) <= 0 or float(item.paid_ves or 0) >= float(item.net_ves or 0) - 0.009
        usd_done = float(item.net_usd or 0) <= 0 or float(item.paid_usd or 0) >= float(item.net_usd or 0) - 0.009
        if ves_done and usd_done:
            item.payment_status = "PAID"
        elif float(item.paid_ves or 0) > 0 or float(item.paid_usd or 0) > 0:
            item.payment_status = "PARTIAL"
        else:
            item.payment_status = "UNPAID"
    else:
        item.paid_amount = round(paid + amount, 2)
        item.payment_status = "PAID" if item.paid_amount >= net - 0.009 else "PARTIAL"
    item.paid_at = _now()
    item.paid_by = actor.username
    item.payment_reference = payment.reference
    item.payment_method = payment_method
    session.add(item)

    items = session.exec(
        select(PayrollItem).where(PayrollItem.period_id == period_id)
    ).all()
    all_paid = bool(items) and all(row.payment_status == "PAID" for row in items)
    if all_paid:
        period.status = "PAID"
        period.paid_at = _now()
        session.add(period)

    session.flush()
    result = {
        "period": _period_summary(session, period),
        "item": _serialize_item_full(session, item),
        "payment": {
            "id": payment.id,
            "amount": payment.amount,
            "currency": payment.currency,
            "amount_usd": payment.amount_usd,
            "payment_method": payment.payment_method,
            "reference": payment.reference,
            "paid_at": payment.paid_at,
            "shift_id": payment.shift_id,
            "affects_cash": payment.affects_cash,
        },
    }
    log_action(
        session=session,
        username=actor.username,
        role=getattr(actor, "role", "user"),
        action="PAY_PAYROLL_ITEM",
        details=(
            audit_detail(
                'Nómina #{id} · @{staff_username}: {payment_currency} {amount} · {payment_method} · saldo={v} · ref={v2}',
                id=period.id,
                staff_username=item.staff_username,
                payment_currency=payment_currency,
                amount=format_money_ve(amount),
                payment_method=payment_method,
                v=format_money_ve(max(net - (paid + amount), 0)),
                v2=payment.reference or '-',
            )
        ),
    )
    result, replayed = commit_idempotent(
        session, idem_key, "payroll_payment", idem_payload, result
    )
    if replayed:
        return result
    session.refresh(payment)

    return result


def _recompute_item_payment_state(session: Session, period: PayrollPeriod, item: PayrollItem) -> None:
    active = session.exec(
        select(PayrollPayment)
        .where(PayrollPayment.item_id == item.id, PayrollPayment.status == "ACTIVE")
        .order_by(PayrollPayment.id)
    ).all()
    legal = period.calculation_mode == "VE_LEGAL"
    if legal:
        paid_ves = round(sum(float(row.amount or 0) for row in active if row.currency == "VES"), 2)
        paid_usd = round(sum(float(row.amount or 0) for row in active if row.currency == "USD"), 2)
        item.paid_ves = paid_ves
        item.paid_usd = paid_usd
        item.paid_amount = paid_ves
        ves_done = float(item.net_ves or 0) <= 0 or paid_ves >= float(item.net_ves or 0) - 0.009
        usd_done = float(item.net_usd or 0) <= 0 or paid_usd >= float(item.net_usd or 0) - 0.009
        if ves_done and usd_done:
            item.payment_status = "PAID"
        elif paid_ves > 0 or paid_usd > 0:
            item.payment_status = "PARTIAL"
        else:
            item.payment_status = "UNPAID"
    else:
        paid = round(sum(float(row.amount or 0) for row in active), 2)
        item.paid_amount = paid
        net = round(float(item.net_salary or 0), 2)
        item.payment_status = "PAID" if paid >= net - 0.009 else ("PARTIAL" if paid > 0 else "UNPAID")

    if active:
        latest = active[-1]
        item.paid_at = latest.paid_at
        item.paid_by = latest.paid_by
        item.payment_reference = latest.reference
        item.payment_method = latest.payment_method
    else:
        item.paid_at = None
        item.paid_by = None
        item.payment_reference = None


@router.post("/api/payroll/periods/{period_id}/items/{item_id}/payments/{payment_id}/reverse")
def reverse_item_payment(
    period_id: int,
    item_id: int,
    payment_id: int,
    payload: PaymentReversalPayload,
    session: Session = Depends(get_session),
    actor: Actor = Depends(RequirePermission("payroll:pay")),
):
    period = session.exec(
        select(PayrollPeriod)
        .where(PayrollPeriod.id == period_id)
        .with_for_update()
    ).first()
    if not period:
        raise HTTPException(status_code=404, detail="Período no encontrado")
    # 固定加锁顺序：先锁工资项（与 register_item_payment 一致），再锁付款记录，
    # 串行化同一工资项上的并发付款/逆转，拿到锁后再判断付款状态。
    item = session.exec(
        select(PayrollItem)
        .where(PayrollItem.id == item_id, PayrollItem.period_id == period_id)
        .with_for_update()
    ).first()
    if not item:
        raise HTTPException(status_code=404, detail="Empleado no encontrado en este período")
    payment = session.exec(
        select(PayrollPayment)
        .where(
            PayrollPayment.id == payment_id,
            PayrollPayment.item_id == item_id,
            PayrollPayment.period_id == period_id,
        )
        .with_for_update()
    ).first()
    if not payment:
        raise HTTPException(status_code=404, detail="Pago no encontrado en este empleado")
    if payment.status != "ACTIVE":
        raise HTTPException(status_code=400, detail="El pago ya fue reversado")
    reason = _text(payload.reason, 2000)
    if not reason:
        raise HTTPException(status_code=400, detail="Indique el motivo de reversión")

    payment.status = "REVERSED"
    payment.reversed_at = _now()
    payment.reversed_by = actor.username
    payment.reversal_reason = reason
    session.add(payment)

    _recompute_item_payment_state(session, period, item)
    session.add(item)

    items = session.exec(
        select(PayrollItem).where(PayrollItem.period_id == period_id)
    ).all()
    all_paid = bool(items) and all(row.payment_status == "PAID" for row in items)
    if all_paid:
        period.status = "PAID"
        if not period.paid_at:
            period.paid_at = _now()
    elif period.status == "PAID":
        period.status = "APPROVED"
        period.paid_at = None
    session.add(period)

    log_action(
        session=session,
        username=actor.username,
        role=getattr(actor, "role", "user"),
        action="REVERSE_PAYROLL_PAYMENT",
        details=(
            audit_detail(
                'Nómina #{id} · @{staff_username} · pago #{id2} · {currency} {v} · {reason}',
                id=period.id,
                staff_username=item.staff_username,
                id2=payment.id,
                currency=payment.currency,
                v=format_money_ve(float(payment.amount or 0)),
                reason=reason,
            )
        ),
    )
    session.commit()
    session.refresh(payment)
    session.refresh(item)
    session.refresh(period)

    return {
        "period": _period_summary(session, period),
        "item": _serialize_item_full(session, item),
        "payment": _serialize_payroll_payment(payment),
    }
