"""P2 法定福利与离职结算。

范围：
- 年度 vacaciones / bono vacacional / utilidades 的参考金额；
- prestaciones 季度 15 天台账（只计提，不代表已打款）；
- 离职结算预览与保存：假期、bonus、utilidades、prestaciones 取台账/法定孰高，扣未结预支。
明确不计算：ISLR、LOPCYMAT、不当解雇额外赔偿、利息。
"""
from __future__ import annotations

import json
from datetime import date
from typing import Any, Optional

from sqlmodel import Session, select

from app.models import (
    Employee,
    PayrollAdvance,
    PayrollBenefitLedger,
    PayrollProfile,
    PayrollSettlement,
)
from app.services.payroll_seed import active_parameter_values, build_engine_parameters
from app.services.payroll_ve import (
    dec,
    full_years,
    q2,
    salary_integral,
    utilidades_amount,
    vacation_amounts,
)
from app.utils.timezone import VENEZUELA_TZ
from datetime import datetime

BENEFIT_TYPES = {"PRESTACIONES"}
SETTLEMENT_REASONS = {"RENUNCIA", "DESPIDO", "MUTUO_ACUERDO", "FIN_CONTRATO", "JUBILACION", "OTRO"}
SETTLEMENT_STATUSES = {"DRAFT", "CONFIRMED", "PAID", "VOID"}


def now_str() -> str:
    return datetime.now(VENEZUELA_TZ).strftime("%Y-%m-%d %H:%M")


def parse_date(value: str, field: str) -> date:
    try:
        return date.fromisoformat(str(value))
    except (TypeError, ValueError):
        raise ValueError(f"Fecha inválida: {field}")


def serialize_benefit(row: PayrollBenefitLedger) -> dict:
    return {
        "id": row.id,
        "employee_id": row.employee_id,
        "employee_code": row.employee_code,
        "employee_name": row.employee_name,
        "benefit_type": row.benefit_type,
        "period_start": row.period_start,
        "period_end": row.period_end,
        "deposit_date": row.deposit_date,
        "days": int(row.days or 0),
        "monthly_normal_ves": float(row.monthly_normal_ves or 0),
        "integral_daily_ves": float(row.integral_daily_ves or 0),
        "amount_ves": float(row.amount_ves or 0),
        "status": row.status,
        "reference": row.reference,
        "notes": row.notes,
        "created_by": row.created_by,
        "created_at": row.created_at,
    }


def serialize_settlement(row: PayrollSettlement) -> dict:
    return {
        "id": row.id,
        "employee_id": row.employee_id,
        "employee_code": row.employee_code,
        "employee_name": row.employee_name,
        "termination_date": row.termination_date,
        "reason": row.reason,
        "years_of_service": float(row.years_of_service or 0),
        "monthly_normal_ves": float(row.monthly_normal_ves or 0),
        "bcv_rate": float(row.bcv_rate or 0),
        "vacation_days": float(row.vacation_days or 0),
        "vacation_amount_ves": float(row.vacation_amount_ves or 0),
        "vacation_bonus_days": float(row.vacation_bonus_days or 0),
        "vacation_bonus_amount_ves": float(row.vacation_bonus_amount_ves or 0),
        "utilidades_days": float(row.utilidades_days or 0),
        "utilidades_amount_ves": float(row.utilidades_amount_ves or 0),
        "pending_salary_ves": float(row.pending_salary_ves or 0),
        "other_income_ves": float(row.other_income_ves or 0),
        "prestaciones_ledger_ves": float(row.prestaciones_ledger_ves or 0),
        "prestaciones_statutory_ves": float(row.prestaciones_statutory_ves or 0),
        "prestaciones_payable_ves": float(row.prestaciones_payable_ves or 0),
        "advances_ves": float(row.advances_ves or 0),
        "other_deductions_ves": float(row.other_deductions_ves or 0),
        "total_ves": float(row.total_ves or 0),
        "paid_ves": float(row.paid_ves or 0),
        "paid_usd": float(row.paid_usd or 0),
        "paid_equiv_ves": round(float(row.paid_equiv_ves or 0), 2),
        "remaining_ves": max(round(float(row.total_ves or 0) - float(row.paid_equiv_ves or 0), 2), 0.0),
        "status": row.status,
        "notes": row.notes,
        "paid_at": row.paid_at,
        "paid_by": row.paid_by,
        "void_reason": row.void_reason,
        "voided_by": row.voided_by,
        "voided_at": row.voided_at,
        "created_by": row.created_by,
        "approved_by": row.approved_by,
        "approved_at": row.approved_at,
        "created_at": row.created_at,
        "updated_at": row.updated_at,
    }


