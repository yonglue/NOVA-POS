"""工资台账（Nómina）一期：期间、员工明细、审批状态与 A4 工资单。

一期口径：只做台账与工资单，不写入 Expense、不进入关账现金箱，也不重复计入财务。
"""
from __future__ import annotations

import os
import re
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel
from sqlalchemy import func
from sqlmodel import Session, select

from app.config import UPLOAD_DIR
from app.database import get_session
from app.deps import Actor, RequirePermission
from app.models import PayrollItem, PayrollPeriod, StaffUser
from app.services.audit import log_action
from app.services.config_service import read_system_settings
from app.services.doc_pdf import build_payroll_pdf

router = APIRouter(tags=["工资 Nómina"])

PERIOD_STATUSES = {"DRAFT": "DRAFT", "APPROVED": "APPROVED", "PAID": "PAID"}
STATUS_TRANSITIONS = {"DRAFT": {"APPROVED"}, "APPROVED": {"PAID"}, "PAID": set()}
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


class PeriodPayload(BaseModel):
    period_start: str
    period_end: str
    note: Optional[str] = None


class PeriodStatusPayload(BaseModel):
    status: str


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


def _validate_dates(period_start: str, period_end: str) -> None:
    if not DATE_RE.match(period_start or "") or not DATE_RE.match(period_end or ""):
        raise HTTPException(status_code=400, detail="Formato de fecha inválido (YYYY-MM-DD)")
    if period_start > period_end:
        raise HTTPException(status_code=400, detail="El inicio no puede ser posterior al fin")


def _money(value: float, field: str) -> float:
    try:
        amount = float(value or 0)
    except (TypeError, ValueError):
        raise HTTPException(status_code=400, detail=f"Valor inválido en {field}")
    if amount < 0:
        raise HTTPException(status_code=400, detail=f"{field} no puede ser negativo")
    return round(amount, 2)


def _period_summary(session: Session, period: PayrollPeriod) -> dict:
    count = session.exec(
        select(func.count(PayrollItem.id)).where(PayrollItem.period_id == period.id)
    ).one()
    by_currency = dict(
        session.exec(
            select(PayrollItem.currency, func.coalesce(func.sum(PayrollItem.net_salary), 0))
            .where(PayrollItem.period_id == period.id)
            .group_by(PayrollItem.currency)
        ).all()
    )
    total_usd = round(float(by_currency.get("USD", 0) or 0), 2)
    total_ves = round(float(by_currency.get("VES", 0) or 0), 2)
    return {
        "id": period.id,
        "period_start": period.period_start,
        "period_end": period.period_end,
        "status": period.status,
        "note": period.note,
        "created_at": period.created_at,
        "items_count": int(count or 0),
        # total_net 保持“USD 口径”，跨币种不混加；VES 单独返回。
        "total_net": total_usd,
        "total_net_usd": total_usd,
        "total_net_ves": total_ves,
    }


def _serialize_item(item: PayrollItem) -> dict:
    return {
        "id": item.id,
        "period_id": item.period_id,
        "staff_id": item.staff_id,
        "staff_username": item.staff_username,
        "staff_full_name": item.staff_full_name,
        "base_salary": item.base_salary,
        "bonus": item.bonus,
        "deductions": item.deductions,
        "net_salary": item.net_salary,
        "currency": item.currency,
        "bcv_rate": item.bcv_rate,
        "payment_method": item.payment_method,
        "notes": item.notes,
    }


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

    period = PayrollPeriod(
        period_start=payload.period_start,
        period_end=payload.period_end,
        status="DRAFT",
        note=(payload.note or "").strip() or None,
    )
    session.add(period)
    session.commit()
    session.refresh(period)

    # 按当前员工快照生成 0 金额明细，方便后续逐行填工资。
    staff_list = session.exec(select(StaffUser).order_by(StaffUser.username)).all()
    for staff in staff_list:
        session.add(
            PayrollItem(
                period_id=period.id,
                staff_id=staff.id,
                staff_username=staff.username,
                staff_full_name=getattr(staff, "full_name", None),
            )
        )
    session.commit()

    try:
        log_action(
            session=session,
            username=actor.username,
            role=getattr(actor, "role", "user"),
            action="CREATE_PAYROLL_PERIOD",
            details=f"Nómina #{period.id}: {period.period_start} → {period.period_end}",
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
    actor: Actor = Depends(RequirePermission("payroll:manage")),
):
    period = session.get(PayrollPeriod, period_id)
    if not period:
        raise HTTPException(status_code=404, detail="Período no encontrado")

    target = (payload.status or "").upper()
    if target not in PERIOD_STATUSES:
        raise HTTPException(status_code=400, detail="Estado inválido")
    if target == period.status:
        return _period_summary(session, period)
    if target not in STATUS_TRANSITIONS.get(period.status, set()):
        raise HTTPException(
            status_code=400,
            detail=f"Transición no permitida: {period.status} → {target}",
        )

    period.status = target
    session.add(period)
    session.commit()

    try:
        log_action(
            session=session,
            username=actor.username,
            role=getattr(actor, "role", "user"),
            action="UPDATE_PAYROLL_PERIOD",
            details=f"Nómina #{period.id}: estado → {target}",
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
    if period.status == "PAID":
        raise HTTPException(status_code=400, detail="El período ya está pagado y no admite cambios")

    existing = {
        item.id: item
        for item in session.exec(select(PayrollItem).where(PayrollItem.period_id == period_id)).all()
    }

    for row in payload.items:
        item = existing.get(row.id)
        if not item:
            raise HTTPException(status_code=400, detail=f"Empleado #{row.id} no pertenece a este período")
        currency = (row.currency or "USD").upper()
        if currency not in {"USD", "VES"}:
            raise HTTPException(status_code=400, detail="Moneda inválida")
        base = _money(row.base_salary, "Sueldo base")
        bonus = _money(row.bonus, "Bono")
        deductions = _money(row.deductions, "Deducciones")
        item.base_salary = base
        item.bonus = bonus
        item.deductions = deductions
        item.net_salary = round(base + bonus - deductions, 2)
        item.currency = currency
        item.bcv_rate = _money(row.bcv_rate, "Tasa BCV")
        item.payment_method = (row.payment_method or "").strip() or None
        item.notes = (row.notes or "").strip() or None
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
