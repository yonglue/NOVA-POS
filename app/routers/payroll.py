"""工资（Nómina）：薪资档案、法定概念、成本过账、部分付款、现金/银行结算与工资单。

财务闭环口径：
- 审批 = 权责发生制确认工资成本（工资 + 雇主成本），只进 Finanzas，不碰现金箱；
- 付款 = 结算应付工资，现金付款进入 Caja 班次，银行付款进入银行渠道；
- 不再生成 Expense，避免和工资成本重复计入。
"""
from __future__ import annotations

import json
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
from app.models import (
    Employee,
    PayrollConcept,
    PayrollCost,
    PayrollItem,
    PayrollItemDetail,
    PayrollPayment,
    PayrollPeriod,
    PayrollProfile,
    StaffUser,
)
from app.services import shifts
from app.services.audit import log_action
from app.services.employees import ensure_employee_for_user
from app.services.config_service import read_system_settings
from app.services.doc_pdf import build_payroll_pdf
from app.services.fx import get_effective_rate
from app.utils.timezone import VENEZUELA_TZ

router = APIRouter(tags=["工资 Nómina"])

PERIOD_STATUSES = {"DRAFT", "APPROVED", "PAID"}
SALARY_TYPES = {"MONTHLY", "BIWEEKLY", "WEEKLY", "DAILY", "HOURLY"}
PAY_FREQUENCIES = {"MONTHLY", "BIWEEKLY", "WEEKLY"}
CURRENCIES = {"USD", "VES"}
CONCEPT_KINDS = {"EMPLOYEE_DEDUCTION", "EMPLOYER_CONTRIBUTION"}
CONCEPT_CALCULATIONS = {"PERCENT", "FIXED"}
CONCEPT_BASE_TYPES = {"GROSS", "BASE_SALARY"}
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
CODE_RE = re.compile(r"^[A-Z0-9_]{2,40}$")


class PeriodPayload(BaseModel):
    period_start: str
    period_end: str
    note: Optional[str] = None
    employee_ids: Optional[List[int]] = None
    # 兼容旧客户端：历史参数按 StaffUser -> Employee 自动解析。
    staff_ids: Optional[List[int]] = None


class PeriodStatusPayload(BaseModel):
    status: str
    reason: Optional[str] = None


class ItemUpdatePayload(BaseModel):
    id: int
    base_salary: float = 0
    bonus: float = 0
    deductions: float = 0                 # 兼容旧客户端：无 manual_deductions 时视作手工扣款
    manual_deductions: Optional[float] = None
    currency: str = "USD"
    bcv_rate: float = 0
    payment_method: Optional[str] = None
    notes: Optional[str] = None


class BulkItemsPayload(BaseModel):
    items: List[ItemUpdatePayload]


class PaymentPayload(BaseModel):
    reference: Optional[str] = None
    amount: Optional[float] = None
    payment_method: Optional[str] = None
    bcv_rate: Optional[float] = None
    shift_id: Optional[int] = None


class ConceptPayload(BaseModel):
    code: str
    name: str
    kind: str = "EMPLOYEE_DEDUCTION"
    calculation: str = "PERCENT"
    base_type: str = "GROSS"
    value: float = 0
    cap_amount: float = 0
    is_active: bool = True
    effective_from: Optional[str] = None
    effective_to: Optional[str] = None
    notes: Optional[str] = None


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


def _normalize_payment_method(value: str | None, currency: str) -> str:
    method = (value or "").strip().upper()
    if not method:
        return ""
    if method in ("EFECTIVO", "CASH", "CASH_USD", "CASH_BS"):
        return "CASH_BS" if (currency or "USD").upper() == "VES" else "CASH_USD"
    if method in ("TRANSFERENCIA", "TRANSFER"):
        return "TRANSFER"
    if method in ("PAGO MOVIL", "PAGO_MOVIL", "PAGOMOVIL"):
        return "PAGO_MOVIL"
    if method in ("TARJETA", "CARD", "PUNTO"):
        return "CARD"
    if method in ("ZELLE",):
        return "ZELLE"
    if method in ("USDT",):
        return "USDT"
    return method


