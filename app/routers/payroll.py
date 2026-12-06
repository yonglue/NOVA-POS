"""工资（Nómina）：薪资档案、法定概念、成本过账、部分付款、现金/银行结算与工资单。

财务闭环口径：
- 审批 = 权责发生制确认工资成本（工资 + 雇主成本），只进 Finanzas，不碰现金箱；
- 付款 = 结算应付工资，现金付款进入 Caja 班次，银行付款进入银行渠道；
- 不再生成 Expense，避免和工资成本重复计入。
"""
from __future__ import annotations

import hashlib
import csv
import io
import json
import os
import re
from pathlib import Path
from datetime import date, datetime, timedelta
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import FileResponse, Response
from pydantic import BaseModel
from sqlmodel import Session, select

from app.config import UPLOAD_DIR
from app.database import get_session
from app.deps import Actor, RequirePermission
from app.models import (
    Employee,
    PayrollAdvance,
    PayrollBankExport,
    PayrollBenefitLedger,
    PayrollConcept,
    PayrollCost,
    PayrollItem,
    PayrollItemComponent,
    PayrollItemDetail,
    PayrollPayment,
    PayrollPayslipIssue,
    PayrollPeriod,
    PayrollProfile,
    PayrollParameter,
    PayrollProfileVersion,
    PayrollSettlement,
    PayrollSettlementPayment,
    StaffUser,
)
from app.services import shifts
from app.services.audit import log_action
from app.services.employees import ensure_employee_for_user
from app.services.config_service import read_system_settings
from app.services.idempotency import commit_idempotent, operation_key, replay_or_conflict
from app.services.doc_pdf import (
    build_payroll_pdf,
    build_payroll_slip_80mm_pdf,
    build_payroll_slip_pdf,
    ve_now,
)
from app.services.fx import get_effective_rate
from app.services.payroll_bank import build_payroll_bank_txt
from app.services.payroll_seed import (
    active_parameter_values,
    build_engine_parameters,
    parameter_snapshot_json,
)
from app.services.payroll_bridge import apply_ve_calculation
from app.services.payroll_advances import apply_advances_to_item, serialize_advance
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
from app.utils.timezone import VENEZUELA_TZ

router = APIRouter(tags=["工资 Nómina"])

PAYSLIP_TEMPLATE_A4 = "A4_2UP_V2"
PAYSLIP_TEMPLATE_80MM = "80MM_V1"

PERIOD_STATUSES = {"DRAFT", "APPROVED", "PAID"}
SALARY_TYPES = {"MONTHLY", "BIWEEKLY", "WEEKLY", "DAILY", "HOURLY"}
PAY_FREQUENCIES = {"MONTHLY", "BIWEEKLY", "WEEKLY"}
CURRENCIES = {"USD", "VES"}
CONCEPT_KINDS = {"EMPLOYEE_DEDUCTION", "EMPLOYER_CONTRIBUTION"}
CONCEPT_CALCULATIONS = {"PERCENT", "FIXED"}
CONCEPT_BASE_TYPES = {"GROSS", "BASE_SALARY"}
CONCEPT_CALC_BASES = {"NORMAL", "INTEGRAL", "UTILIDADES", "TOTAL_REMUNERATION", "NON_SALARY", "GROSS"}
CONCEPT_PERIODICITIES = {"WEEKLY", "MONTHLY", "QUARTERLY", "ANNUAL", "PER_PAYROLL"}
SALARY_MODES = {"PERIOD", "MONTHLY", "LEGACY_PERIOD"}
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
CODE_RE = re.compile(r"^[A-Z0-9_]{2,40}$")


class PeriodPayload(BaseModel):
    period_start: str
    period_end: str
    calculation_mode: Optional[str] = None
    bcv_rate: Optional[float] = None
    internal_rate: Optional[float] = None
    note: Optional[str] = None
    employee_ids: Optional[List[int]] = None
    # 兼容旧客户端：历史参数按 StaffUser -> Employee 自动解析。
    staff_ids: Optional[List[int]] = None


class ParameterPayload(BaseModel):
    code: str
    name: str
    category: str = "LEGAL"
    value: float = 0
    unit: str = "PERCENT"
    currency: str = "VES"
    effective_from: str
    effective_to: Optional[str] = None
    version: str = "1"
    status: str = "DRAFT"
    legal_ref: Optional[str] = None
    source_url: Optional[str] = None
    notes: Optional[str] = None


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


