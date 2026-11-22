"""工资台账（Nómina）：薪资档案、期间快照、审批治理、逐人付款与 A4 工资单。

一期边界：不写入 Expense、不进入关账现金箱、不重复计入财务。
"""
from __future__ import annotations

import os
import re
from datetime import datetime
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import FileResponse
from pydantic import BaseModel
from sqlmodel import Session, select

from app.config import UPLOAD_DIR
from app.database import get_session
from app.deps import Actor, RequirePermission
from app.models import PayrollItem, PayrollPeriod, PayrollProfile, StaffUser
from app.services.audit import log_action
from app.services.config_service import read_system_settings
from app.services.doc_pdf import build_payroll_pdf
from app.utils.timezone import VENEZUELA_TZ

router = APIRouter(tags=["工资 Nómina"])

PERIOD_STATUSES = {"DRAFT", "APPROVED", "PAID"}
SALARY_TYPES = {"MONTHLY", "BIWEEKLY", "WEEKLY", "DAILY", "HOURLY"}
PAY_FREQUENCIES = {"MONTHLY", "BIWEEKLY", "WEEKLY"}
CURRENCIES = {"USD", "VES"}
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


class PeriodPayload(BaseModel):
    period_start: str
    period_end: str
    note: Optional[str] = None
    staff_ids: Optional[List[int]] = None


class PeriodStatusPayload(BaseModel):
    status: str
    reason: Optional[str] = None


class ItemUpdatePayload(BaseModel):
    id: int
    base_salary: float = 0
    bonus: float = 0
    deductions: float = 0
    currency: str = "USD"
    bcv_rate: float = 0
    payment_method: Optional[str] = None
    notes: Optional[str] = None


class BulkItemsPayload(BaseModel):
    items: List[ItemUpdatePayload]


class PaymentPayload(BaseModel):
    reference: Optional[str] = None


class ProfilePayload(BaseModel):
    salary_type: str = "MONTHLY"
    base_salary: float = 0
    currency: str = "USD"
    pay_frequency: str = "MONTHLY"
    payment_method: Optional[str] = None
    bank_name: Optional[str] = None
    bank_account: Optional[str] = None
    account_holder: Optional[str] = None
    is_active: bool = True
    effective_from: Optional[str] = None
    effective_to: Optional[str] = None
    notes: Optional[str] = None


def _now() -> str:
    return datetime.now(VENEZUELA_TZ).strftime("%Y-%m-%d %H:%M")


def _validate_dates(period_start: str, period_end: str) -> None:
    if not DATE_RE.match(period_start or "") or not DATE_RE.match(period_end or ""):
        raise HTTPException(status_code=400, detail="Formato de fecha inválido (YYYY-MM-DD)")
    if period_start > period_end:
        raise HTTPException(status_code=400, detail="El inicio no puede ser posterior al fin")


def _optional_date(value: Optional[str], field: str) -> Optional[str]:
    value = (value or "").strip()
    if not value:
        return None
    if not DATE_RE.match(value):
        raise HTTPException(status_code=400, detail=f"Formato de fecha inválido en {field}")
    return value


def _money(value: float, field: str) -> float:
    try:
        amount = float(value or 0)
    except (TypeError, ValueError):
        raise HTTPException(status_code=400, detail=f"Valor inválido en {field}")
    if amount < 0:
        raise HTTPException(status_code=400, detail=f"{field} no puede ser negativo")
    return round(amount, 2)


def _text(value: Optional[str], max_length: int) -> Optional[str]:
    value = (value or "").strip()
    if not value:
        return None
    if len(value) > max_length:
        raise HTTPException(status_code=400, detail=f"Texto demasiado largo (máx. {max_length})")
    return value


def _validate_currency(value: str) -> str:
    currency = (value or "USD").upper()
    if currency not in CURRENCIES:
        raise HTTPException(status_code=400, detail="Moneda inválida")
    return currency


def _validate_profile_enum(value: str, allowed: set[str], field: str) -> str:
    normalized = (value or "").upper()
    if normalized not in allowed:
        raise HTTPException(status_code=400, detail=f"{field} inválido")
    return normalized


def _profile_applies(profile: PayrollProfile, period_start: str, period_end: str) -> bool:
    if not profile.is_active:
        return False
    if profile.effective_from and profile.effective_from > period_end:
        return False
    if profile.effective_to and profile.effective_to < period_start:
        return False
    return True


