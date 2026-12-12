"""工资（Nómina）装配入口 + 预支路由。

分域：
- 档案/参数/概念 → `payroll_master_data.py`
- 期间/明细/审批/成本 → `payroll_periods.py`
- 付款/逆转 → `payroll_payments.py`
- 福利 → `payroll_benefits.py`
- 离职结算 → `payroll_settlements.py`
- 汇总 CSV / 银行 TXT / 导出留痕 → `payroll_exports.py`
- 工资条与周期 PDF → `payroll_payslips.py`

财务闭环口径：
- 审批 = 权责发生制确认工资成本（工资 + 雇主成本），只进 Finanzas，不碰现金箱；
- 付款 = 结算应付工资，现金付款进入 Caja 班次，银行付款进入银行渠道；
- 不再生成 Expense，避免和工资成本重复计入。
"""
from __future__ import annotations

from datetime import datetime
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel
from sqlmodel import Session, select

from app.database import get_session
from app.deps import Actor, RequirePermission
from app.models import PayrollAdvance
from app.services import shifts
from app.services.audit import log_action
from app.services.payroll_advances import serialize_advance
from app.services.payroll_format import (
    money as _money,
    normalize_payment_method as _normalize_payment_method,
    now_label as _now,
    optional_date as _optional_date,
    text as _text,
    validate_currency as _validate_currency,
)
from app.routers.payroll_master_data import _resolve_employee
from app.routers.payroll_master_data import router as payroll_master_data_router
from app.routers.payroll_benefits import router as payroll_benefits_router
from app.routers.payroll_exports import router as payroll_exports_router
from app.routers.payroll_payments import router as payroll_payments_router
from app.routers.payroll_settlements import router as payroll_settlements_router
from app.routers.payroll_periods import router as payroll_periods_router
from app.routers.payroll_payslips import router as payroll_payslips_router
from app.services.payroll_periods import _resolve_bcv_rate
from app.utils.timezone import VENEZUELA_TZ

router = APIRouter(tags=["工资 Nómina"])
router.include_router(payroll_master_data_router)
router.include_router(payroll_periods_router)
router.include_router(payroll_payments_router)
router.include_router(payroll_exports_router)
router.include_router(payroll_benefits_router)
router.include_router(payroll_settlements_router)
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