def _now() -> str:
    return datetime.now(VENEZUELA_TZ).strftime("%Y-%m-%d %H:%M")


def _resolve_employee(session: Session, record_id: int) -> Employee:
    """按 Employee ID 解析；旧客户端传 StaffUser ID 时自动回填并返回员工档案。"""
    employee = session.get(Employee, record_id)
    if employee:
        return employee
    staff = session.get(StaffUser, record_id)
    if staff:
        employee = ensure_employee_for_user(session, staff)
        session.add(employee)
        return employee
    raise HTTPException(status_code=404, detail="Empleado no encontrado")


def _profile_employee(session: Session, profile: PayrollProfile) -> Optional[Employee]:
    """读取档案员工；旧档案只有 staff_id 时补建 employee 并回写。"""
    if profile.employee_id:
        employee = session.get(Employee, profile.employee_id)
        if employee:
            return employee
    if profile.staff_id:
        staff = session.get(StaffUser, profile.staff_id)
        if staff:
            employee = ensure_employee_for_user(session, staff)
            profile.employee_id = employee.id
            session.add(profile)
            return employee
    return None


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


def _concept_applies(concept: PayrollConcept, period_start: str, period_end: str) -> bool:
    if not concept.is_active:
        return False
    if concept.effective_from and concept.effective_from > period_end:
        return False
    if concept.effective_to and concept.effective_to < period_start:
        return False
    return True


def _serialize_concept(concept: PayrollConcept) -> dict:
    return {
        "id": concept.id,
        "code": concept.code,
        "name": concept.name,
        "kind": concept.kind,
        "calculation": concept.calculation,
        "base_type": concept.base_type,
        "value": concept.value,
        "cap_amount": concept.cap_amount,
        "is_active": concept.is_active,
        "effective_from": concept.effective_from,
        "effective_to": concept.effective_to,
        "notes": concept.notes,
        "updated_by": concept.updated_by,
        "updated_at": concept.updated_at,
        "created_at": concept.created_at,
    }


def _snapshot_concepts(session: Session, period_start: str, period_end: str) -> list[dict]:
    concepts = session.exec(
        select(PayrollConcept).order_by(PayrollConcept.kind, PayrollConcept.code)
    ).all()
    return [
        _serialize_concept(concept)
        for concept in concepts
        if _concept_applies(concept, period_start, period_end)
    ]


def _period_concepts(period: PayrollPeriod) -> list[dict]:
    try:
        raw = json.loads(period.concept_snapshot_json or "[]")
    except Exception:
        return []
    return raw if isinstance(raw, list) else []


def _recalculate_item(session: Session, item: PayrollItem, concepts: list[dict]) -> None:
    """按本期概念快照重算员工扣款、雇主成本、总成本与实发。"""
    gross = round(float(item.base_salary or 0) + float(item.bonus or 0), 2)
    manual = round(float(item.manual_deductions or 0), 2)
    employee_total = 0.0
    employer_total = 0.0

    old_details = session.exec(
        select(PayrollItemDetail).where(PayrollItemDetail.item_id == item.id)
    ).all()
    for detail in old_details:
        session.delete(detail)

    for concept in concepts:
        calculation = (concept.get("calculation") or "PERCENT").upper()
        base_type = (concept.get("base_type") or "GROSS").upper()
        rate = float(concept.get("value") or 0)
        cap = float(concept.get("cap_amount") or 0)
        base_amount = gross if base_type == "GROSS" else float(item.base_salary or 0)
        if cap > 0:
            base_amount = min(base_amount, cap)
        if calculation == "FIXED":
            amount = rate
        else:
            amount = base_amount * rate / 100.0
        amount = round(max(amount, 0.0), 2)
        if amount <= 0:
            continue
        kind = (concept.get("kind") or "EMPLOYEE_DEDUCTION").upper()
        if kind == "EMPLOYER_CONTRIBUTION":
            employer_total += amount
        else:
            employee_total += amount
        session.add(
            PayrollItemDetail(
                item_id=item.id,
                concept_id=concept.get("id"),
                concept_code=concept.get("code") or "CONCEPT",
                concept_name=concept.get("name") or concept.get("code") or "Concepto",
                kind=kind,
                calculation=calculation,
                base_type=base_type,
                rate=rate,
                base_amount=round(base_amount, 2),
                amount=amount,
                currency=item.currency,
            )
        )

    item.gross_salary = gross
    item.deductions = round(manual + employee_total, 2)
    item.employer_contributions = round(employer_total, 2)
    item.total_cost = round(gross + employer_total, 2)
    item.net_salary = round(gross - item.deductions, 2)


