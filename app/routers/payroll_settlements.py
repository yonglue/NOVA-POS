"""工资结算路由：离职结算的预览、创建、确认、付款、逆转与作废。

资金口径与工资付款一致：现金付款必须绑定操作员自己的 OPEN 班次并写班次流水；
结算确认只改状态，不产生现金流水。
"""

from __future__ import annotations

import math
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlmodel import Session, select

from app.utils.formatting import format_money_ve
from app.database import get_session
from app.deps import Actor, RequirePermission
from app.models import Employee, PayrollSettlement, PayrollSettlementPayment
from app.routers.payroll_master_data import _resolve_employee
from app.services import shifts
from app.services.audit import audit_detail, log_action
from app.services.idempotency import commit_idempotent, operation_key, replay_or_conflict
from app.services.payroll_benefits import (
    SETTLEMENT_REASONS,
    calculate_settlement,
    parse_date as _benefit_date,
    save_settlement,
    serialize_settlement,
)
from app.services.payroll_format import (
    money as _money,
    normalize_payment_method as _normalize_payment_method,
    now_label as _now,
    optional_date as _optional_date,
    text as _text,
    validate_currency as _validate_currency,
)
from app.services.payroll_periods import _resolve_bcv_rate


router = APIRouter(tags=["工资 Nómina"])


class SettlementPayload(BaseModel):
    employee_id: Optional[int] = None
    staff_id: Optional[int] = None
    termination_date: str
    reason: str = "RENUNCIA"
    monthly_normal_ves: Optional[float] = None
    bcv_rate: Optional[float] = None
    years_of_service: Optional[float] = Field(default=None, ge=0)
    vacation_days: float = 0
    vacation_bonus_days: float = 0
    utilidades_days: float = 0
    pending_salary_ves: float = 0
    other_income_ves: float = 0
    other_deductions_ves: float = 0
    notes: Optional[str] = None


class SettlementPaymentPayload(BaseModel):
    amount: Optional[float] = None
    currency: str = "VES"
    payment_method: Optional[str] = "TRANSFER"
    reference: Optional[str] = None
    bcv_rate: Optional[float] = None
    shift_id: Optional[int] = None
    request_id: Optional[str] = Field(default=None, max_length=64)


class SettlementReversalPayload(BaseModel):
    reason: str
    shift_id: Optional[int] = None


class VoidPayload(BaseModel):
    reason: str


def _settlement_input(payload: SettlementPayload, session: Session) -> tuple[Employee, dict]:
    record_id = payload.employee_id or payload.staff_id
    if not record_id:
        raise HTTPException(status_code=400, detail="Seleccione un empleado")
    employee = _resolve_employee(session, int(record_id))
    reason = (payload.reason or "RENUNCIA").strip().upper()
    if reason not in SETTLEMENT_REASONS:
        raise HTTPException(status_code=400, detail="Motivo de liquidación inválido")
    termination_date = _optional_date(payload.termination_date, "Fecha de terminación")
    if not termination_date:
        raise HTTPException(status_code=400, detail="Indique la fecha de terminación")
    try:
        _benefit_date(termination_date, "termination_date")
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    if payload.years_of_service is not None and (not math.isfinite(payload.years_of_service) or payload.years_of_service < 0):
        raise HTTPException(status_code=400, detail="Años de servicio inválidos")
    bcv_rate = float(payload.bcv_rate or 0)
    if bcv_rate <= 0:
        bcv_rate = float(_resolve_bcv_rate(None) or 0)
    data = {
        "termination_date": termination_date,
        "reason": reason,
        "monthly_normal_ves": _money(payload.monthly_normal_ves or 0, "Salario mensual VES") or None,
        "bcv_rate": bcv_rate,
        "years_of_service": payload.years_of_service,
        "vacation_days": _money(payload.vacation_days or 0, "Días de vacaciones"),
        "vacation_bonus_days": _money(payload.vacation_bonus_days or 0, "Días de bono vacacional"),
        "utilidades_days": _money(payload.utilidades_days or 0, "Días de utilidades"),
        "pending_salary_ves": _money(payload.pending_salary_ves or 0, "Salario pendiente"),
        "other_income_ves": _money(payload.other_income_ves or 0, "Otros ingresos"),
        "other_deductions_ves": _money(payload.other_deductions_ves or 0, "Otras deducciones"),
    }
    return employee, data


@router.get("/api/payroll/settlements")
def list_settlements(
    status: Optional[str] = Query(default=None),
    session: Session = Depends(get_session),
    actor: Actor = Depends(RequirePermission("payroll:view")),
):
    query = select(PayrollSettlement)
    normalized = (status or "").strip().upper()
    if normalized:
        query = query.where(PayrollSettlement.status == normalized)
    rows = session.exec(query.order_by(PayrollSettlement.termination_date.desc(), PayrollSettlement.id.desc())).all()
    return [serialize_settlement(row) for row in rows]