def _profile_for(session: Session, employee_id: int) -> Optional[PayrollProfile]:
    return session.exec(select(PayrollProfile).where(PayrollProfile.employee_id == employee_id)).first()


def _monthly_normal(profile: Optional[PayrollProfile]) -> float:
    if not profile:
        return 0.0
    return float(profile.monthly_base_ves or profile.base_salary or 0)


def _params(session: Session, on_date: str):
    values = active_parameter_values(session, on_date)
    return build_engine_parameters(values)


def _advances_outstanding(session: Session, employee_id: int) -> tuple[float, float]:
    """返回未结预支原币金额 (VES, USD)，不用 0 汇率偷偷吞掉 USD。"""
    advances = session.exec(
        select(PayrollAdvance).where(
            PayrollAdvance.employee_id == employee_id,
            PayrollAdvance.status.in_(["OPEN", "PARTIAL"]),
        )
    ).all()
    ves = 0.0
    usd = 0.0
    for advance in advances:
        outstanding = max(float(advance.amount or 0) - float(advance.deducted_amount or 0), 0.0)
        if advance.currency == "USD":
            usd += outstanding
        else:
            ves += outstanding
    return round(ves, 2), round(usd, 2)


def _advances_outstanding_ves(session: Session, employee_id: int, bcv_rate: float) -> float:
    ves, usd = _advances_outstanding(session, employee_id)
    return round(ves + usd * bcv_rate, 2)


def _years_of_service(employee: Employee, termination_date: str) -> float:
    if not employee.hire_date:
        return 0.0
    try:
        start = parse_date(employee.hire_date, "hire_date")
        end = parse_date(termination_date, "termination_date")
    except ValueError:
        return 0.0
    if end < start:
        return 0.0
    return round((end - start).days / 365.25, 4)


def benefit_summary(session: Session, *, as_of: str) -> list[dict]:
    """按当前档案给出年度福利参考额与 prestaciones 台账余额。"""
    params = _params(session, as_of)
    employees = session.exec(select(Employee).where(Employee.status == "ACTIVE").order_by(Employee.employee_code)).all()
    result = []
    for employee in employees:
        profile = _profile_for(session, employee.id)
        normal = _monthly_normal(profile)
        if normal <= 0:
            continue
        vacation_days = int(profile.vacation_days or params.vacation_days) if profile else params.vacation_days
        bonus_days = int(profile.vacation_bonus_days or params.vacation_bonus_days) if profile else params.vacation_bonus_days
        util_days = int(profile.utilidades_days or params.utilidades_days) if profile else params.utilidades_days
        normal_daily = salary_integral(normal, params)[0]
        vacation = vacation_amounts(normal, params)[0] if vacation_days == params.vacation_days else q2(normal_daily * dec(vacation_days))
        bonus = vacation_amounts(normal, params)[1] if bonus_days == params.vacation_bonus_days else q2(normal_daily * dec(bonus_days))
        utilidades = utilidades_amount(normal, params) if util_days == params.utilidades_days else q2(normal_daily * dec(util_days))
        ledger = session.exec(
            select(PayrollBenefitLedger).where(
                PayrollBenefitLedger.employee_id == employee.id,
                PayrollBenefitLedger.benefit_type == "PRESTACIONES",
                PayrollBenefitLedger.status != "CANCELLED",
            )
        ).all()
        ledger_balance = round(sum(float(row.amount_ves or 0) for row in ledger), 2)
        advances_ves, advances_usd = _advances_outstanding(session, employee.id)
        _, _, _, _, integral_daily = salary_integral(normal, params)
        statutory = q2(integral_daily * dec(30) * dec(full_years(_years_of_service(employee, as_of))))
        result.append(
            {
                "employee_id": employee.id,
                "employee_code": employee.employee_code,
                "employee_name": employee.full_name,
                "hire_date": employee.hire_date,
                "monthly_normal_ves": round(normal, 2),
                "vacation_days": vacation_days,
                "vacation_amount_ves": float(vacation),
                "vacation_bonus_days": bonus_days,
                "vacation_bonus_amount_ves": float(bonus),
                "utilidades_days": util_days,
                "utilidades_amount_ves": float(utilidades),
                "prestaciones_ledger_ves": ledger_balance,
                "prestaciones_entries": len(ledger),
                "prestaciones_statutory_ves": float(statutory),
                "advances_open_ves": advances_ves,
                "advances_open_usd": advances_usd,
                "as_of": as_of,
            }
        )
    return result


