"""工资（Nómina）：预支、福利结算、付款/逆转与银行导出。

分域：
- 档案/参数/概念 → `payroll_master_data.py`
- 期间/明细/审批 → `payroll_periods.py`
- 工资条与周期 PDF → `payroll_payslips.py`

财务闭环口径：
- 审批 = 权责发生制确认工资成本（工资 + 雇主成本），只进 Finanzas，不碰现金箱；
- 付款 = 结算应付工资，现金付款进入 Caja 班次，银行付款进入银行渠道；
- 不再生成 Expense，避免和工资成本重复计入。
"""
from __future__ import annotations

import csv
import io
from datetime import datetime
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import Response
from pydantic import BaseModel
from sqlmodel import Session, select

from app.database import get_session
from app.deps import Actor, RequirePermission
from app.models import (
    Employee,
    PayrollAdvance,
    PayrollBankExport,
    PayrollBenefitLedger,
    PayrollCost,
    PayrollItem,
    PayrollPeriod,
    PayrollSettlement,
    PayrollSettlementPayment,
)
from app.services import shifts
from app.services.audit import log_action
from app.services.doc_pdf import ve_now
from app.services.payroll_bank import build_payroll_bank_txt
from app.services.payroll_advances import serialize_advance
from app.services.payroll_benefits import (
    SETTLEMENT_REASONS,
    benefit_summary,
    calculate_settlement,
    create_prestaciones_quarter,
    parse_date as _benefit_date,
    save_settlement,
    serialize_benefit,
    serialize_settlement,
)
from app.services.payroll_format import (
    money as _money,
    normalize_payment_method as _normalize_payment_method,
    now_label as _now,
    optional_date as _optional_date,
    text as _text,
    validate_currency as _validate_currency,
    validate_dates as _validate_dates,
)
from app.routers.payroll_master_data import _resolve_employee
from app.routers.payroll_master_data import router as payroll_master_data_router
from app.routers.payroll_payslips import router as payroll_payslips_router
from app.routers.payroll_payments import router as payroll_payments_router
from app.routers.payroll_periods import router as payroll_periods_router
from app.services.payroll_periods import _resolve_bcv_rate
from app.utils.timezone import VENEZUELA_TZ

router = APIRouter(tags=["工资 Nómina"])
router.include_router(payroll_master_data_router)
router.include_router(payroll_periods_router)
router.include_router(payroll_payments_router)
router.include_router(payroll_payslips_router)


class AdvanceVoidPayload(BaseModel):
    reason: str
    shift_id: Optional[int] = None


class AdvancePayload(BaseModel):
    employee_id: Optional[int] = None
    staff_id: Optional[int] = None
    amount: float = 0
    currency: str = "VES"
    advance_date: Optional[str] = None
    bcv_rate: Optional[float] = None
    payment_method: Optional[str] = "TRANSFER"
    reference: Optional[str] = None
    notes: Optional[str] = None
    shift_id: Optional[int] = None


class BenefitQuarterPayload(BaseModel):
    period_start: str
    period_end: str
    deposit_date: Optional[str] = None
    notes: Optional[str] = None


class SettlementPayload(BaseModel):
    employee_id: Optional[int] = None
    staff_id: Optional[int] = None
    termination_date: str
    reason: str = "RENUNCIA"
    monthly_normal_ves: Optional[float] = None
    bcv_rate: Optional[float] = None
    years_of_service: Optional[float] = None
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


class SettlementReversalPayload(BaseModel):
    reason: str
    shift_id: Optional[int] = None


class VoidPayload(BaseModel):
    reason: str


