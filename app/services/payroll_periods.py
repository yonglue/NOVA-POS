"""工资期间/明细的共享领域逻辑。

被期间路由和付款/结算路由同时使用：期间汇总、成本过账、明细序列化与汇率解析。
纯函数为主，唯一写操作是成本过账（由调用方提交事务）。
"""

from __future__ import annotations

from typing import Optional

from fastapi import HTTPException
from sqlmodel import Session, select

from app.deps import Actor
from app.models import (
    PayrollCost,
    PayrollItem,
    PayrollItemComponent,
    PayrollItemDetail,
    PayrollPayment,
    PayrollPeriod,
)
from app.services.config_service import read_system_settings
from app.services.fx import get_effective_rate
from app.services.payroll_format import money_in_usd as _money_in_usd, now_label as _now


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