def create_prestaciones_quarter(
    session: Session,
    *,
    period_start: str,
    period_end: str,
    deposit_date: Optional[str],
    actor: str,
    notes: Optional[str] = None,
) -> list[PayrollBenefitLedger]:
    start = parse_date(period_start, "period_start")
    end = parse_date(period_end, "period_end")
    if end < start:
        raise ValueError("period_end 不能早于 period_start")
    params = _params(session, end.isoformat())
    employees = session.exec(select(Employee).where(Employee.status == "ACTIVE").order_by(Employee.employee_code)).all()
    created: list[PayrollBenefitLedger] = []
    for employee in employees:
        profile = _profile_for(session, employee.id)
        normal = _monthly_normal(profile)
        if normal <= 0:
            continue
        existing = session.exec(
            select(PayrollBenefitLedger).where(
                PayrollBenefitLedger.employee_id == employee.id,
                PayrollBenefitLedger.benefit_type == "PRESTACIONES",
                PayrollBenefitLedger.period_start == period_start,
                PayrollBenefitLedger.period_end == period_end,
            )
        ).first()
        if existing:
            continue
        _, _, _, _, integral_daily = salary_integral(normal, params)
        amount = q2(integral_daily * dec(15))
        row = PayrollBenefitLedger(
            employee_id=employee.id,
            employee_code=employee.employee_code,
            employee_name=employee.full_name,
            benefit_type="PRESTACIONES",
            period_start=period_start,
            period_end=period_end,
            deposit_date=deposit_date or period_end,
            days=15,
            monthly_normal_ves=normal,
            integral_daily_ves=float(integral_daily),
            amount_ves=float(amount),
            status="ACCRUED",
            notes=notes,
            created_by=actor,
            created_at=now_str(),
        )
        session.add(row)
        created.append(row)
    return created