@router.post("/api/payroll/settlements/preview")
def preview_settlement(
    payload: SettlementPayload,
    session: Session = Depends(get_session),
    actor: Actor = Depends(RequirePermission("payroll:view")),
):
    employee, data = _settlement_input(payload, session)
    try:
        return calculate_settlement(session, employee=employee, **data)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@router.post("/api/payroll/settlements")
def create_settlement(
    payload: SettlementPayload,
    session: Session = Depends(get_session),
    actor: Actor = Depends(RequirePermission("payroll:manage")),
):
    employee, data = _settlement_input(payload, session)
    try:
        calc = calculate_settlement(session, employee=employee, **data)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    row = save_settlement(session, employee=employee, data=calc, actor=actor.username, notes=_text(payload.notes, 2000))
    session.add(row)
    log_action(
        session=session,
        username=actor.username,
        role=getattr(actor, "role", "user"),
        action="CREATE_PAYROLL_SETTLEMENT",
        details=audit_detail(
            'Liquidación #{id} · {employee_code} · Bs {total_ves}',
            id=row.id,
            employee_code=employee.employee_code,
            total_ves=format_money_ve(row.total_ves),
        ),
    )
    session.commit()
    session.refresh(row)
    return serialize_settlement(row)


@router.post("/api/payroll/settlements/{settlement_id}/confirm")
def confirm_settlement(
    settlement_id: int,
    session: Session = Depends(get_session),
    actor: Actor = Depends(RequirePermission("payroll:approve")),
):
    row = session.exec(
        select(PayrollSettlement)
        .where(PayrollSettlement.id == settlement_id)
        .with_for_update()
    ).first()
    if not row:
        raise HTTPException(status_code=404, detail="Liquidación no encontrada")
    if row.status != "DRAFT":
        raise HTTPException(status_code=400, detail="Solo se puede confirmar un borrador")
    row.status = "CONFIRMED"
    row.approved_by = actor.username
    row.approved_at = _now()
    row.updated_at = _now()
    session.add(row)
    log_action(
        session=session,
        username=actor.username,
        role=getattr(actor, "role", "user"),
        action="CONFIRM_PAYROLL_SETTLEMENT",
        details=audit_detail(
            'Liquidación #{id} · {employee_code} · Bs {v} confirmada',
            id=row.id,
            employee_code=row.employee_code,
            v=format_money_ve(float(row.total_ves or 0)),
        ),
    )
    session.commit()
    session.refresh(row)
    return serialize_settlement(row)


def _serialize_settlement_payment(row: PayrollSettlementPayment) -> dict:
    return {
        "id": row.id,
        "settlement_id": row.settlement_id,
        "employee_id": row.employee_id,
        "amount": float(row.amount or 0),
        "currency": row.currency,
        "amount_ves": float(row.amount_ves or 0),
        "amount_usd": float(row.amount_usd or 0),
        "bcv_rate": float(row.bcv_rate or 0),
        "payment_method": row.payment_method,
        "reference": row.reference,
        "shift_id": row.shift_id,
        "affects_cash": bool(row.affects_cash),
        "status": row.status,
        "paid_at": row.paid_at,
        "paid_by": row.paid_by,
        "reversed_at": row.reversed_at,
        "reversed_by": row.reversed_by,
        "reversal_reason": row.reversal_reason,
    }


@router.get("/api/payroll/settlements/{settlement_id}/payments")
def list_settlement_payments(
    settlement_id: int,
    session: Session = Depends(get_session),
    actor: Actor = Depends(RequirePermission("payroll:view")),
):
    if not session.get(PayrollSettlement, settlement_id):
        raise HTTPException(status_code=404, detail="Liquidación no encontrada")
    rows = session.exec(
        select(PayrollSettlementPayment)
        .where(PayrollSettlementPayment.settlement_id == settlement_id)
        .order_by(PayrollSettlementPayment.id)
    ).all()
    return [_serialize_settlement_payment(row) for row in rows]