def _serialize_cost(cost: PayrollCost, period: PayrollPeriod) -> dict:
    return {
        "id": cost.id,
        "period_id": period.id,
        "version": cost.version,
        "status": cost.status,
        "cost_date": period.period_end,
        "period_start": period.period_start,
        "period_end": period.period_end,
        "gross_salary_usd": cost.gross_salary_usd,
        "bonus_usd": cost.bonus_usd,
        "employee_deductions_usd": cost.employee_deductions_usd,
        "employer_contributions_usd": cost.employer_contributions_usd,
        "net_payable_usd": cost.net_payable_usd,
        "total_cost_usd": cost.total_cost_usd,
        "total_cost_ves": cost.total_cost_ves,
        "bcv_rate": cost.bcv_rate,
        "posted_at": cost.posted_at,
        "posted_by": cost.posted_by,
        "reversed_at": cost.reversed_at,
        "reversed_by": cost.reversed_by,
        "reversal_reason": cost.reversal_reason,
    }


@router.get("/api/payroll/advances")
def list_advances(
    status: Optional[str] = Query(default=None),
    employee_id: Optional[int] = Query(default=None),
    session: Session = Depends(get_session),
    actor: Actor = Depends(RequirePermission("payroll:view")),
):
    query = select(PayrollAdvance)
    if employee_id:
        query = query.where(PayrollAdvance.employee_id == employee_id)
    normalized = (status or "").strip().upper()
    if normalized == "OPEN":
        query = query.where(PayrollAdvance.status.in_(["OPEN", "PARTIAL"]))
    elif normalized:
        query = query.where(PayrollAdvance.status == normalized)
    advances = session.exec(
        query.order_by(PayrollAdvance.advance_date.desc(), PayrollAdvance.id.desc())
    ).all()
    return [serialize_advance(advance) for advance in advances]


@router.post("/api/payroll/advances")
def create_advance(
    payload: AdvancePayload,
    session: Session = Depends(get_session),
    actor: Actor = Depends(RequirePermission("payroll:manage")),
):
    record_id = payload.employee_id or payload.staff_id
    if not record_id:
        raise HTTPException(status_code=400, detail="Seleccione un empleado")
    employee = _resolve_employee(session, int(record_id))
    if (employee.status or "").upper() != "ACTIVE":
        raise HTTPException(status_code=400, detail="El empleado no está activo")

    amount = _money(payload.amount, "Monto del anticipo")
    if amount <= 0:
        raise HTTPException(status_code=400, detail="El monto del anticipo debe ser mayor que cero")
    currency = _validate_currency(payload.currency)
    advance_date = _optional_date(payload.advance_date, "Fecha del anticipo") or datetime.now(
        VENEZUELA_TZ
    ).strftime("%Y-%m-%d")

    rate = float(payload.bcv_rate or 0)
    if rate <= 0 and currency == "USD":
        try:
            rate = float(_resolve_bcv_rate(None) or 0)
        except Exception:
            rate = 0.0
    if currency == "USD" and rate <= 0:
        raise HTTPException(status_code=400, detail="Indique la tasa BCV para un anticipo en USD")
    amount_ves = round(amount if currency == "VES" else amount * rate, 2)
    amount_usd = round(amount if currency == "USD" else (amount / rate if rate > 0 else 0), 2)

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
                detail="El anticipo en efectivo debe usar tu propia caja abierta",
            )
        if not shift:
            raise HTTPException(
                status_code=400,
                detail="Abre una caja antes de registrar un anticipo en efectivo",
            )

    advance = PayrollAdvance(
        employee_id=employee.id,
        employee_code=employee.employee_code,
        employee_name=employee.full_name,
        advance_date=advance_date,
        currency=currency,
        amount=amount,
        bcv_rate=round(rate, 4),
        amount_ves=amount_ves,
        amount_usd=amount_usd,
        deducted_amount=0,
        status="OPEN",
        source="POS_CASH" if affects_cash else "MANUAL",
        payment_method=payment_method,
        shift_id=shift.id if shift else None,
        affects_cash=affects_cash,
        reference=_text(payload.reference, 120),
        notes=_text(payload.notes, 2000),
        created_by=actor.username,
        created_at=_now(),
        updated_at=_now(),
    )
    session.add(advance)
    session.flush()

    if affects_cash and shift:
        movement = shifts.add_movement(
            session,
            shift,
            movement_type="CASH_OUT",
            amount=amount,
            currency=currency,
            exchange_rate=rate,
            reference=f"ANTICIPO {employee.employee_code} #{advance.id}",
            notes=_text(payload.notes, 500) or f"Anticipo a {employee.full_name}",
            created_by=actor.username,
        )
        # 保留现金流水指针，便于审计；“reference”仍是业务参考号。
        advance.shift_id = shift.id
        session.add(advance)
        session.add(movement)

    log_action(
        session=session,
        username=actor.username,
        role=getattr(actor, "role", "user"),
        action="CREATE_PAYROLL_ADVANCE",
        details=(
            f"Anticipo #{advance.id} · {employee.employee_code} · "
            f"{currency} {amount:.2f} · {payment_method} · caja={advance.shift_id or '-'}"
        ),
    )
    session.commit()
    session.refresh(advance)

    return serialize_advance(advance)