class ConceptPayload(BaseModel):
    code: str
    name: str
    kind: str = "EMPLOYEE_DEDUCTION"
    calculation: str = "PERCENT"
    base_type: str = "GROSS"
    calc_base: str = "NORMAL"
    periodicity: str = "PER_PAYROLL"
    value: float = 0
    cap_amount: float = 0
    cap_min_wages: float = 0
    currency: Optional[str] = None
    legal_ref: Optional[str] = None
    is_active: bool = True
    effective_from: Optional[str] = None
    effective_to: Optional[str] = None
    notes: Optional[str] = None


class ProfilePayload(BaseModel):
    salary_type: str = "MONTHLY"
    base_salary: float = 0
    salary_mode: str = "PERIOD"
    monthly_base_ves: float = 0
    monthly_base_usd: float = 0
    cestaticket_usd: float = 0
    foreign_bonus_usd: float = 0
    bonus_is_salarial: bool = False
    utilidades_days: int = 30
    vacation_days: int = 15
    vacation_bonus_days: int = 15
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


def _resolve_bcv_rate(value: Optional[float]) -> float:
    if value is not None and float(value) > 0:
        return float(value)
    try:
        settings = read_system_settings()
        if settings and str(getattr(settings, "bcv_rate_mode", "auto") or "auto") == "manual":
            manual = float(getattr(settings, "bcv_rate", 0) or 0)
            if manual > 0:
                return manual
    except Exception:
        pass
    try:
        return float(get_effective_rate().rate or 0)
    except Exception:
        return 0.0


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
        "calc_base": concept.calc_base,
        "periodicity": concept.periodicity,
        "value": concept.value,
        "cap_amount": concept.cap_amount,
        "cap_min_wages": float(concept.cap_min_wages or 0),
        "currency": concept.currency,
        "legal_ref": concept.legal_ref,
        "is_active": concept.is_active,
        "effective_from": concept.effective_from,
        "effective_to": concept.effective_to,
        "notes": concept.notes,
        "updated_by": concept.updated_by,
        "updated_at": concept.updated_at,
        "created_at": concept.created_at,
    }


