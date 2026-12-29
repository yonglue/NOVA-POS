"""工资主数据路由：薪资档案、法定参数与工资概念。

档案、参数、概念都属于“配置期主数据”：改动频率低、不参与期间结算事务，
从 payroll.py 拆出后，期间/付款域的回归范围不再覆盖这里的校验规则。
"""

from __future__ import annotations

from datetime import date, timedelta
import re
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel
from sqlmodel import Session, select

from app.utils.formatting import format_money_ve
from app.database import get_session
from app.deps import Actor, RequirePermission
from app.models import (
    Employee,
    PayrollConcept,
    PayrollItemDetail,
    PayrollParameter,
    PayrollProfile,
    PayrollProfileVersion,
    StaffUser,
)
from app.services.audit import audit_detail, log_action
from app.services.employees import ensure_employee_for_user
from app.services.payroll_format import (
    money as _money,
    now_label as _now,
    optional_date as _optional_date,
    text as _text,
    validate_currency as _validate_currency,
    validate_dates as _validate_dates,
    validate_profile_enum as _validate_profile_enum,
)


router = APIRouter(tags=["工资 Nómina"])

SALARY_TYPES = {"MONTHLY", "BIWEEKLY", "WEEKLY", "DAILY", "HOURLY"}
PAY_FREQUENCIES = {"MONTHLY", "BIWEEKLY", "WEEKLY"}
SALARY_MODES = {"PERIOD", "MONTHLY", "LEGACY_PERIOD"}
CONCEPT_KINDS = {"EMPLOYEE_DEDUCTION", "EMPLOYER_CONTRIBUTION"}
CONCEPT_CALCULATIONS = {"PERCENT", "FIXED"}
CONCEPT_BASE_TYPES = {"GROSS", "BASE_SALARY"}
CONCEPT_CALC_BASES = {"NORMAL", "INTEGRAL", "UTILIDADES", "TOTAL_REMUNERATION", "NON_SALARY", "GROSS"}
CONCEPT_PERIODICITIES = {"WEEKLY", "MONTHLY", "QUARTERLY", "ANNUAL", "PER_PAYROLL"}
CODE_RE = re.compile(r"^[A-Z0-9_]{2,40}$")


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
            audit_detail(
                'Perfil salarial {employee_code} ({full_name}): {salary_type} {currency} {base_salary} · {pay_frequency} · activo={is_active}',
                employee_code=employee.employee_code,
                full_name=employee.full_name,
                salary_type=salary_type,
                currency=currency,
                base_salary=format_money_ve(base_salary),
                pay_frequency=pay_frequency,
                is_active=profile.is_active,
            )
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
        details=audit_detail(
            '{code} {effective_from} v{version} = {value}',
            code=parameter.code,
            effective_from=parameter.effective_from,
            version=parameter.version,
            value=parameter.value,
        ),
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
        details=audit_detail(
            '{code} {effective_from} v{version}',
            code=parameter.code,
            effective_from=parameter.effective_from,
            version=parameter.version,
        ),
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
        details=audit_detail(
            '{code} · {kind} · {calculation} {value}',
            code=concept.code,
            kind=concept.kind,
            calculation=concept.calculation,
            value=concept.value,
        ),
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
        details=audit_detail('{code} · activo={is_active}', code=concept.code, is_active=concept.is_active),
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
        details=audit_detail("{code}", code=concept_code),
    )
    session.commit()
    return {"status": "success"}