def _serialize_profile(
    staff: StaffUser,
    profile: Optional[PayrollProfile],
    eligible: Optional[bool] = None,
) -> dict:
    return {
        "staff_id": staff.id,
        "staff_username": staff.username,
        "staff_full_name": getattr(staff, "full_name", None),
        "position": getattr(staff, "position", None),
        "department": getattr(staff, "department", None),
        "hire_date": getattr(staff, "hire_date", None),
        "configured": profile is not None,
        "profile_id": profile.id if profile else None,
        "salary_type": profile.salary_type if profile else "MONTHLY",
        "base_salary": profile.base_salary if profile else 0.0,
        "currency": profile.currency if profile else "USD",
        "pay_frequency": profile.pay_frequency if profile else "MONTHLY",
        "payment_method": profile.payment_method if profile else None,
        "bank_name": profile.bank_name if profile else None,
        "bank_account": profile.bank_account if profile else None,
        "account_holder": profile.account_holder if profile else None,
        "is_active": profile.is_active if profile else False,
        "effective_from": profile.effective_from if profile else None,
        "effective_to": profile.effective_to if profile else None,
        "notes": profile.notes if profile else None,
        "updated_at": profile.updated_at if profile else None,
        "updated_by": profile.updated_by if profile else None,
        "eligible": bool(eligible) if eligible is not None else bool(profile and profile.is_active),
    }


def _period_summary(session: Session, period: PayrollPeriod) -> dict:
    items = session.exec(
        select(PayrollItem).where(PayrollItem.period_id == period.id)
    ).all()
    total_usd = 0.0
    total_ves = 0.0
    paid_usd = 0.0
    paid_ves = 0.0
    paid_count = 0
    for item in items:
        currency = (item.currency or "USD").upper()
        net = float(item.net_salary or 0)
        if currency == "VES":
            total_ves += net
        else:
            total_usd += net
        if item.payment_status == "PAID":
            paid_count += 1
            if currency == "VES":
                paid_ves += float(item.paid_amount or 0)
            else:
                paid_usd += float(item.paid_amount or 0)
    count = len(items)
    return {
        "id": period.id,
        "period_start": period.period_start,
        "period_end": period.period_end,
        "status": period.status,
        "note": period.note,
        "created_at": period.created_at,
        "created_by": period.created_by,
        "approved_by": period.approved_by,
        "approved_at": period.approved_at,
        "paid_at": period.paid_at,
        "reopen_count": int(period.reopen_count or 0),
        "reopen_reason": period.reopen_reason,
        "reopened_by": period.reopened_by,
        "reopened_at": period.reopened_at,
        "items_count": count,
        "paid_count": paid_count,
        "unpaid_count": count - paid_count,
        # total_net 保持“USD 口径”，跨币种不混加；VES 单独返回。
        "total_net": round(total_usd, 2),
        "total_net_usd": round(total_usd, 2),
        "total_net_ves": round(total_ves, 2),
        "total_paid_usd": round(paid_usd, 2),
        "total_paid_ves": round(paid_ves, 2),
    }


def _serialize_item(item: PayrollItem) -> dict:
    return {
        "id": item.id,
        "period_id": item.period_id,
        "staff_id": item.staff_id,
        "staff_username": item.staff_username,
        "staff_full_name": item.staff_full_name,
        "salary_profile_id": item.salary_profile_id,
        "salary_type": item.salary_type,
        "pay_frequency": item.pay_frequency,
        "profile_base_salary": item.profile_base_salary,
        "snapshot_at": item.snapshot_at,
        "base_salary": item.base_salary,
        "bonus": item.bonus,
        "deductions": item.deductions,
        "net_salary": item.net_salary,
        "currency": item.currency,
        "bcv_rate": item.bcv_rate,
        "payment_method": item.payment_method,
        "payment_status": item.payment_status,
        "paid_amount": item.paid_amount,
        "paid_at": item.paid_at,
        "paid_by": item.paid_by,
        "payment_reference": item.payment_reference,
        "notes": item.notes,
    }


@router.get("/api/payroll/profiles")
def list_profiles(
    period_start: Optional[str] = Query(default=None),
    period_end: Optional[str] = Query(default=None),
    session: Session = Depends(get_session),
    actor: Actor = Depends(RequirePermission("payroll:view")),
):
    if bool(period_start) != bool(period_end):
        raise HTTPException(status_code=400, detail="Indica ambas fechas del período")
    if period_start and period_end:
        _validate_dates(period_start, period_end)

    staff_list = session.exec(select(StaffUser).order_by(StaffUser.username)).all()
    profiles = {
        profile.staff_id: profile
        for profile in session.exec(select(PayrollProfile)).all()
    }
    result = []
    for staff in staff_list:
        profile = profiles.get(staff.id)
        if period_start and period_end:
            eligible = bool(profile and _profile_applies(profile, period_start, period_end))
        else:
            eligible = bool(profile and profile.is_active)
        result.append(_serialize_profile(staff, profile, eligible))
    return result