@router.post("/api/payroll/advances/{advance_id}/void")
def void_advance(
    advance_id: int,
    payload: AdvanceVoidPayload,
    session: Session = Depends(get_session),
    actor: Actor = Depends(RequirePermission("payroll:manage")),
):
    advance = session.get(PayrollAdvance, advance_id)
    if not advance:
        raise HTTPException(status_code=404, detail="Anticipo no encontrado")
    if advance.status == "VOID":
        raise HTTPException(status_code=400, detail="El anticipo ya está anulado")
    if float(advance.deducted_amount or 0) > 0.009:
        raise HTTPException(
            status_code=400,
            detail="El anticipo ya tiene deducciones; primero revierte la nómina que lo descontó",
        )
    reason = _text(payload.reason, 2000)
    if not reason:
        raise HTTPException(status_code=400, detail="Indique el motivo de anulación")

    shift = None
    if advance.affects_cash:
        shift = shifts.get_open_shift(session, actor.username)
        if payload.shift_id and (not shift or shift.id != payload.shift_id):
            raise HTTPException(
                status_code=400,
                detail="La anulación en efectivo debe usar tu propia caja abierta",
            )
        if not shift:
            raise HTTPException(
                status_code=400,
                detail="Abre una caja antes de anular un anticipo en efectivo",
            )

    if advance.affects_cash and shift:
        movement = shifts.add_movement(
            session,
            shift,
            movement_type="CASH_IN",
            amount=float(advance.amount or 0),
            currency=advance.currency,
            exchange_rate=float(advance.bcv_rate or 0),
            reference=f"REV ANTICIPO {advance.employee_code} #{advance.id}",
            notes=reason[:500],
            created_by=actor.username,
        )
        session.add(movement)

    advance.status = "VOID"
    advance.voided_at = _now()
    advance.voided_by = actor.username
    advance.void_reason = reason
    advance.updated_at = _now()
    session.add(advance)
    log_action(
        session=session,
        username=actor.username,
        role=getattr(actor, "role", "user"),
        action="VOID_PAYROLL_ADVANCE",
        details=f"Anticipo #{advance.id} · {advance.employee_code} · {advance.currency} {float(advance.amount or 0):.2f} · {reason}",
    )
    session.commit()
    session.refresh(advance)
    return serialize_advance(advance)


def _benefit_today() -> str:
    return datetime.now(VENEZUELA_TZ).strftime("%Y-%m-%d")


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


@router.get("/api/payroll/benefits")
def list_benefits(
    as_of: Optional[str] = Query(default=None),
    session: Session = Depends(get_session),
    actor: Actor = Depends(RequirePermission("payroll:view")),
):
    on_date = _optional_date(as_of, "as_of") or _benefit_today()
    try:
        return benefit_summary(session, as_of=on_date)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@router.get("/api/payroll/benefits/ledger")