def _serialize_detail(detail: PayrollItemDetail) -> dict:
    return {
        "id": detail.id,
        "concept_id": detail.concept_id,
        "concept_code": detail.concept_code,
        "concept_name": detail.concept_name,
        "kind": detail.kind,
        "calculation": detail.calculation,
        "base_type": detail.base_type,
        "rate": detail.rate,
        "base_amount": detail.base_amount,
        "amount": detail.amount,
        "currency": detail.currency,
    }


def _money_in_usd(amount: float, currency: str, rate: float) -> float:
    amount = float(amount or 0)
    if (currency or "USD").upper() == "VES":
        return round(amount / rate, 2) if rate else 0.0
    return round(amount, 2)


def _post_period_cost(
    session: Session,
    period: PayrollPeriod,
    actor: Actor,
    *,
    items: Optional[list[PayrollItem]] = None,
) -> PayrollCost:
    """审批时按权责发生制过账；重复调用返回当前有效版本。"""
    current = session.exec(
        select(PayrollCost)
        .where(PayrollCost.period_id == period.id, PayrollCost.status == "POSTED")
        .order_by(PayrollCost.version.desc())
    ).first()
    if current:
        return current

    if items is None:
        items = session.exec(
            select(PayrollItem).where(PayrollItem.period_id == period.id)
        ).all()
    if not items:
        raise HTTPException(status_code=400, detail="El período no tiene empleados")

    try:
        default_rate = float(get_effective_rate().rate or 0)
    except Exception:
        default_rate = 0.0
    if default_rate <= 0:
        default_rate = max(float(item.bcv_rate or 0) for item in items)

    gross_usd = bonus_usd = employee_deductions_usd = employer_usd = net_usd = total_usd = total_ves = 0.0
    for item in items:
        rate = float(item.bcv_rate or 0) or default_rate
        if not item.gross_salary:
            item.gross_salary = round(float(item.base_salary or 0) + float(item.bonus or 0), 2)
            item.total_cost = round(item.gross_salary + float(item.employer_contributions or 0), 2)
            session.add(item)
        gross = round(float(item.gross_salary or 0), 2)
        bonus = round(float(item.bonus or 0), 2)
        deductions = round(float(item.deductions or 0), 2)
        employer = round(float(item.employer_contributions or 0), 2)
        net = round(float(item.net_salary or 0), 2)
        gross_usd += _money_in_usd(gross, item.currency, rate)
        bonus_usd += _money_in_usd(bonus, item.currency, rate)
        employee_deductions_usd += _money_in_usd(deductions, item.currency, rate)
        employer_usd += _money_in_usd(employer, item.currency, rate)
        net_usd += _money_in_usd(net, item.currency, rate)
        total_usd += _money_in_usd(gross + employer, item.currency, rate)
        if (item.currency or "USD").upper() == "VES":
            total_ves += gross + employer
        else:
            total_ves += (gross + employer) * rate

    version = int(session.exec(
        select(PayrollCost.version)
        .where(PayrollCost.period_id == period.id)
        .order_by(PayrollCost.version.desc())
    ).first() or 0) + 1
    cost = PayrollCost(
        period_id=period.id,
        version=version,
        status="POSTED",
        gross_salary_usd=round(gross_usd, 2),
        bonus_usd=round(bonus_usd, 2),
        employee_deductions_usd=round(employee_deductions_usd, 2),
        employer_contributions_usd=round(employer_usd, 2),
        net_payable_usd=round(net_usd, 2),
        total_cost_usd=round(total_usd, 2),
        total_cost_ves=round(total_ves, 2),
        bcv_rate=round(default_rate, 4),
        posted_at=_now(),
        posted_by=actor.username,
    )
    session.add(cost)
    period.cost_status = "POSTED"
    period.cost_total_usd = cost.total_cost_usd
    period.cost_total_ves = cost.total_cost_ves
    period.cost_posted_at = cost.posted_at
    period.cost_posted_by = actor.username
    session.add(period)
    return cost