@router.put("/api/payroll/profiles/{staff_id}")
def upsert_profile(
    staff_id: int,
    payload: ProfilePayload,
    session: Session = Depends(get_session),
    actor: Actor = Depends(RequirePermission("payroll:manage")),
):
    staff = session.get(StaffUser, staff_id)
    if not staff:
        raise HTTPException(status_code=404, detail="Empleado no encontrado")

    salary_type = _validate_profile_enum(payload.salary_type, SALARY_TYPES, "Tipo de salario")
    pay_frequency = _validate_profile_enum(payload.pay_frequency, PAY_FREQUENCIES, "Frecuencia de pago")
    currency = _validate_currency(payload.currency)
    base_salary = _money(payload.base_salary, "Monto base")
    effective_from = _optional_date(payload.effective_from, "Vigencia desde")
    effective_to = _optional_date(payload.effective_to, "Vigencia hasta")
    if effective_from and effective_to and effective_from > effective_to:
        raise HTTPException(status_code=400, detail="La vigencia inicial no puede ser posterior a la final")

    profile = session.exec(
        select(PayrollProfile).where(PayrollProfile.staff_id == staff_id)
    ).first()
    if not profile:
        profile = PayrollProfile(staff_id=staff_id)
        session.add(profile)

    profile.salary_type = salary_type
    profile.base_salary = base_salary
    profile.currency = currency
    profile.pay_frequency = pay_frequency
    profile.payment_method = _text(payload.payment_method, 40)
    profile.bank_name = _text(payload.bank_name, 120)
    profile.bank_account = _text(payload.bank_account, 80)
    profile.account_holder = _text(payload.account_holder, 120)
    profile.is_active = bool(payload.is_active)
    profile.effective_from = effective_from
    profile.effective_to = effective_to
    profile.notes = _text(payload.notes, 2000)
    profile.updated_by = actor.username
    profile.updated_at = _now()
    session.add(profile)
    session.commit()
    session.refresh(profile)

    try:
        log_action(
            session=session,
            username=actor.username,
            role=getattr(actor, "role", "user"),
            action="UPSERT_PAYROLL_PROFILE",
            details=(
                f"Perfil salarial @{staff.username}: {salary_type} {currency} "
                f"{base_salary:.2f} · {pay_frequency} · activo={profile.is_active}"
            ),
        )
    except Exception:
        pass

    return _serialize_profile(staff, profile)


@router.get("/api/payroll/periods")
def list_periods(
    session: Session = Depends(get_session),
    actor: Actor = Depends(RequirePermission("payroll:view")),
):
    periods = session.exec(select(PayrollPeriod).order_by(PayrollPeriod.id.desc())).all()
    return [_period_summary(session, period) for period in periods]


@router.post("/api/payroll/periods")
def create_period(
    payload: PeriodPayload,
    session: Session = Depends(get_session),
    actor: Actor = Depends(RequirePermission("payroll:manage")),
):
    _validate_dates(payload.period_start, payload.period_end)

    overlapping = session.exec(
        select(PayrollPeriod).where(
            PayrollPeriod.period_start <= payload.period_end,
            PayrollPeriod.period_end >= payload.period_start,
        )
    ).first()
    if overlapping:
        raise HTTPException(status_code=400, detail="Ya existe un período que se solapa con estas fechas")

    profiles = session.exec(select(PayrollProfile).order_by(PayrollProfile.staff_id)).all()
    applicable = [
        profile
        for profile in profiles
        if _profile_applies(profile, payload.period_start, payload.period_end)
    ]
    if payload.staff_ids is not None:
        selected_ids = {int(staff_id) for staff_id in payload.staff_ids}
        if not selected_ids:
            raise HTTPException(status_code=400, detail="Selecciona al menos un empleado")
        applicable_ids = {profile.staff_id for profile in applicable}
        invalid_ids = selected_ids - applicable_ids
        if invalid_ids:
            raise HTTPException(
                status_code=400,
                detail="Hay empleados seleccionados sin perfil activo/vigente para este período",
            )
        applicable = [profile for profile in applicable if profile.staff_id in selected_ids]
    if not applicable:
        raise HTTPException(
            status_code=400,
            detail="No hay perfiles salariales activos para este período. Configura al menos un empleado.",
        )

    period = PayrollPeriod(
        period_start=payload.period_start,
        period_end=payload.period_end,
        status="DRAFT",
        note=(payload.note or "").strip() or None,
        created_by=actor.username,
    )
    session.add(period)
    session.commit()
    session.refresh(period)

    snapshot_at = _now()
    for profile in applicable:
        staff = session.get(StaffUser, profile.staff_id)
        if not staff:
            continue
        base_salary = round(float(profile.base_salary or 0), 2)
        session.add(
            PayrollItem(
                period_id=period.id,
                staff_id=staff.id,
                staff_username=staff.username,
                staff_full_name=getattr(staff, "full_name", None),
                salary_profile_id=profile.id,
                salary_type=profile.salary_type,
                pay_frequency=profile.pay_frequency,
                profile_base_salary=base_salary,
                snapshot_at=snapshot_at,
                base_salary=base_salary,
                bonus=0,
                deductions=0,
                net_salary=base_salary,
                currency=profile.currency,
                bcv_rate=0,
                payment_method=profile.payment_method,
                payment_status="UNPAID",
                paid_amount=0,
            )
        )
    session.commit()

    try:
        log_action(
            session=session,
            username=actor.username,
            role=getattr(actor, "role", "user"),
            action="CREATE_PAYROLL_PERIOD",
            details=(
                f"Nómina #{period.id}: {period.period_start} → {period.period_end} · "
                f"{len(applicable)} perfil(es)"
            ),
        )
    except Exception:
        pass

    return _period_summary(session, period)