@router.post("/api/payroll/settlements/{settlement_id}/payment")
def register_settlement_payment(
    settlement_id: int,
    payload: SettlementPaymentPayload,
    session: Session = Depends(get_session),
    actor: Actor = Depends(RequirePermission("payroll:pay")),
):
    req_id = (payload.request_id or "").strip() or None
    idem_key = operation_key("payroll_settlement_payment", req_id)
    idem_payload = {
        "settlement_id": settlement_id,
        **payload.model_dump(exclude={"request_id"}, mode="json"),
    }
    replayed = replay_or_conflict(session, idem_key, "payroll_settlement_payment", idem_payload)
    if replayed is not None:
        return replayed

    row = session.exec(
        select(PayrollSettlement)
        .where(PayrollSettlement.id == settlement_id)
        .with_for_update()
    ).first()
    if not row:
        raise HTTPException(status_code=404, detail="Liquidación no encontrada")

    # 等锁期间同 request_id 的首笔可能已提交，拿到锁后再复查一次幂等记录。
    replayed = replay_or_conflict(session, idem_key, "payroll_settlement_payment", idem_payload)
    if replayed is not None:
        return replayed
    if row.status != "CONFIRMED":
        raise HTTPException(status_code=400, detail="Solo se paga una liquidación confirmada")

    currency = _validate_currency(payload.currency)
    rate = float(payload.bcv_rate or row.bcv_rate or 0)
    if rate <= 0:
        rate = _resolve_bcv_rate(None)
    if rate <= 0:
        raise HTTPException(status_code=400, detail="Indique la tasa BCV para registrar el pago")

    total = round(float(row.total_ves or 0), 2)
    paid_ves = round(float(row.paid_ves or 0), 2)
    paid_usd = round(float(row.paid_usd or 0), 2)
    paid_equiv = round(float(row.paid_equiv_ves or 0), 2)
    remaining = round(total - paid_equiv, 2)
    if remaining <= 0.009:
        raise HTTPException(status_code=400, detail="La liquidación no tiene saldo pendiente")

    if payload.amount is None:
        amount = remaining if currency == "VES" else round(remaining / rate, 6)
    else:
        amount = _money(payload.amount, "Monto del pago")
    if amount <= 0:
        raise HTTPException(status_code=400, detail="El monto del pago debe ser mayor que cero")
    amount_ves = round(amount if currency == "VES" else amount * rate, 2)
    if amount_ves > remaining + 0.05:
        raise HTTPException(
            status_code=400,
            detail=f"El monto supera el saldo pendiente (Bs {format_money_ve(remaining)})",
        )

    payment_method = _normalize_payment_method(
        _text(payload.payment_method or "TRANSFER", 40), currency
    )
    if not payment_method:
        raise HTTPException(status_code=400, detail="Indique la forma de pago")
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

    payment = PayrollSettlementPayment(
        settlement_id=row.id,
        employee_id=row.employee_id,
        amount=amount,
        currency=currency,
        amount_ves=amount_ves,
        amount_usd=round(amount if currency == "USD" else amount / rate, 6) if rate > 0 else 0.0,
        bcv_rate=round(rate, 4),
        payment_method=payment_method,
        reference=_text(payload.reference, 120),
        shift_id=shift.id if shift else None,
        affects_cash=affects_cash,
        status="ACTIVE",
        paid_at=_now(),
        paid_by=actor.username,
    )
    session.add(payment)
    if currency == "VES":
        row.paid_ves = round(paid_ves + amount, 2)
    else:
        row.paid_usd = round(paid_usd + amount, 6)
    paid_equiv = round(paid_equiv + amount_ves, 2)
    row.paid_equiv_ves = paid_equiv
    if paid_equiv >= total - 0.05:
        row.status = "PAID"
        row.paid_at = _now()
        row.paid_by = actor.username
    row.updated_at = _now()
    session.add(row)
    session.flush()

    if affects_cash and shift:
        movement = shifts.add_movement(
            session,
            shift,
            movement_type="CASH_OUT",
            amount=amount,
            currency=currency,
            exchange_rate=rate,
            reference=f"LIQUIDACION {row.employee_code} #{row.id}",
            notes=_text(payload.reference, 500) or f"Liquidación a {row.employee_name}",
            created_by=actor.username,
        )
        session.add(movement)

    result = {
        "settlement": serialize_settlement(row),
        "payment": _serialize_settlement_payment(payment),
    }
    log_action(
        session=session,
        username=actor.username,
        role=getattr(actor, "role", "user"),
        action="PAY_PAYROLL_SETTLEMENT",
        details=(
            audit_detail(
                'Liquidación #{id} · {employee_code} · {currency} {amount} · {payment_method} · estado={status}',
                id=row.id,
                employee_code=row.employee_code,
                currency=currency,
                amount=format_money_ve(amount),
                payment_method=payment_method,
                status=row.status,
            )
        ),
    )
    result, replayed = commit_idempotent(
        session, idem_key, "payroll_settlement_payment", idem_payload, result
    )
    if replayed:
        return result
    session.refresh(row)
    session.refresh(payment)
    return result