def _reverse_period_cost(session: Session, period: PayrollPeriod, actor: Actor, reason: str) -> None:
    current = session.exec(
        select(PayrollCost)
        .where(PayrollCost.period_id == period.id, PayrollCost.status == "POSTED")
        .order_by(PayrollCost.version.desc())
    ).first()
    if current:
        current.status = "REVERSED"
        current.reversed_at = _now()
        current.reversed_by = actor.username
        current.reversal_reason = reason
        session.add(current)
    period.cost_status = "REVERSED"
    session.add(period)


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


def _profile_applies(profile: PayrollProfile, period_start: str, period_end: str) -> bool:
    if not profile.is_active:
        return False
    if profile.effective_from and profile.effective_from > period_end:
        return False
    if profile.effective_to and profile.effective_to < period_start:
        return False
    return True


def _serialize_profile(
    employee: Employee,
    profile: Optional[PayrollProfile],
    staff: Optional[StaffUser] = None,
    eligible: Optional[bool] = None,
) -> dict:
    linked_username = staff.username if staff else None
    return {
        "employee_id": employee.id,
        "employee_code": employee.employee_code,
        "employee_name": employee.full_name,
        "full_name": employee.full_name,
        "status": employee.status,
        "linked_username": linked_username,
        # 兼容旧前端/旧 API：staff_id 只在存在登录账号时有值。
        "staff_id": staff.id if staff else None,
        "staff_username": linked_username or employee.employee_code,
        "staff_full_name": employee.full_name,
        "position": employee.position,
        "department": employee.department,
        "hire_date": employee.hire_date,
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
        "cost_status": period.cost_status,
        "cost_total_usd": period.cost_total_usd,
        "cost_total_ves": period.cost_total_ves,
        "cost_posted_at": period.cost_posted_at,
        "cost_posted_by": period.cost_posted_by,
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
        "employee_id": item.employee_id,
        "employee_code": item.employee_code,
        "employee_name": item.employee_name,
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
        "gross_salary": item.gross_salary,
        "deductions": item.deductions,
        "manual_deductions": item.manual_deductions,
        "employer_contributions": item.employer_contributions,
        "total_cost": item.total_cost,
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


def _serialize_item_full(session: Session, item: PayrollItem) -> dict:
    details = session.exec(
        select(PayrollItemDetail)
        .where(PayrollItemDetail.item_id == item.id)
        .order_by(PayrollItemDetail.id)
    ).all()
    payments = session.exec(
        select(PayrollPayment)
        .where(PayrollPayment.item_id == item.id)
        .order_by(PayrollPayment.id)
    ).all()
    return {
        **_serialize_item(item),
        "details": [_serialize_detail(detail) for detail in details],
        "payments": [
            {
                "id": payment.id,
                "amount": payment.amount,
                "currency": payment.currency,
                "amount_usd": payment.amount_usd,
                "payment_method": payment.payment_method,
                "reference": payment.reference,
                "paid_at": payment.paid_at,
                "paid_by": payment.paid_by,
                "shift_id": payment.shift_id,
                "affects_cash": payment.affects_cash,
                "status": payment.status,
            }
            for payment in payments
        ],
        "remaining_amount": round(float(item.net_salary or 0) - float(item.paid_amount or 0), 2),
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

    profiles = session.exec(select(PayrollProfile)).all()
    changed = False
    for profile in profiles:
        if not profile.employee_id:
            employee = _profile_employee(session, profile)
            changed = changed or employee is not None
    if changed:
        session.commit()

    employees = session.exec(select(Employee).order_by(Employee.employee_code)).all()
    profiles_by_employee = {
        profile.employee_id: profile
        for profile in session.exec(select(PayrollProfile)).all()
        if profile.employee_id
    }
    staff_cache = {
        staff.id: staff
        for staff in session.exec(select(StaffUser)).all()
    }
    result = []
    for employee in employees:
        profile = profiles_by_employee.get(employee.id)
        if period_start and period_end:
            eligible = bool(
                employee.status == "ACTIVE"
                and profile
                and _profile_applies(profile, period_start, period_end)
            )
        else:
            eligible = bool(employee.status == "ACTIVE" and profile and profile.is_active)
        result.append(
            _serialize_profile(
                employee,
                profile,
                staff_cache.get(employee.user_id) if employee.user_id else None,
                eligible,
            )
        )
    return result


@router.put("/api/payroll/profiles/{employee_id}")
def upsert_profile(
    employee_id: int,
    payload: ProfilePayload,
    session: Session = Depends(get_session),
    actor: Actor = Depends(RequirePermission("payroll:manage")),
):
    employee = _resolve_employee(session, employee_id)
    staff = session.get(StaffUser, employee.user_id) if employee.user_id else None

    salary_type = _validate_profile_enum(payload.salary_type, SALARY_TYPES, "Tipo de salario")
    pay_frequency = _validate_profile_enum(payload.pay_frequency, PAY_FREQUENCIES, "Frecuencia de pago")
    currency = _validate_currency(payload.currency)
    base_salary = _money(payload.base_salary, "Monto base")
    effective_from = _optional_date(payload.effective_from, "Vigencia desde")
    effective_to = _optional_date(payload.effective_to, "Vigencia hasta")
    if effective_from and effective_to and effective_from > effective_to:
        raise HTTPException(status_code=400, detail="La vigencia inicial no puede ser posterior a la final")

    profile = session.exec(
        select(PayrollProfile).where(PayrollProfile.employee_id == employee.id)
    ).first()
    if not profile and staff:
        profile = session.exec(
            select(PayrollProfile).where(PayrollProfile.staff_id == staff.id)
        ).first()
    if not profile:
        profile = PayrollProfile(
            employee_id=employee.id,
            staff_id=staff.id if staff else None,
        )
        session.add(profile)
    else:
        profile.employee_id = employee.id
        profile.staff_id = staff.id if staff else None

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
                f"Perfil salarial {employee.employee_code} ({employee.full_name}): "
                f"{salary_type} {currency} {base_salary:.2f} · {pay_frequency} · activo={profile.is_active}"
            ),
        )
    except Exception:
        pass

    return _serialize_profile(employee, profile, staff)