def list_benefit_ledger(
    employee_id: Optional[int] = Query(default=None),
    session: Session = Depends(get_session),
    actor: Actor = Depends(RequirePermission("payroll:view")),
):
    query = select(PayrollBenefitLedger)
    if employee_id:
        query = query.where(PayrollBenefitLedger.employee_id == employee_id)
    rows = session.exec(query.order_by(PayrollBenefitLedger.period_end.desc(), PayrollBenefitLedger.id.desc())).all()
    return [serialize_benefit(row) for row in rows]


@router.post("/api/payroll/benefits/prestaciones")
def create_prestaciones(
    payload: BenefitQuarterPayload,
    session: Session = Depends(get_session),
    actor: Actor = Depends(RequirePermission("payroll:manage")),
):
    period_start = _optional_date(payload.period_start, "Desde")
    period_end = _optional_date(payload.period_end, "Hasta")
    if not period_start or not period_end:
        raise HTTPException(status_code=400, detail="Indique el trimestre completo")
    try:
        created = create_prestaciones_quarter(
            session,
            period_start=period_start,
            period_end=period_end,
            deposit_date=_optional_date(payload.deposit_date, "Fecha de depósito"),
            actor=actor.username,
            notes=_text(payload.notes, 2000),
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    session.flush()
    rows = [serialize_benefit(row) for row in created]
    session.commit()
    return {"created": len(rows), "rows": rows}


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
        details=f"Liquidación #{row.id} · {employee.employee_code} · Bs {row.total_ves:.2f}",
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
    row = session.get(PayrollSettlement, settlement_id)
    if not row:
        raise HTTPException(status_code=404, detail="Liquidación no encontrada")
    if row.status != "DRAFT":
        raise HTTPException(status_code=400, detail="Solo se puede confirmar un borrador")
    row.status = "CONFIRMED"
    row.approved_by = actor.username
    row.approved_at = _now()
    row.updated_at = _now()
    session.add(row)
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
    row = session.get(PayrollSettlement, settlement_id)
    if not row:
        raise HTTPException(status_code=404, detail="Liquidación no encontrada")
    if row.status != "CONFIRMED":
        raise HTTPException(status_code=400, detail="Solo se paga una liquidación confirmada")

    currency = _validate_currency(payload.currency)
    rate = float(payload.bcv_rate or row.bcv_rate or 0)
    if rate <= 0:
        rate = _resolve_bcv_rate(None)
    if currency == "USD" and rate <= 0:
        raise HTTPException(status_code=400, detail="Indique la tasa BCV para pagar en USD")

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
            detail=f"El monto supera el saldo pendiente (Bs {remaining:.2f})",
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

    log_action(
        session=session,
        username=actor.username,
        role=getattr(actor, "role", "user"),
        action="PAY_PAYROLL_SETTLEMENT",
        details=(
            f"Liquidación #{row.id} · {row.employee_code} · {currency} {amount:.2f} · "
            f"{payment_method} · estado={row.status}"
        ),
    )
    session.commit()
    session.refresh(row)
    session.refresh(payment)
    return {
        "settlement": serialize_settlement(row),
        "payment": _serialize_settlement_payment(payment),
    }


@router.post("/api/payroll/settlements/{settlement_id}/payments/{payment_id}/reverse")
def reverse_settlement_payment(
    settlement_id: int,
    payment_id: int,
    payload: SettlementReversalPayload,
    session: Session = Depends(get_session),
    actor: Actor = Depends(RequirePermission("payroll:pay")),
):
    row = session.get(PayrollSettlement, settlement_id)
    if not row:
        raise HTTPException(status_code=404, detail="Liquidación no encontrada")
    payment = session.get(PayrollSettlementPayment, payment_id)
    if not payment or payment.settlement_id != settlement_id:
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
        details=f"Liquidación #{row.id} · pago #{payment.id} · {payment.currency} {float(payment.amount or 0):.2f} · {reason}",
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
    row = session.get(PayrollSettlement, settlement_id)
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
        details=f"Liquidación #{row.id} · {row.employee_code} · {reason}",
    )
    session.commit()
    session.refresh(row)
    return serialize_settlement(row)