@router.get("/api/payroll/periods/{period_id}")
def get_period(
    period_id: int,
    session: Session = Depends(get_session),
    actor: Actor = Depends(RequirePermission("payroll:view")),
):
    period = session.get(PayrollPeriod, period_id)
    if not period:
        raise HTTPException(status_code=404, detail="Período no encontrado")
    items = session.exec(
        select(PayrollItem)
        .where(PayrollItem.period_id == period_id)
        .order_by(PayrollItem.staff_username)
    ).all()
    data = _period_summary(session, period)
    data["items"] = [_serialize_item(item) for item in items]
    return data


@router.put("/api/payroll/periods/{period_id}")
def update_period_status(
    period_id: int,
    payload: PeriodStatusPayload,
    session: Session = Depends(get_session),
    actor: Actor = Depends(RequirePermission("payroll:approve")),
):
    period = session.get(PayrollPeriod, period_id)
    if not period:
        raise HTTPException(status_code=404, detail="Período no encontrado")

    target = (payload.status or "").upper()
    if target not in PERIOD_STATUSES:
        raise HTTPException(status_code=400, detail="Estado inválido")
    if target == period.status:
        return _period_summary(session, period)

    items = session.exec(
        select(PayrollItem).where(PayrollItem.period_id == period_id)
    ).all()

    if period.status == "DRAFT" and target == "APPROVED":
        if not items:
            raise HTTPException(status_code=400, detail="El período no tiene empleados")
        period.status = "APPROVED"
        period.approved_by = actor.username
        period.approved_at = _now()
        action = "APPROVE_PAYROLL_PERIOD"
        detail = f"Nómina #{period.id}: aprobada por {actor.username}"
    elif period.status == "APPROVED" and target == "DRAFT":
        if any(item.payment_status == "PAID" for item in items):
            raise HTTPException(
                status_code=400,
                detail="No se puede reabrir: ya existen pagos registrados en este período",
            )
        reason = (payload.reason or "").strip()
        if not reason:
            raise HTTPException(status_code=400, detail="Indica el motivo de reapertura")
        period.status = "DRAFT"
        period.reopen_count = int(period.reopen_count or 0) + 1
        period.reopen_reason = reason
        period.reopened_by = actor.username
        period.reopened_at = _now()
        period.approved_by = None
        period.approved_at = None
        action = "REOPEN_PAYROLL_PERIOD"
        detail = f"Nómina #{period.id}: reabierta por {actor.username}. Motivo: {reason}"
    elif target == "PAID":
        raise HTTPException(
            status_code=400,
            detail="El período se cierra automáticamente cuando todos los empleados estén pagados",
        )
    else:
        raise HTTPException(
            status_code=400,
            detail=f"Transición no permitida: {period.status} → {target}",
        )

    session.add(period)
    session.commit()

    try:
        log_action(
            session=session,
            username=actor.username,
            role=getattr(actor, "role", "user"),
            action=action,
            details=detail,
        )
    except Exception:
        pass

    return _period_summary(session, period)