def _concept_values(payload: ConceptPayload) -> dict:
    code = (payload.code or "").strip().upper()
    if not CODE_RE.match(code):
        raise HTTPException(
            status_code=400,
            detail="Código inválido: usa 2-40 caracteres A-Z, 0-9 o guion bajo",
        )
    name = _text(payload.name, 120)
    if not name:
        raise HTTPException(status_code=400, detail="Indica el nombre del concepto")
    kind = (payload.kind or "").upper()
    if kind not in CONCEPT_KINDS:
        raise HTTPException(status_code=400, detail="Tipo de concepto inválido")
    calculation = (payload.calculation or "").upper()
    if calculation not in CONCEPT_CALCULATIONS:
        raise HTTPException(status_code=400, detail="Cálculo inválido")
    base_type = (payload.base_type or "").upper()
    if base_type not in CONCEPT_BASE_TYPES:
        raise HTTPException(status_code=400, detail="Base de cálculo inválida")
    value = _money(payload.value, "Valor")
    if calculation == "PERCENT" and value > 100:
        raise HTTPException(status_code=400, detail="El porcentaje no puede superar 100")
    cap_amount = _money(payload.cap_amount, "Tope")
    effective_from = _optional_date(payload.effective_from, "Vigencia desde")
    effective_to = _optional_date(payload.effective_to, "Vigencia hasta")
    if effective_from and effective_to and effective_from > effective_to:
        raise HTTPException(status_code=400, detail="La vigencia inicial no puede ser posterior a la final")
    return {
        "code": code,
        "name": name,
        "kind": kind,
        "calculation": calculation,
        "base_type": base_type,
        "value": value,
        "cap_amount": cap_amount,
        "is_active": bool(payload.is_active),
        "effective_from": effective_from,
        "effective_to": effective_to,
        "notes": _text(payload.notes, 2000),
    }