def calculate_settlement(
    session: Session,
    *,
    employee: Employee,
    termination_date: str,
    reason: str,
    monthly_normal_ves: Optional[float],
    bcv_rate: float,
    vacation_days: float,
    vacation_bonus_days: float,
    utilidades_days: float,
    pending_salary_ves: float,
    other_income_ves: float,
    other_deductions_ves: float,
    years_of_service: Optional[float] = None,
) -> dict:
    term = parse_date(termination_date, "termination_date")
    profile = _profile_for(session, employee.id)
    normal = float(monthly_normal_ves if monthly_normal_ves and monthly_normal_ves > 0 else _monthly_normal(profile))
    if normal <= 0:
        raise ValueError("El empleado no tiene salario mensual VES configurado")
    params = _params(session, term.isoformat())
    years = float(years_of_service) if years_of_service is not None and years_of_service > 0 else _years_of_service(employee, termination_date)
    rate = float(bcv_rate or 0)
    if rate <= 0:
        rate = 0.0

    normal_daily, _, _, _, integral_daily = salary_integral(normal, params)
    vacation = q2(normal_daily * dec(vacation_days))
    vacation_bonus = q2(normal_daily * dec(vacation_bonus_days))
    utilidades = q2(normal_daily * dec(utilidades_days))
    statutory = q2(integral_daily * dec(30) * dec(full_years(years)))

    ledger_rows = session.exec(
        select(PayrollBenefitLedger).where(
            PayrollBenefitLedger.employee_id == employee.id,
            PayrollBenefitLedger.benefit_type == "PRESTACIONES",
            PayrollBenefitLedger.status != "CANCELLED",
        )
    ).all()
    ledger = q2(sum(float(row.amount_ves or 0) for row in ledger_rows))
    payable = max(ledger, statutory)
    advances = q2(_advances_outstanding_ves(session, employee.id, rate))

    gross = q2(
        vacation
        + vacation_bonus
        + utilidades
        + dec(pending_salary_ves)
        + dec(other_income_ves)
        + payable
    )
    total = max(gross - advances - q2(other_deductions_ves), q2(0))

    snapshot = {
        "parameters": {
            "version": params.version,
            "effective_from": params.effective_from,
            "legal_ref": params.legal_ref,
            "vacation_days_default": params.vacation_days,
            "vacation_bonus_days_default": params.vacation_bonus_days,
            "utilidades_days_default": params.utilidades_days,
        },
        "inputs": {
            "employee_id": employee.id,
            "termination_date": termination_date,
            "reason": reason,
            "years_of_service": years,
            "monthly_normal_ves": normal,
            "bcv_rate": rate,
            "vacation_days": vacation_days,
            "vacation_bonus_days": vacation_bonus_days,
            "utilidades_days": utilidades_days,
            "pending_salary_ves": pending_salary_ves,
            "other_income_ves": other_income_ves,
            "other_deductions_ves": other_deductions_ves,
        },
        "computed": {
            "normal_daily_ves": str(normal_daily),
            "integral_daily_ves": str(integral_daily),
            "vacation_ves": str(vacation),
            "vacation_bonus_ves": str(vacation_bonus),
            "utilidades_ves": str(utilidades),
            "prestaciones_ledger_ves": str(ledger),
            "prestaciones_statutory_ves": str(statutory),
            "prestaciones_payable_ves": str(payable),
            "advances_ves": str(advances),
            "total_ves": str(total),
        },
        "not_calculated": ["ISLR", "LOPCYMAT", "indemnización por despido injustificado", "intereses"],
    }
    return {
        "employee_id": employee.id,
        "employee_code": employee.employee_code,
        "employee_name": employee.full_name,
        "termination_date": termination_date,
        "reason": reason,
        "years_of_service": years,
        "monthly_normal_ves": normal,
        "bcv_rate": rate,
        "vacation_days": vacation_days,
        "vacation_amount_ves": float(vacation),
        "vacation_bonus_days": vacation_bonus_days,
        "vacation_bonus_amount_ves": float(vacation_bonus),
        "utilidades_days": utilidades_days,
        "utilidades_amount_ves": float(utilidades),
        "pending_salary_ves": float(pending_salary_ves),
        "other_income_ves": float(other_income_ves),
        "prestaciones_ledger_ves": float(ledger),
        "prestaciones_statutory_ves": float(statutory),
        "prestaciones_payable_ves": float(payable),
        "advances_ves": float(advances),
        "other_deductions_ves": float(other_deductions_ves),
        "total_ves": float(total),
        "calculation_snapshot_json": json.dumps(snapshot, ensure_ascii=False, default=str),
    }


def save_settlement(session: Session, *, employee: Employee, data: dict, actor: str, notes: Optional[str]) -> PayrollSettlement:
    row = PayrollSettlement(
        employee_id=employee.id,
        employee_code=employee.employee_code,
        employee_name=employee.full_name,
        termination_date=data["termination_date"],
        reason=data["reason"],
        years_of_service=data["years_of_service"],
        monthly_normal_ves=data["monthly_normal_ves"],
        bcv_rate=data["bcv_rate"],
        vacation_days=data["vacation_days"],
        vacation_amount_ves=data["vacation_amount_ves"],
        vacation_bonus_days=data["vacation_bonus_days"],
        vacation_bonus_amount_ves=data["vacation_bonus_amount_ves"],
        utilidades_days=data["utilidades_days"],
        utilidades_amount_ves=data["utilidades_amount_ves"],
        pending_salary_ves=data["pending_salary_ves"],
        other_income_ves=data["other_income_ves"],
        prestaciones_ledger_ves=data["prestaciones_ledger_ves"],
        prestaciones_statutory_ves=data["prestaciones_statutory_ves"],
        prestaciones_payable_ves=data["prestaciones_payable_ves"],
        advances_ves=data["advances_ves"],
        other_deductions_ves=data["other_deductions_ves"],
        total_ves=data["total_ves"],
        status="DRAFT",
        calculation_snapshot_json=data["calculation_snapshot_json"],
        notes=notes,
        created_by=actor,
        created_at=now_str(),
        updated_at=now_str(),
    )
    session.add(row)
    return row