@router.put("/api/payroll/periods/{period_id}/items")
def update_period_items(
    period_id: int,
    payload: BulkItemsPayload,
    session: Session = Depends(get_session),
    actor: Actor = Depends(RequirePermission("payroll:manage")),
):
    period = session.get(PayrollPeriod, period_id)
    if not period:
        raise HTTPException(status_code=404, detail="Período no encontrado")
    if period.status != "DRAFT":
        raise HTTPException(
            status_code=400,
            detail="Solo se puede editar un período en borrador. Reabre el período para modificarlo.",
        )

    existing = {
        item.id: item
        for item in session.exec(select(PayrollItem).where(PayrollItem.period_id == period_id)).all()
    }

    for row in payload.items:
        item = existing.get(row.id)
        if not item:
            raise HTTPException(status_code=400, detail=f"Empleado #{row.id} no pertenece a este período")
        currency = _validate_currency(row.currency)
        base = _money(row.base_salary, "Sueldo base")
        bonus = _money(row.bonus, "Bono")
        deductions = _money(row.deductions, "Deducciones")
        item.base_salary = base
        item.bonus = bonus
        item.deductions = deductions
        item.net_salary = round(base + bonus - deductions, 2)
        item.currency = currency
        item.bcv_rate = _money(row.bcv_rate, "Tasa BCV")
        item.payment_method = _text(row.payment_method, 40)
        item.notes = _text(row.notes, 2000)
        session.add(item)

    session.commit()

    try:
        log_action(
            session=session,
            username=actor.username,
            role=getattr(actor, "role", "user"),
            action="UPDATE_PAYROLL_ITEMS",
            details=f"Nómina #{period.id}: {len(payload.items)} empleado(s) actualizados",
        )
    except Exception:
        pass

    return _period_summary(session, period)


@router.post("/api/payroll/periods/{period_id}/items/{item_id}/payment")
def register_item_payment(
    period_id: int,
    item_id: int,
    payload: PaymentPayload,
    session: Session = Depends(get_session),
    actor: Actor = Depends(RequirePermission("payroll:pay")),
):
    period = session.get(PayrollPeriod, period_id)
    if not period:
        raise HTTPException(status_code=404, detail="Período no encontrado")
    if period.status != "APPROVED":
        raise HTTPException(status_code=400, detail="Solo se registran pagos en un período aprobado")

    item = session.get(PayrollItem, item_id)
    if not item or item.period_id != period_id:
        raise HTTPException(status_code=404, detail="Empleado no encontrado en este período")
    if item.payment_status == "PAID":
        return {"period": _period_summary(session, period), "item": _serialize_item(item)}

    item.payment_status = "PAID"
    item.paid_amount = round(float(item.net_salary or 0), 2)
    item.paid_at = _now()
    item.paid_by = actor.username
    item.payment_reference = _text(payload.reference, 120)
    session.add(item)

    items = session.exec(
        select(PayrollItem).where(PayrollItem.period_id == period_id)
    ).all()
    all_paid = bool(items) and all(row.payment_status == "PAID" for row in items)
    if all_paid:
        period.status = "PAID"
        period.paid_at = _now()
        session.add(period)

    session.commit()

    try:
        log_action(
            session=session,
            username=actor.username,
            role=getattr(actor, "role", "user"),
            action="PAY_PAYROLL_ITEM",
            details=(
                f"Nómina #{period.id} · @{item.staff_username}: "
                f"{item.currency} {item.paid_amount:.2f} · ref={item.payment_reference or '-'}"
            ),
        )
    except Exception:
        pass

    return {"period": _period_summary(session, period), "item": _serialize_item(item)}


@router.get("/api/payroll/periods/{period_id}/pdf")
def export_period_pdf(
    period_id: int,
    session: Session = Depends(get_session),
    actor: Actor = Depends(RequirePermission("payroll:view")),
):
    period = session.get(PayrollPeriod, period_id)
    if not period:
        raise HTTPException(status_code=404, detail="Período no encontrado")
    items = session.exec(
        select(PayrollItem)
        .where(PayrollItem.period_id == period_id)
        .order_by(PayrollItem.staff_username)
    ).all()

    pdf_path = os.path.join(UPLOAD_DIR, f"payroll_{period.id}.pdf")
    build_payroll_pdf(
        pdf_path=pdf_path,
        period=period,
        items=items,
        settings=read_system_settings(session),
        operator_label=actor.username,
    )
    if not os.path.exists(pdf_path):
        raise HTTPException(status_code=500, detail="PDF generation failed")
    return FileResponse(
        pdf_path,
        media_type="application/pdf",
        filename=f"nomina_{period.period_start}_{period.period_end}.pdf",
    )