@router.get("/api/payroll/concepts")
def list_concepts(
    session: Session = Depends(get_session),
    actor: Actor = Depends(RequirePermission("payroll:view")),
):
    return [
        _serialize_concept(concept)
        for concept in session.exec(
            select(PayrollConcept).order_by(PayrollConcept.kind, PayrollConcept.code)
        ).all()
    ]


@router.post("/api/payroll/concepts")
def create_concept(
    payload: ConceptPayload,
    session: Session = Depends(get_session),
    actor: Actor = Depends(RequirePermission("payroll:manage")),
):
    values = _concept_values(payload)
    existing = session.exec(
        select(PayrollConcept).where(PayrollConcept.code == values["code"])
    ).first()
    if existing:
        raise HTTPException(status_code=400, detail="Ya existe un concepto con este código")
    concept = PayrollConcept(**values, updated_by=actor.username)
    session.add(concept)
    session.commit()
    session.refresh(concept)
    try:
        log_action(
            session=session,
            username=actor.username,
            role=getattr(actor, "role", "user"),
            action="CREATE_PAYROLL_CONCEPT",
            details=f"{concept.code} · {concept.kind} · {concept.calculation} {concept.value}",
        )
    except Exception:
        pass
    return _serialize_concept(concept)


@router.put("/api/payroll/concepts/{concept_id}")
def update_concept(
    concept_id: int,
    payload: ConceptPayload,
    session: Session = Depends(get_session),
    actor: Actor = Depends(RequirePermission("payroll:manage")),
):
    concept = session.get(PayrollConcept, concept_id)
    if not concept:
        raise HTTPException(status_code=404, detail="Concepto no encontrado")
    values = _concept_values(payload)
    duplicate = session.exec(
        select(PayrollConcept).where(
            PayrollConcept.code == values["code"],
            PayrollConcept.id != concept_id,
        )
    ).first()
    if duplicate:
        raise HTTPException(status_code=400, detail="Ya existe un concepto con este código")
    for key, value in values.items():
        setattr(concept, key, value)
    concept.updated_by = actor.username
    concept.updated_at = _now()
    session.add(concept)
    session.commit()
    session.refresh(concept)
    try:
        log_action(
            session=session,
            username=actor.username,
            role=getattr(actor, "role", "user"),
            action="UPDATE_PAYROLL_CONCEPT",
            details=f"{concept.code} · activo={concept.is_active}",
        )
    except Exception:
        pass
    return _serialize_concept(concept)


