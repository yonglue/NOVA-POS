"""工资期间路由：期间列表、创建、明细、审批与重开。"""

from __future__ import annotations

import json
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel
from sqlmodel import Session, select

from app.database import get_session
from app.deps import Actor, RequirePermission
from app.models import (
    PayrollConcept,
    PayrollCost,
    PayrollItem,
    PayrollItemDetail,
    PayrollPayment,
    PayrollPeriod,
    PayrollProfile,
    StaffUser,
)
from app.routers.payroll_master_data import (
    _concept_applies,
    _profile_applies,
    _profile_employee,
    _resolve_employee,
    _serialize_concept,
)
from app.services.audit import audit_detail, log_action
from app.services.payroll_advances import apply_advances_to_item
from app.services.payroll_bridge import apply_ve_calculation
from app.services.payroll_format import (
    money as _money,
    now_label as _now,
    text as _text,
    validate_currency as _validate_currency,
    validate_dates as _validate_dates,
)
from app.services.payroll_periods import (
    _period_summary,
    _post_period_cost,
    _resolve_bcv_rate,
    _serialize_cost,
    _serialize_item_full,
)
from app.services.payroll_seed import (
    active_parameter_values,
    build_engine_parameters,
    parameter_snapshot_json,
)


router = APIRouter(tags=["工资 Nómina"])


PERIOD_STATUSES = {"DRAFT", "APPROVED", "PAID"}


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
            PayrollPeriod.period_type == "REGULAR",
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
            audit_detail(
                'Nómina #{id}: {period_start} → {period_end} · {applicable_len} perfil(es)',
                id=period.id,
                period_start=period.period_start,
                period_end=period.period_end,
                applicable_len=len(applicable),
            )
        ),
    )
    session.commit()

    return _period_summary(session, period)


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
    period_ids = list({cost.period_id for cost in costs if cost.period_id is not None})
    periods_by_id = (
        {
            p.id: p
            for p in session.exec(
                select(PayrollPeriod).where(PayrollPeriod.id.in_(period_ids))
            ).all()
        }
        if period_ids
        else {}
    )
    result = []
    for cost in costs:
        period = periods_by_id.get(cost.period_id)
        if not period:
            continue
        if start_date and not (period.period_start <= end_date and period.period_end >= start_date):
            continue
        result.append(_serialize_cost(cost, period))
    return result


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
        detail = audit_detail(
            "Nómina #{period_id}: aprobada por {username}",
            period_id=period.id,
            username=actor.username,
        )
    elif period.status == "APPROVED" and target == "DRAFT":
        has_active_payment = (
            session.exec(
                select(PayrollPayment.id).where(
                    PayrollPayment.period_id == period.id,
                    PayrollPayment.status == "ACTIVE",
                )
            ).first()
            is not None
        )
        if has_active_payment or any(
            item.payment_status != "UNPAID"
            or float(item.paid_amount or 0) > 0
            or float(item.paid_ves or 0) > 0
            or float(item.paid_usd or 0) > 0
            for item in items
        ):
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
        detail = audit_detail(
            "Nómina #{period_id}: reabierta por {username}. Motivo: {reason}",
            period_id=period.id,
            username=actor.username,
            reason=reason,
        )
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
        details=audit_detail(
            'Nómina #{id}: {items_len} empleado(s) actualizados',
            id=period.id,
            items_len=len(payload.items),
        ),
    )
    session.commit()

    return _period_summary(session, period)