@router.post("/api/payroll/settlements/{settlement_id}/payments/{payment_id}/reverse")
def reverse_settlement_payment(
    settlement_id: int,
    payment_id: int,
    payload: SettlementReversalPayload,
    session: Session = Depends(get_session),
    actor: Actor = Depends(RequirePermission("payroll:pay")),
):
    row = session.exec(
        select(PayrollSettlement)
        .where(PayrollSettlement.id == settlement_id)
        .with_for_update()
    ).first()
    if not row:
        raise HTTPException(status_code=404, detail="Liquidación no encontrada")
    payment = session.exec(
        select(PayrollSettlementPayment)
        .where(
            PayrollSettlementPayment.id == payment_id,
            PayrollSettlementPayment.settlement_id == settlement_id,
        )
        .with_for_update()
    ).first()
    if not payment:
        raise HTTPException(status_code=404, detail="Pago no encontrado")
    if payment.status != "ACTIVE":
        raise HTTPException(status_code=400, detail="El pago ya fue reversado")
    reason = _text(payload.reason, 2000)
    if not reason:
        raise HTTPException(status_code=400, detail="Indique el motivo del reverso")

    shift = None
    if payment.affects_cash:
        shift = shifts.get_open_shift(session, actor.username)
        if payload.shift_id and (not shift or shift.id != payload.shift_id):
            raise HTTPException(
                status_code=400,
                detail="El reverso en efectivo debe usar tu propia caja abierta",
            )
        if not shift:
            raise HTTPException(
                status_code=400,
                detail="Abre una caja antes de reversar un pago en efectivo",
            )

    payment.status = "REVERSED"
    payment.reversed_at = _now()
    payment.reversed_by = actor.username
    payment.reversal_reason = reason
    session.add(payment)
    session.flush()

    if payment.affects_cash and shift:
        movement = shifts.add_movement(
            session,
            shift,
            movement_type="CASH_IN",
            amount=float(payment.amount or 0),
            currency=payment.currency,
            exchange_rate=float(payment.bcv_rate or 0),
            reference=f"REV LIQUIDACION {row.employee_code} #{row.id}-{payment.id}",
            notes=reason[:500],
            created_by=actor.username,
        )
        session.add(movement)

    active = session.exec(
        select(PayrollSettlementPayment).where(
            PayrollSettlementPayment.settlement_id == row.id,
            PayrollSettlementPayment.status == "ACTIVE",
        )
    ).all()
    row.paid_ves = round(sum(float(p.amount_ves or 0) for p in active if p.currency == "VES"), 2)
    row.paid_usd = round(sum(float(p.amount or 0) for p in active if p.currency == "USD"), 6)
    row.paid_equiv_ves = round(sum(float(p.amount_ves or 0) for p in active), 2)
    if round(float(row.total_ves or 0) - float(row.paid_equiv_ves or 0), 2) > 0.05:
        row.status = "CONFIRMED"
        row.paid_at = None
        row.paid_by = None
    row.updated_at = _now()
    session.add(row)
    log_action(
        session=session,
        username=actor.username,
        role=getattr(actor, "role", "user"),
        action="REVERSE_PAYROLL_SETTLEMENT_PAYMENT",
        details=audit_detail(
            'Liquidación #{id} · pago #{id2} · {currency} {v} · {reason}',
            id=row.id,
            id2=payment.id,
            currency=payment.currency,
            v=format_money_ve(float(payment.amount or 0)),
            reason=reason,
        ),
    )
    session.commit()
    session.refresh(row)
    session.refresh(payment)
    return {
        "settlement": serialize_settlement(row),
        "payment": _serialize_settlement_payment(payment),
    }


@router.post("/api/payroll/settlements/{settlement_id}/void")
def void_settlement(
    settlement_id: int,
    payload: VoidPayload,
    session: Session = Depends(get_session),
    actor: Actor = Depends(RequirePermission("payroll:manage")),
):
    row = session.exec(
        select(PayrollSettlement)
        .where(PayrollSettlement.id == settlement_id)
        .with_for_update()
    ).first()
    if not row:
        raise HTTPException(status_code=404, detail="Liquidación no encontrada")
    if row.status == "PAID":
        raise HTTPException(status_code=400, detail="Una liquidación pagada no se puede anular")
    reason = _text(payload.reason, 2000)
    if not reason:
        raise HTTPException(status_code=400, detail="Indique el motivo de anulación")
    paid = float(row.paid_equiv_ves or 0)
    if paid > 0.01:
        raise HTTPException(
            status_code=400,
            detail="Con pagos registrados no se puede anular; primero registra el reverso",
        )
    row.status = "VOID"
    row.void_reason = reason
    row.voided_by = actor.username
    row.voided_at = _now()
    row.updated_at = _now()
    session.add(row)
    log_action(
        session=session,
        username=actor.username,
        role=getattr(actor, "role", "user"),
        action="VOID_PAYROLL_SETTLEMENT",
        details=audit_detail(
            'Liquidación #{id} · {employee_code} · {reason}',
            id=row.id,
            employee_code=row.employee_code,
            reason=reason,
        ),
    )
    session.commit()
    session.refresh(row)
    return serialize_settlement(row)