def _serialize_parameter(parameter: PayrollParameter) -> dict:
    return {
        "id": parameter.id,
        "code": parameter.code,
        "name": parameter.name,
        "category": parameter.category,
        "value": float(parameter.value or 0),
        "unit": parameter.unit,
        "currency": parameter.currency,
        "effective_from": parameter.effective_from,
        "effective_to": parameter.effective_to,
        "version": parameter.version,
        "status": parameter.status,
        "legal_ref": parameter.legal_ref,
        "source_url": parameter.source_url,
        "notes": parameter.notes,
        "created_by": parameter.created_by,
        "approved_by": parameter.approved_by,
        "created_at": parameter.created_at,
        "updated_at": parameter.updated_at,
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
        "calc_base": detail.calc_base,
        "rule_version": detail.rule_version,
        "legal_ref": detail.legal_ref,
        "weeks": detail.weeks,
        "rate": detail.rate,
        "base_normal_ves": float(detail.base_normal_ves or 0),
        "base_integral_ves": float(detail.base_integral_ves or 0),
        "base_amount": detail.base_amount,
        "amount": detail.amount,
        "amount_ves": float(detail.amount_ves or 0),
        "amount_usd": float(detail.amount_usd or 0),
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

    default_rate = float(period.bcv_rate or 0)
    if default_rate <= 0:
        try:
            default_rate = float(get_effective_rate().rate or 0)
        except Exception:
            default_rate = 0.0
    if default_rate <= 0:
        default_rate = max(float(item.bcv_rate or 0) for item in items)

    gross_usd = bonus_usd = employee_deductions_usd = employer_usd = net_usd = total_usd = total_ves = 0.0
    legal_mode = period.calculation_mode == "VE_LEGAL"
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
        if legal_mode:
            # VE: employer_cost_ves already includes salary + employer cost + USD benefits.
            cost_ves = round(float(item.employer_cost_ves or 0), 2)
            total_ves += cost_ves
            total_usd += _money_in_usd(cost_ves, "VES", rate)
            net_usd += round(float(item.net_usd or 0), 2)
            continue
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
        "salary_mode": profile.salary_mode if profile else "PERIOD",
        "monthly_base_ves": float(profile.monthly_base_ves or 0) if profile else 0.0,
        "monthly_base_usd": float(profile.monthly_base_usd or 0) if profile else 0.0,
        "cestaticket_usd": float(profile.cestaticket_usd or 0) if profile else 0.0,
        "foreign_bonus_usd": float(profile.foreign_bonus_usd or 0) if profile else 0.0,
        "bonus_is_salarial": bool(profile.bonus_is_salarial) if profile else False,
        "utilidades_days": int(profile.utilidades_days or 30) if profile else 30,
        "vacation_days": int(profile.vacation_days or 15) if profile else 15,
        "vacation_bonus_days": int(profile.vacation_bonus_days or 15) if profile else 15,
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
        if period.calculation_mode == "VE_LEGAL":
            total_ves += float(item.net_ves or 0)
            total_usd += float(item.net_usd or 0)
        else:
            currency = (item.currency or "USD").upper()
            net = float(item.net_salary or 0)
            if currency == "VES":
                total_ves += net
            else:
                total_usd += net
        if period.calculation_mode == "VE_LEGAL":
            paid_ves += float(item.paid_ves or 0)
            paid_usd += float(item.paid_usd or 0)
            if item.payment_status == "PAID":
                paid_count += 1
        elif item.payment_status == "PAID":
            paid_count += 1
            if (item.currency or "USD").upper() == "VES":
                paid_ves += float(item.paid_amount or 0)
            else:
                paid_usd += float(item.paid_amount or 0)
    count = len(items)
    return {
        "id": period.id,
        "period_start": period.period_start,
        "period_end": period.period_end,
        "period_type": period.period_type,
        "calculation_mode": period.calculation_mode,
        "status": period.status,
        "bcv_rate": float(period.bcv_rate or 0),
        "minimum_wage_ves": float(period.minimum_wage_ves or 0),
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
        "normal_base_ves": float(item.normal_base_ves or 0),
        "integral_base_ves": float(item.integral_base_ves or 0),
        "ivss_weeks": int(item.ivss_weeks or 0),
        "net_ves": float(item.net_ves or 0),
        "net_usd": float(item.net_usd or 0),
        "paid_ves": float(item.paid_ves or 0),
        "paid_usd": float(item.paid_usd or 0),
        "advance_deduction_ves": float(item.advance_deduction_ves or 0),
        "advance_deduction_usd": float(item.advance_deduction_usd or 0),
        "employer_cost_ves": float(item.employer_cost_ves or 0),
        "internal_cost_ves": float(item.internal_cost_ves or 0),
        "bcv_rate": item.bcv_rate,
        "payment_method": item.payment_method,
        "payment_status": item.payment_status,
        "paid_amount": item.paid_amount,
        "paid_at": item.paid_at,
        "paid_by": item.paid_by,
        "payment_reference": item.payment_reference,
        "notes": item.notes,
    }


def _serialize_payroll_payment(payment: PayrollPayment) -> dict:
    return {
        "id": payment.id,
        "amount": float(payment.amount or 0),
        "currency": payment.currency,
        "amount_usd": float(payment.amount_usd or 0),
        "bcv_rate": float(payment.bcv_rate or 0),
        "payment_method": payment.payment_method,
        "reference": payment.reference,
        "paid_at": payment.paid_at,
        "paid_by": payment.paid_by,
        "shift_id": payment.shift_id,
        "affects_cash": bool(payment.affects_cash),
        "status": payment.status,
        "reversed_at": payment.reversed_at,
        "reversed_by": payment.reversed_by,
        "reversal_reason": payment.reversal_reason,
    }


def _serialize_component(component: PayrollItemComponent) -> dict:
    return {
        "id": component.id,
        "code": component.code,
        "name": component.name,
        "kind": component.kind,
        "amount_original": float(component.amount_original or 0),
        "currency": component.currency,
        "bcv_rate": float(component.bcv_rate or 0),
        "amount_ves": float(component.amount_ves or 0),
        "amount_usd": float(component.amount_usd or 0),
        "is_salary": bool(component.is_salary),
        "affects_normal": bool(component.affects_normal),
        "affects_integral": bool(component.affects_integral),
        "affects_ivss": bool(component.affects_ivss),
        "affects_rpe": bool(component.affects_rpe),
        "affects_faov": bool(component.affects_faov),
        "affects_inces": bool(component.affects_inces),
        "affects_prestaciones": bool(component.affects_prestaciones),
        "affects_pension": bool(component.affects_pension),
        "legal_ref": component.legal_ref,
        "source": component.source,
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
    components = session.exec(
        select(PayrollItemComponent)
        .where(PayrollItemComponent.item_id == item.id)
        .order_by(PayrollItemComponent.id)
    ).all()
    return {
        **_serialize_item(item),
        "components": [_serialize_component(component) for component in components],
        "details": [_serialize_detail(detail) for detail in details],
        "payments": [_serialize_payroll_payment(payment) for payment in payments],
        "remaining_amount": round(float(item.net_salary or 0) - float(item.paid_amount or 0), 2),
        "remaining_ves": round(max(float(item.net_ves or 0) - float(item.paid_ves or 0), 0), 2),
        "remaining_usd": round(max(float(item.net_usd or 0) - float(item.paid_usd or 0), 0), 2),
    }


@router.get("/api/payroll/profiles")
def list_profiles(
    period_start: Optional[str] = Query(default=None),
    period_end: Optional[str] = Query(default=None),
    session: Session = Depends(get_session),
    actor: Actor = Depends(RequirePermission("payroll:view")),
):
    if bool(period_start) != bool(period_end):
        raise HTTPException(status_code=400, detail="Indique ambas fechas del período")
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
    provided = payload.model_fields_set

    salary_type = _validate_profile_enum(payload.salary_type, SALARY_TYPES, "Tipo de salario")
    pay_frequency = _validate_profile_enum(payload.pay_frequency, PAY_FREQUENCIES, "Frecuencia de pago")
    currency = _validate_currency(payload.currency)
    base_salary = _money(payload.base_salary, "Monto base")
    salary_mode = (payload.salary_mode or "PERIOD").upper()
    if salary_mode not in SALARY_MODES:
        raise HTTPException(status_code=400, detail="Modo salarial inválido")
    monthly_base_ves = _money(payload.monthly_base_ves, "Salario mensual VES")
    monthly_base_usd = _money(payload.monthly_base_usd, "Salario mensual USD")
    cestaticket_usd = _money(payload.cestaticket_usd, "Cestaticket USD")
    foreign_bonus_usd = _money(payload.foreign_bonus_usd, "Bono extranjero USD")
    for field, raw in (("utilidades_days", payload.utilidades_days), ("vacation_days", payload.vacation_days), ("vacation_bonus_days", payload.vacation_bonus_days)):
        try:
            days = int(raw)
        except (TypeError, ValueError):
            raise HTTPException(status_code=400, detail=f"{field} inválido")
        if days < 0 or days > 365:
            raise HTTPException(status_code=400, detail=f"{field} fuera de rango")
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
    if "salary_mode" in provided:
        profile.salary_mode = salary_mode
    if "monthly_base_ves" in provided:
        profile.monthly_base_ves = monthly_base_ves
    if "monthly_base_usd" in provided:
        profile.monthly_base_usd = monthly_base_usd
    if "cestaticket_usd" in provided:
        profile.cestaticket_usd = cestaticket_usd
    if "foreign_bonus_usd" in provided:
        profile.foreign_bonus_usd = foreign_bonus_usd
    if "bonus_is_salarial" in provided:
        profile.bonus_is_salarial = bool(payload.bonus_is_salarial)
    if "utilidades_days" in provided:
        profile.utilidades_days = int(payload.utilidades_days)
    if "vacation_days" in provided:
        profile.vacation_days = int(payload.vacation_days)
    if "vacation_bonus_days" in provided:
        profile.vacation_bonus_days = int(payload.vacation_bonus_days)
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
    session.flush()

    if effective_from:
        version = session.exec(
            select(PayrollProfileVersion).where(
                PayrollProfileVersion.employee_id == employee.id,
                PayrollProfileVersion.effective_from == effective_from,
            )
        ).first()
        if not version:
            version = PayrollProfileVersion(
                profile_id=profile.id,
                employee_id=employee.id,
                effective_from=effective_from,
                created_by=actor.username,
                created_at=_now(),
            )
        version.effective_to = effective_to
        version.salary_mode = profile.salary_mode
        version.monthly_base_ves = profile.monthly_base_ves
        version.monthly_base_usd = profile.monthly_base_usd
        version.cestaticket_usd = profile.cestaticket_usd
        version.foreign_bonus_usd = profile.foreign_bonus_usd
        version.bonus_is_salarial = profile.bonus_is_salarial
        version.utilidades_days = profile.utilidades_days
        version.vacation_days = profile.vacation_days
        version.vacation_bonus_days = profile.vacation_bonus_days
        session.add(version)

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
    session.commit()

    return _serialize_profile(employee, profile, staff)


def _concept_values(payload: ConceptPayload) -> dict:
    code = (payload.code or "").strip().upper()
    if not CODE_RE.match(code):
        raise HTTPException(
            status_code=400,
            detail="Código inválido: use 2-40 caracteres A-Z, 0-9 o guion bajo",
        )
    name = _text(payload.name, 120)
    if not name:
        raise HTTPException(status_code=400, detail="Indique el nombre del concepto")
    kind = (payload.kind or "").upper()
    if kind not in CONCEPT_KINDS:
        raise HTTPException(status_code=400, detail="Tipo de concepto inválido")
    calculation = (payload.calculation or "").upper()
    if calculation not in CONCEPT_CALCULATIONS:
        raise HTTPException(status_code=400, detail="Cálculo inválido")
    base_type = (payload.base_type or "").upper()
    if base_type not in CONCEPT_BASE_TYPES:
        raise HTTPException(status_code=400, detail="Base de cálculo inválida")
    calc_base = (payload.calc_base or "NORMAL").upper()
    if calc_base not in CONCEPT_CALC_BASES:
        raise HTTPException(status_code=400, detail="Base legal inválida")
    periodicity = (payload.periodicity or "PER_PAYROLL").upper()
    if periodicity not in CONCEPT_PERIODICITIES:
        raise HTTPException(status_code=400, detail="Periodicidad inválida")
    value = _money(payload.value, "Valor")
    if calculation == "PERCENT" and value > 100:
        raise HTTPException(status_code=400, detail="El porcentaje no puede superar 100")
    cap_amount = _money(payload.cap_amount, "Tope")
    cap_min_wages = _money(payload.cap_min_wages, "Tope en salarios mínimos")
    currency = _validate_currency(payload.currency) if payload.currency else None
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
        "calc_base": calc_base,
        "periodicity": periodicity,
        "value": value,
        "cap_amount": cap_amount,
        "cap_min_wages": cap_min_wages,
        "currency": currency,
        "legal_ref": _text(payload.legal_ref, 200),
        "is_active": bool(payload.is_active),
        "effective_from": effective_from,
        "effective_to": effective_to,
        "notes": _text(payload.notes, 2000),
    }


@router.get("/api/payroll/parameters")
def list_parameters(
    on_date: Optional[str] = Query(default=None),
    code: Optional[str] = Query(default=None),
    status: Optional[str] = Query(default=None),
    session: Session = Depends(get_session),
    actor: Actor = Depends(RequirePermission("payroll:view")),
):
    query = select(PayrollParameter)
    if code:
        query = query.where(PayrollParameter.code == code.strip().upper())
    if status:
        query = query.where(PayrollParameter.status == status.strip().upper())
    if on_date:
        query = query.where(PayrollParameter.effective_from <= on_date)
    rows = session.exec(query.order_by(PayrollParameter.code, PayrollParameter.effective_from.desc())).all()
    if on_date:
        rows = [row for row in rows if not row.effective_to or row.effective_to >= on_date]
    return [_serialize_parameter(row) for row in rows]


def _parameter_values(payload: ParameterPayload) -> dict:
    code = (payload.code or "").strip().upper()
    if not CODE_RE.match(code):
        raise HTTPException(status_code=400, detail="Código de parámetro inválido")
    name = _text(payload.name, 120)
    if not name:
        raise HTTPException(status_code=400, detail="Indique el nombre del parámetro")
    category = (payload.category or "LEGAL").strip().upper()
    if len(category) > 24:
        raise HTTPException(status_code=400, detail="Categoría demasiado larga")
    unit = (payload.unit or "PERCENT").strip().upper()
    if unit not in {"PERCENT", "VES", "USD", "MULTIPLIER", "DAYS"}:
        raise HTTPException(status_code=400, detail="Unidad inválida")
    currency = _validate_currency(payload.currency)
    value = _money(payload.value, "Valor")
    effective_from = _optional_date(payload.effective_from, "Vigencia desde")
    if not effective_from:
        raise HTTPException(status_code=400, detail="Indique la vigencia desde")
    effective_to = _optional_date(payload.effective_to, "Vigencia hasta")
    if effective_to and effective_to < effective_from:
        raise HTTPException(status_code=400, detail="La vigencia inicial no puede ser posterior a la final")
    version = _text(payload.version, 40) or "1"
    status = (payload.status or "DRAFT").strip().upper()
    if status not in {"DRAFT", "ACTIVE", "SUPERSEDED"}:
        raise HTTPException(status_code=400, detail="Estado del parámetro inválido")
    return {
        "code": code,
        "name": name,
        "category": category,
        "value": value,
        "unit": unit,
        "currency": currency,
        "effective_from": effective_from,
        "effective_to": effective_to,
        "version": version,
        "status": status,
        "legal_ref": _text(payload.legal_ref, 200),
        "source_url": _text(payload.source_url, 300),
        "notes": _text(payload.notes, 2000),
    }


@router.post("/api/payroll/parameters")
def create_parameter(
    payload: ParameterPayload,
    session: Session = Depends(get_session),
    actor: Actor = Depends(RequirePermission("payroll:manage")),
):
    values = _parameter_values(payload)
    if values["status"] == "ACTIVE":
        raise HTTPException(status_code=400, detail="Crea el parámetro como DRAFT y actívalo aparte")
    duplicate = session.exec(
        select(PayrollParameter).where(
            PayrollParameter.code == values["code"],
            PayrollParameter.effective_from == values["effective_from"],
            PayrollParameter.version == values["version"],
        )
    ).first()
    if duplicate:
        raise HTTPException(status_code=400, detail="Ya existe una versión de este parámetro con la misma vigencia")
    parameter = PayrollParameter(**values, created_by=actor.username, created_at=_now(), updated_at=_now())
    session.add(parameter)
    log_action(
        session=session,
        username=actor.username,
        role=getattr(actor, "role", "user"),
        action="CREATE_PAYROLL_PARAMETER",
        details=f"{parameter.code} {parameter.effective_from} v{parameter.version} = {parameter.value}",
    )
    session.commit()
    session.refresh(parameter)
    return _serialize_parameter(parameter)


@router.post("/api/payroll/parameters/{parameter_id}/activate")
def activate_parameter(
    parameter_id: int,
    session: Session = Depends(get_session),
    actor: Actor = Depends(RequirePermission("payroll:approve")),
):
    parameter = session.get(PayrollParameter, parameter_id)
    if not parameter:
        raise HTTPException(status_code=404, detail="Parámetro no encontrado")
    if parameter.status == "SUPERSEDED":
        raise HTTPException(status_code=400, detail="Una versión reemplazada no puede reactivarse")
    same_code = session.exec(
        select(PayrollParameter)
        .where(
            PayrollParameter.code == parameter.code,
            PayrollParameter.status == "ACTIVE",
            PayrollParameter.id != parameter.id,
        )
        .order_by(PayrollParameter.effective_from.desc())
    ).all()
    for previous in same_code:
        if previous.effective_from <= parameter.effective_from and (not previous.effective_to or previous.effective_to >= parameter.effective_from):
            previous.effective_to = (date.fromisoformat(parameter.effective_from) - timedelta(days=1)).isoformat()
            previous.updated_at = _now()
            session.add(previous)
    parameter.status = "ACTIVE"
    parameter.approved_by = actor.username
    parameter.updated_at = _now()
    session.add(parameter)
    log_action(
        session=session,
        username=actor.username,
        role=getattr(actor, "role", "user"),
        action="ACTIVATE_PAYROLL_PARAMETER",
        details=f"{parameter.code} {parameter.effective_from} v{parameter.version}",
    )
    session.commit()
    session.refresh(parameter)
    return _serialize_parameter(parameter)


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
    log_action(
        session=session,
        username=actor.username,
        role=getattr(actor, "role", "user"),
        action="CREATE_PAYROLL_CONCEPT",
        details=f"{concept.code} · {concept.kind} · {concept.calculation} {concept.value}",
    )
    session.commit()
    session.refresh(concept)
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
    log_action(
        session=session,
        username=actor.username,
        role=getattr(actor, "role", "user"),
        action="UPDATE_PAYROLL_CONCEPT",
        details=f"{concept.code} · activo={concept.is_active}",
    )
    session.commit()
    session.refresh(concept)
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
    concept_code = concept.code
    session.delete(concept)
    log_action(
        session=session,
        username=actor.username,
        role=getattr(actor, "role", "user"),
        action="DELETE_PAYROLL_CONCEPT",
        details=concept_code,
    )
    session.commit()
    return {"status": "success"}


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

    if selected_ids is not None:
        if not selected_ids:
            raise HTTPException(status_code=400, detail="Seleccione al menos un empleado")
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
    rule_values = active_parameter_values(session, payload.period_start)
    engine_params = build_engine_parameters(rule_values)
    requested_mode = (payload.calculation_mode or "").strip().upper()
    if requested_mode and requested_mode not in {"LEGACY", "VE_LEGAL"}:
        raise HTTPException(status_code=400, detail="Modo de cálculo inválido")
    calculation_mode = requested_mode or ("VE_LEGAL" if rule_values else "LEGACY")
    bcv_rate = _resolve_bcv_rate(payload.bcv_rate) if calculation_mode == "VE_LEGAL" else 0.0
    internal_rate = float(payload.internal_rate or bcv_rate or 0)
    if calculation_mode == "VE_LEGAL" and bcv_rate <= 0:
        # 纯 VES 工资可以先不算汇率；但档案里有任何 USD 项时 apply 会明确报错。
        bcv_rate = 0.0
    period = PayrollPeriod(
        period_start=payload.period_start,
        period_end=payload.period_end,
        calculation_mode=calculation_mode,
        status="DRAFT",
        note=(payload.note or "").strip() or None,
        created_by=actor.username,
        bcv_rate=bcv_rate,
        internal_rate=internal_rate,
        minimum_wage_ves=float(engine_params.minimum_wage_ves),
        rule_snapshot_json=parameter_snapshot_json(engine_params, rule_values),
        concept_snapshot_json=json.dumps(concept_snapshot, ensure_ascii=False),
    )
    session.add(period)
    session.flush()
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
        if period.calculation_mode == "VE_LEGAL":
            try:
                apply_ve_calculation(session, period, item, profile)
                apply_advances_to_item(session, period, item, actor.username)
            except ValueError as exc:
                session.rollback()
                raise HTTPException(status_code=400, detail=str(exc))
        else:
            _recalculate_item(session, item, concept_snapshot)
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
    session.commit()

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
            raise HTTPException(status_code=400, detail="Indique el motivo de reapertura")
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
    log_action(
        session=session,
        username=actor.username,
        role=getattr(actor, "role", "user"),
        action=action,
        details=detail,
    )
    session.commit()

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
    if period.calculation_mode == "VE_LEGAL":
        raise HTTPException(
            status_code=400,
            detail="Período calculado con LOTTT: ajusta el perfil salarial y crea un nuevo período; no se edita la base a mano.",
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

    log_action(
        session=session,
        username=actor.username,
        role=getattr(actor, "role", "user"),
        action="UPDATE_PAYROLL_ITEMS",
        details=f"Nómina #{period.id}: {len(payload.items)} empleado(s) actualizados",
    )
    session.commit()

    return _period_summary(session, period)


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

    period = session.get(PayrollPeriod, period_id)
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
            detail=f"El monto supera el saldo pendiente ({payment_currency} {remaining:.2f})",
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
            f"Nómina #{period.id} · @{item.staff_username}: "
            f"{payment_currency} {amount:.2f} · {payment_method} · "
            f"saldo={max(net - (paid + amount), 0):.2f} · ref={payment.reference or '-'}"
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
    period = session.get(PayrollPeriod, period_id)
    if not period:
        raise HTTPException(status_code=404, detail="Período no encontrado")
    item = session.get(PayrollItem, item_id)
    if not item or item.period_id != period_id:
        raise HTTPException(status_code=404, detail="Empleado no encontrado en este período")
    payment = session.get(PayrollPayment, payment_id)
    if not payment or payment.item_id != item_id or payment.period_id != period_id:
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
            f"Nómina #{period.id} · @{item.staff_username} · pago #{payment.id} · "
            f"{payment.currency} {float(payment.amount or 0):.2f} · {reason}"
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


@router.get("/api/payroll/periods/{period_id}/items/{item_id}/payslip")
def export_item_payslip(
    period_id: int,
    item_id: int,
    session: Session = Depends(get_session),
    actor: Actor = Depends(RequirePermission("payroll:view")),
):
    period = session.get(PayrollPeriod, period_id)
    if not period:
        raise HTTPException(status_code=404, detail="Período no encontrado")
    item = session.get(PayrollItem, item_id)
    if not item or item.period_id != period_id:
        raise HTTPException(status_code=404, detail="Empleado no encontrado en este período")
    components = session.exec(
        select(PayrollItemComponent)
        .where(PayrollItemComponent.item_id == item_id)
        .order_by(PayrollItemComponent.id)
    ).all()
    pdf_path = os.path.join(UPLOAD_DIR, f"payslip_{period.id}_{item.id}.pdf")
    build_payroll_slip_pdf(
        pdf_path=pdf_path,
        period=period,
        item=item,
        components=components,
        settings=read_system_settings(session),
        operator_label=actor.username,
    )
    if not os.path.exists(pdf_path):
        raise HTTPException(status_code=500, detail="PDF generation failed")
    code = (item.employee_code or item.staff_username or item.id)
    doc_no = f"REC-{period.id}-{item.id}"
    copy_no = len(
        session.exec(
            select(PayrollPayslipIssue).where(
                PayrollPayslipIssue.item_id == item.id,
                PayrollPayslipIssue.template_version == PAYSLIP_TEMPLATE_A4,
            )
        ).all()
    ) + 1
    digest = hashlib.sha256(Path(pdf_path).read_bytes()).hexdigest()
    session.add(
        PayrollPayslipIssue(
            period_id=period.id,
            item_id=item.id,
            employee_id=item.employee_id,
            employee_code=str(code),
            doc_no=doc_no,
            copy_no=copy_no,
            issued_at=ve_now(),
            issued_by=actor.username,
            pdf_sha256=digest,
            template_version=PAYSLIP_TEMPLATE_A4,
        )
    )
    session.commit()
    return FileResponse(
        pdf_path,
        media_type="application/pdf",
        filename=f"recibo_{code}_{period.period_start}.pdf",
        headers={
            "X-Payslip-Copy": str(copy_no),
            "X-Payslip-Doc-No": doc_no,
            "X-Payslip-SHA256": digest,
        },
    )


@router.get("/api/payroll/periods/{period_id}/items/{item_id}/payslip80")
def export_item_payslip_80mm(
    period_id: int,
    item_id: int,
    session: Session = Depends(get_session),
    actor: Actor = Depends(RequirePermission("payroll:view")),
):
    period = session.get(PayrollPeriod, period_id)
    if not period:
        raise HTTPException(status_code=404, detail="Período no encontrado")
    item = session.get(PayrollItem, item_id)
    if not item or item.period_id != period_id:
        raise HTTPException(status_code=404, detail="Empleado no encontrado en este período")
    components = session.exec(
        select(PayrollItemComponent)
        .where(PayrollItemComponent.item_id == item_id)
        .order_by(PayrollItemComponent.id)
    ).all()
    pdf_path = os.path.join(UPLOAD_DIR, f"payslip80_{period.id}_{item.id}.pdf")
    build_payroll_slip_80mm_pdf(
        pdf_path=pdf_path,
        period=period,
        item=item,
        components=components,
        settings=read_system_settings(session),
        operator_label=actor.username,
    )
    if not os.path.exists(pdf_path):
        raise HTTPException(status_code=500, detail="PDF generation failed")
    code = (item.employee_code or item.staff_username or item.id)
    doc_no = f"REC-{period.id}-{item.id}"
    copy_no = len(
        session.exec(
            select(PayrollPayslipIssue).where(
                PayrollPayslipIssue.item_id == item.id,
                PayrollPayslipIssue.template_version == PAYSLIP_TEMPLATE_80MM,
            )
        ).all()
    ) + 1
    digest = hashlib.sha256(Path(pdf_path).read_bytes()).hexdigest()
    session.add(
        PayrollPayslipIssue(
            period_id=period.id,
            item_id=item.id,
            employee_id=item.employee_id,
            employee_code=str(code),
            doc_no=doc_no,
            copy_no=copy_no,
            issued_at=ve_now(),
            issued_by=actor.username,
            pdf_sha256=digest,
            template_version=PAYSLIP_TEMPLATE_80MM,
        )
    )
    session.commit()
    return FileResponse(
        pdf_path,
        media_type="application/pdf",
        filename=f"recibo80_{code}_{period.period_start}.pdf",
        headers={
            "X-Payslip-Copy": str(copy_no),
            "X-Payslip-Doc-No": doc_no,
            "X-Payslip-SHA256": digest,
            "X-Payslip-Template": PAYSLIP_TEMPLATE_80MM,
        },
    )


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


@router.get("/api/payroll/periods/{period_id}/items/{item_id}/payslip/issues")
def list_payslip_issues(
    period_id: int,
    item_id: int,
    template: Optional[str] = Query(None),
    session: Session = Depends(get_session),
    actor: Actor = Depends(RequirePermission("payroll:view")),
):
    item = session.get(PayrollItem, item_id)
    if not item or item.period_id != period_id:
        raise HTTPException(status_code=404, detail="Empleado no encontrado en este período")
    stmt = select(PayrollPayslipIssue).where(PayrollPayslipIssue.item_id == item_id)
    if template:
        stmt = stmt.where(PayrollPayslipIssue.template_version == template)
    issues = session.exec(
        stmt.order_by(PayrollPayslipIssue.copy_no.desc())
    ).all()
    return [
        {
            "id": row.id,
            "doc_no": row.doc_no,
            "copy_no": row.copy_no,
            "issued_at": row.issued_at,
            "issued_by": row.issued_by,
            "pdf_sha256": row.pdf_sha256,
            "template_version": row.template_version,
        }
        for row in issues
    ]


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