@router.delete("/api/payroll/concepts/{concept_id}")
def delete_concept(
    concept_id: int,
    session: Session = Depends(get_session),
    actor: Actor = Depends(RequirePermission("payroll:manage")),
):
    concept = session.get(PayrollConcept, concept_id)
    if not concept:
        raise HTTPException(status_code=404, detail="Concepto no encontrado")
    used = session.exec(
        select(PayrollItemDetail.id).where(PayrollItemDetail.concept_id == concept_id)
    ).first()
    if used:
        raise HTTPException(
            status_code=400,
            detail="El concepto ya está usado en un período; desactívalo en lugar de eliminarlo",
        )
    session.delete(concept)
    session.commit()
    try:
        log_action(
            session=session,
            username=actor.username,
            role=getattr(actor, "role", "user"),
            action="DELETE_PAYROLL_CONCEPT",
            details=concept.code,
        )
    except Exception:
        pass
    return {"status": "success"}


@router.get("/api/payroll/costs")
def list_payroll_costs(
    start_date: Optional[str] = Query(default=None),
    end_date: Optional[str] = Query(default=None),
    session: Session = Depends(get_session),
    actor: Actor = Depends(RequirePermission("financial:view")),
):
    """财务口径：只返回当前有效的权责发生制工资成本，供 Finanzas 汇总。"""
    if bool(start_date) != bool(end_date):
        raise HTTPException(status_code=400, detail="Indica ambas fechas")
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

    profiles = session.exec(select(PayrollProfile).order_by(PayrollProfile.employee_id)).all()
    applicable: list[PayrollProfile] = []
    for profile in profiles:
        employee = _profile_employee(session, profile)
        if employee and employee.status == "ACTIVE" and _profile_applies(
            profile, payload.period_start, payload.period_end
        ):
            applicable.append(profile)
    if applicable:
        session.commit()

    selected_ids: Optional[set[int]] = None
    if payload.employee_ids is not None:
        selected_ids = {int(employee_id) for employee_id in payload.employee_ids}
    elif payload.staff_ids is not None:
        # 旧客户端：staff_ids 按 StaffUser -> Employee 解析。
        selected_ids = set()
        for staff_id in payload.staff_ids:
            try:
                selected_ids.add(_resolve_employee(session, int(staff_id)).id)
            except HTTPException:
                raise HTTPException(
                    status_code=400,
                    detail="Hay empleados seleccionados sin perfil activo/vigente para este período",
                )
        session.commit()

    if selected_ids is not None:
        if not selected_ids:
            raise HTTPException(status_code=400, detail="Selecciona al menos un empleado")
        applicable_ids = {profile.employee_id for profile in applicable}
        invalid_ids = selected_ids - applicable_ids
        if invalid_ids:
            raise HTTPException(
                status_code=400,
                detail="Hay empleados seleccionados sin perfil activo/vigente para este período",
            )
        applicable = [profile for profile in applicable if profile.employee_id in selected_ids]
    if not applicable:
        raise HTTPException(
            status_code=400,
            detail="No hay perfiles salariales activos para este período. Configura al menos un empleado.",
        )

    concept_snapshot = _snapshot_concepts(session, payload.period_start, payload.period_end)
    period = PayrollPeriod(
        period_start=payload.period_start,
        period_end=payload.period_end,
        status="DRAFT",
        note=(payload.note or "").strip() or None,
        created_by=actor.username,
        concept_snapshot_json=json.dumps(concept_snapshot, ensure_ascii=False),
    )
    session.add(period)
    session.commit()
    session.refresh(period)

    snapshot_at = _now()
    for profile in applicable:
        employee = _profile_employee(session, profile)
        if not employee:
            continue
        staff = session.get(StaffUser, employee.user_id) if employee.user_id else None
        display_handle = staff.username if staff else employee.employee_code
        base_salary = round(float(profile.base_salary or 0), 2)
        item = PayrollItem(
            period_id=period.id,
            employee_id=employee.id,
            employee_code=employee.employee_code,
            employee_name=employee.full_name,
            staff_id=staff.id if staff else None,
            staff_username=display_handle,
            staff_full_name=employee.full_name,
            salary_profile_id=profile.id,
            salary_type=profile.salary_type,
            pay_frequency=profile.pay_frequency,
            profile_base_salary=base_salary,
            snapshot_at=snapshot_at,
            base_salary=base_salary,
            bonus=0,
            deductions=0,
            manual_deductions=0,
            gross_salary=base_salary,
            employer_contributions=0,
            total_cost=base_salary,
            net_salary=base_salary,
            currency=profile.currency,
            bcv_rate=0,
            payment_method=profile.payment_method,
            payment_status="UNPAID",
            paid_amount=0,
        )
        session.add(item)
        session.flush()
        _recalculate_item(session, item, concept_snapshot)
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
    data["items"] = [_serialize_item_full(session, item) for item in items]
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
        _post_period_cost(session, period, actor, items=items)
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
        _reverse_period_cost(session, period, actor, reason)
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
        manual_deductions = _money(
            row.manual_deductions if row.manual_deductions is not None else row.deductions,
            "Deducciones",
        )
        item.base_salary = base
        item.bonus = bonus
        item.manual_deductions = manual_deductions
        item.currency = currency
        item.bcv_rate = _money(row.bcv_rate, "Tasa BCV")
        item.payment_method = _text(row.payment_method, 40)
        item.notes = _text(row.notes, 2000)
        _recalculate_item(session, item, _period_concepts(period))
        if item.net_salary < 0:
            raise HTTPException(
                status_code=400,
                detail=f"El neto de @{item.staff_username} no puede ser negativo",
            )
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
    net = round(float(item.net_salary or 0), 2)
    paid = round(float(item.paid_amount or 0), 2)
    remaining = round(net - paid, 2)
    if remaining <= 0:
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
            detail=f"El monto supera el saldo pendiente ({item.currency} {remaining:.2f})",
        )

    payment_method = _normalize_payment_method(
        _text(payload.payment_method or item.payment_method, 40), item.currency
    )
    if not payment_method:
        raise HTTPException(status_code=400, detail="Indica la forma de pago")

    bcv_rate = float(payload.bcv_rate or item.bcv_rate or 0)
    if bcv_rate <= 0:
        try:
            bcv_rate = float(get_effective_rate().rate or 0)
        except Exception:
            bcv_rate = 0.0
    if (item.currency or "USD").upper() == "VES" and bcv_rate <= 0:
        raise HTTPException(status_code=400, detail="Indica la tasa BCV para pagos en bolívares")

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

    amount_usd = _money_in_usd(amount, item.currency, bcv_rate)
    payment = PayrollPayment(
        period_id=period.id,
        item_id=item.id,
        employee_id=item.employee_id,
        staff_id=item.staff_id,
        staff_username=item.staff_username,
        amount=amount,
        currency=item.currency,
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

    item.paid_amount = round(paid + amount, 2)
    item.paid_at = _now()
    item.paid_by = actor.username
    item.payment_reference = payment.reference
    item.payment_method = payment_method
    item.payment_status = "PAID" if item.paid_amount >= net - 0.009 else "PARTIAL"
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
    session.refresh(payment)

    try:
        log_action(
            session=session,
            username=actor.username,
            role=getattr(actor, "role", "user"),
            action="PAY_PAYROLL_ITEM",
            details=(
                f"Nómina #{period.id} · @{item.staff_username}: "
                f"{item.currency} {amount:.2f} · {payment_method} · "
                f"saldo={max(net - item.paid_amount, 0):.2f} · ref={payment.reference or '-'}"
            ),
        )
    except Exception:
        pass

    return {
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