@router.get("/api/payroll/costs")
def list_payroll_costs(
    start_date: Optional[str] = Query(default=None),
    end_date: Optional[str] = Query(default=None),
    session: Session = Depends(get_session),
    actor: Actor = Depends(RequirePermission("financial:view")),
):
    """财务口径：只返回当前有效的权责发生制工资成本，供 Finanzas 汇总。"""
    if bool(start_date) != bool(end_date):
        raise HTTPException(status_code=400, detail="Indique ambas fechas")
    if start_date and end_date:
        _validate_dates(start_date, end_date)
    costs = session.exec(
        select(PayrollCost)
        .where(PayrollCost.status == "POSTED")
        .order_by(PayrollCost.period_id.desc(), PayrollCost.version.desc())
    ).all()
    result = []
    for cost in costs:
        period = session.get(PayrollPeriod, cost.period_id)
        if not period:
            continue
        if start_date and not (period.period_start <= end_date and period.period_end >= start_date):
            continue
        result.append(_serialize_cost(cost, period))
    return result


@router.get("/api/payroll/periods/{period_id}/summary-csv")
def export_period_summary_csv(
    period_id: int,
    session: Session = Depends(get_session),
    actor: Actor = Depends(RequirePermission("payroll:view")),
):
    """期间汇总：每人一行 + 合计行。

    现有的三种导出都是"发钱"用的（TXT bancario 给银行、PDF 给批次打印、
    逐人 recibo 给员工），没有一张能给会计看"这期一共多少、谁还没付"。
    """
    period = session.get(PayrollPeriod, period_id)
    if not period:
        raise HTTPException(status_code=404, detail="Período no encontrado")
    items = list(
        session.exec(
            select(PayrollItem)
            .where(PayrollItem.period_id == period_id)
            .order_by(PayrollItem.employee_code)
        ).all()
    )
    if not items:
        raise HTTPException(status_code=400, detail="El período no tiene empleados calculados")

    def cell(value) -> str:
        text = str(value if value is not None else "")
        # 姓名/备注以 = + - @ 开头时 Excel 会当公式执行
        return "'" + text if text.startswith(("=", "+", "-", "@")) else text

    def money(value) -> str:
        return f"{float(value or 0):.2f}"

    legal = period.calculation_mode == "VE_LEGAL"
    output = io.StringIO()
    output.write("\ufeff")  # BOM：Windows 版 Excel 打开才不乱码
    writer = csv.writer(output)

    if legal:
        header = [
            "Código", "Empleado", "Tipo", "Base normal Bs", "Base integral Bs",
            "Neto Bs", "Neto USD", "Costo patronal Bs",
            "Pagado Bs", "Pagado USD", "Pendiente Bs", "Pendiente USD", "Estado",
        ]
        writer.writerow(header)
        totals = [0.0] * 9
        for item in items:
            net_ves = float(item.net_ves or 0)
            net_usd = float(item.net_usd or 0)
            paid_ves = float(item.paid_ves or 0)
            paid_usd = float(item.paid_usd or 0)
            values = [
                float(item.normal_base_ves or 0),
                float(item.integral_base_ves or 0),
                net_ves,
                net_usd,
                float(item.employer_cost_ves or 0),
                paid_ves,
                paid_usd,
                net_ves - paid_ves,
                net_usd - paid_usd,
            ]
            for index, value in enumerate(values):
                totals[index] += value
            writer.writerow(
                [
                    cell(item.employee_code or ""),
                    cell(item.employee_name or item.staff_full_name or ""),
                    cell(item.salary_type or ""),
                    *[money(value) for value in values],
                    cell(item.payment_status or ""),
                ]
            )
        writer.writerow(
            ["TOTAL", cell(f"{len(items)} empleados"), "", *[money(v) for v in totals], ""]
        )
    else:
        header = [
            "Código", "Empleado", "Tipo", "Moneda",
            "Salario base", "Bonos", "Bruto", "Deducciones", "Neto",
            "Pagado", "Pendiente", "Estado",
        ]
        writer.writerow(header)
        totals = [0.0] * 7
        for item in items:
            net = float(item.net_salary or 0)
            paid = float(item.paid_amount or 0)
            values = [
                float(item.base_salary or 0),
                float(item.bonus or 0),
                float(item.gross_salary or 0),
                float(item.deductions or 0),
                net,
                paid,
                net - paid,
            ]
            for index, value in enumerate(values):
                totals[index] += value
            writer.writerow(
                [
                    cell(item.employee_code or ""),
                    cell(item.employee_name or item.staff_full_name or ""),
                    cell(item.salary_type or ""),
                    cell((item.currency or "USD").upper()),
                    *[money(value) for value in values],
                    cell(item.payment_status or ""),
                ]
            )
        writer.writerow(
            ["TOTAL", cell(f"{len(items)} empleados"), "", "", *[money(v) for v in totals], ""]
        )

    output.seek(0)
    filename = f"nomina_{period.period_start}_{period.period_end}_resumen.csv"
    return Response(
        content=output.getvalue(),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.get("/api/payroll/periods/{period_id}/bank-txt")
def export_period_bank_txt(
    period_id: int,
    currency: str = Query("VES"),
    session: Session = Depends(get_session),
    actor: Actor = Depends(RequirePermission("payroll:view")),
):
    period = session.get(PayrollPeriod, period_id)
    if not period:
        raise HTTPException(status_code=404, detail="Período no encontrado")
    if period.status not in {"APPROVED", "PAID"}:
        raise HTTPException(
            status_code=400,
            detail="Aprueba el período antes de exportar el archivo bancario",
        )
    try:
        data = build_payroll_bank_txt(session, period, currency=currency)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    if data["row_count"] == 0:
        raise HTTPException(
            status_code=400,
            detail=f"No hay pagos transferibles en {data['currency']} para exportar; revise banco/cuenta y forma de pago",
        )

    session.add(
        PayrollBankExport(
            period_id=period.id,
            currency=data["currency"],
            filename=data["filename"],
            sha256=data["sha256"],
            row_count=data["row_count"],
            total_amount=float(data["total"]),
            exported_at=ve_now(),
            exported_by=actor.username,
        )
    )
    session.commit()
    return Response(
        content=data["content"],
        media_type="text/plain; charset=utf-8",
        headers={
            "Content-Disposition": f'attachment; filename="{data["filename"]}"',
            "X-Bank-Txt-SHA256": data["sha256"],
            "X-Bank-Txt-Count": str(data["row_count"]),
            "X-Bank-Txt-Skipped": str(data["skipped"]),
            "X-Bank-Txt-Total": f"{data['total']:.2f}",
            "X-Bank-Txt-Version": data["version"],
        },
    )


@router.get("/api/payroll/periods/{period_id}/bank-exports")
def list_period_bank_exports(
    period_id: int,
    session: Session = Depends(get_session),
    actor: Actor = Depends(RequirePermission("payroll:view")),
):
    period = session.get(PayrollPeriod, period_id)
    if not period:
        raise HTTPException(status_code=404, detail="Período no encontrado")
    rows = session.exec(
        select(PayrollBankExport)
        .where(PayrollBankExport.period_id == period_id)
        .order_by(PayrollBankExport.id.desc())
    ).all()
    return [
        {
            "id": row.id,
            "currency": row.currency,
            "filename": row.filename,
            "sha256": row.sha256,
            "row_count": row.row_count,
            "total_amount": float(row.total_amount or 0),
            "exported_at": row.exported_at,
            "exported_by": row.exported_by,
        }
        for row in rows
    ]


