"""工资 P0 种子与参数装配。

这里只提供“可审计的参考值”，不是法律意见：
- 参数默认 DRAFT；只有显式 --activate 才变 ACTIVE。
- 员工是 DEMO-* 合成数据，不触碰真实员工。
- 概念只补缺失项，不覆盖用户已改过的费率。
"""
from __future__ import annotations

import json
from datetime import datetime
from decimal import Decimal
from typing import Any

from sqlmodel import Session, select

from app.models import (
    Employee,
    PayrollConcept,
    PayrollParameter,
    PayrollProfile,
    PayrollProfileVersion,
)
from app.services.payroll_ve import PayrollParameters, dec
from app.utils.timezone import VENEZUELA_TZ

LEGAL_NOTE = "LOTTT 2012; LSS; RPE; FAOV; INCES; Pension contribution. Referencia sujeta a confirmación del contador local."
PARAM_VERSION = "ve-2026-reference"
PARAM_EFFECTIVE_FROM = "2026-01-01"


def _now() -> str:
    return datetime.now(VENEZUELA_TZ).strftime("%Y-%m-%d %H:%M")


# code, name, category, value, unit, currency, cap/notes
REFERENCE_PARAMETERS: list[dict[str, Any]] = [
    {"code": "MIN_WAGE_VES", "name": "Salario mínimo mensual", "category": "MIN_WAGE", "value": 130, "unit": "VES", "currency": "VES"},
    {"code": "IVSS_EMPLOYEE_RATE", "name": "IVSS 员工费率", "category": "IVSS", "value": 0.04, "unit": "PERCENT", "currency": "VES"},
    {"code": "IVSS_EMPLOYER_RATE", "name": "IVSS 雇主人费率（风险等级 II 参考值）", "category": "IVSS", "value": 0.09, "unit": "PERCENT", "currency": "VES"},
    {"code": "IVSS_CAP_MIN_WAGES", "name": "IVSS 封顶（最低工资倍数）", "category": "IVSS", "value": 5, "unit": "MULTIPLIER", "currency": "VES"},
    {"code": "RPE_EMPLOYEE_RATE", "name": "RPE 员工费率", "category": "RPE", "value": 0.005, "unit": "PERCENT", "currency": "VES"},
    {"code": "RPE_EMPLOYER_RATE", "name": "RPE 雇主人费率", "category": "RPE", "value": 0.02, "unit": "PERCENT", "currency": "VES"},
    {"code": "RPE_CAP_MIN_WAGES", "name": "RPE 封顶（最低工资倍数）", "category": "RPE", "value": 10, "unit": "MULTIPLIER", "currency": "VES"},
    {"code": "FAOV_EMPLOYEE_RATE", "name": "FAOV 员工费率", "category": "FAOV", "value": 0.01, "unit": "PERCENT", "currency": "VES"},
    {"code": "FAOV_EMPLOYER_RATE", "name": "FAOV 雇主人费率", "category": "FAOV", "value": 0.02, "unit": "PERCENT", "currency": "VES"},
    {"code": "INCES_EMPLOYER_RATE", "name": "INCES 雇主人费率", "category": "INCES", "value": 0.02, "unit": "PERCENT", "currency": "VES"},
    {"code": "INCES_EMPLOYEE_RATE", "name": "INCES 员工费率（utilidades/aguinaldo）", "category": "INCES", "value": 0.005, "unit": "PERCENT", "currency": "VES"},
    {"code": "PENSION_EMPLOYER_RATE", "name": "养老金特别贡献（雇主）", "category": "PENSION", "value": 0.09, "unit": "PERCENT", "currency": "VES"},
    {"code": "CESTATICKET_REFERENCE_USD", "name": "Cestaticket 参考月额", "category": "CESTATICKET", "value": 40, "unit": "USD", "currency": "USD"},
    {"code": "BONUS_WAR_REFERENCE_USD", "name": "战争奖金参考月额（非工资）", "category": "BONUS", "value": 200, "unit": "USD", "currency": "USD"},
    {"code": "VACATION_DAYS", "name": "年假法定天数", "category": "LOTTT", "value": 15, "unit": "DAYS", "currency": "VES"},
    {"code": "VACATION_BONUS_DAYS", "name": "年假奖金法定天数", "category": "LOTTT", "value": 15, "unit": "DAYS", "currency": "VES"},
    {"code": "UTILIDADES_DAYS", "name": "Utilidades 法定最低天数", "category": "LOTTT", "value": 30, "unit": "DAYS", "currency": "VES"},
    {"code": "LOPCYMAT_REFERENCE_RATE", "name": "LOPCYMAT 参考费率（未启用计算）", "category": "LOPCYMAT", "value": 0.0075, "unit": "PERCENT", "currency": "VES"},
]

# 只补缺失概念；不覆盖用户已改过的值。
REFERENCE_CONCEPTS: list[dict[str, Any]] = [
    {"code": "IVSS_EMP", "name": "IVSS 员工 4%", "kind": "EMPLOYEE_DEDUCTION", "calc_base": "NORMAL", "periodicity": "WEEKLY", "value": 0.04, "cap_min_wages": 5, "legal_ref": "LSS Art. 19"},
    {"code": "IVSS_PAT", "name": "IVSS 雇主（风险等级参考）", "kind": "EMPLOYER_CONTRIBUTION", "calc_base": "NORMAL", "periodicity": "WEEKLY", "value": 0.09, "cap_min_wages": 5, "legal_ref": "LSS Art. 19"},
    {"code": "RPE_EMP", "name": "RPE 员工 0.5%", "kind": "EMPLOYEE_DEDUCTION", "calc_base": "NORMAL", "periodicity": "WEEKLY", "value": 0.005, "cap_min_wages": 10, "legal_ref": "Decreto RPE"},
    {"code": "RPE_PAT", "name": "RPE 雇主 2%", "kind": "EMPLOYER_CONTRIBUTION", "calc_base": "NORMAL", "periodicity": "WEEKLY", "value": 0.02, "cap_min_wages": 10, "legal_ref": "Decreto RPE"},
    {"code": "FAOV_EMP", "name": "FAOV 员工 1%", "kind": "EMPLOYEE_DEDUCTION", "calc_base": "INTEGRAL", "periodicity": "MONTHLY", "value": 0.01, "legal_ref": "Ley FAOV"},
    {"code": "FAOV_PAT", "name": "FAOV 雇主 2%", "kind": "EMPLOYER_CONTRIBUTION", "calc_base": "INTEGRAL", "periodicity": "MONTHLY", "value": 0.02, "legal_ref": "Ley FAOV"},
    {"code": "INCES_PAT", "name": "INCES 雇主 2%", "kind": "EMPLOYER_CONTRIBUTION", "calc_base": "NORMAL", "periodicity": "QUARTERLY", "value": 0.02, "legal_ref": "Ley INCES"},
    {"code": "PENSION_PAT", "name": "养老金特别贡献 9%", "kind": "EMPLOYER_CONTRIBUTION", "calc_base": "TOTAL_REMUNERATION", "periodicity": "MONTHLY", "value": 0.09, "legal_ref": "Contribución especial"},
]

# 合成员工：只用于 demo，真实数据由用户后续录入。
DEMO_EMPLOYEES: list[dict[str, Any]] = [
    {"code": "DEMO-001", "name": "Ana Rodríguez", "position": "Cajera", "ves": 130, "usd": 0, "cestaticket": 0, "foreign_bonus": 0},
    {"code": "DEMO-002", "name": "Luis Pérez", "position": "Vendedor", "ves": 260, "usd": 0, "cestaticket": 0, "foreign_bonus": 0},
    {"code": "DEMO-003", "name": "María González", "position": "Administradora", "ves": 6000, "usd": 0, "cestaticket": 40, "foreign_bonus": 0},
    {"code": "DEMO-004", "name": "José Martínez", "position": "Almacenista", "ves": 3000, "usd": 100, "cestaticket": 0, "foreign_bonus": 0},
    {"code": "DEMO-005", "name": "Carmen Díaz", "position": "Contadora", "ves": 4500, "usd": 0, "cestaticket": 40, "foreign_bonus": 0},
    {"code": "DEMO-006", "name": "Pedro Sánchez", "position": "Chofer", "ves": 1200, "usd": 50, "cestaticket": 0, "foreign_bonus": 0},
    {"code": "DEMO-007", "name": "Rosa Herrera", "position": "Limpieza", "ves": 800, "usd": 0, "cestaticket": 0, "foreign_bonus": 0},
    {"code": "DEMO-008", "name": "Miguel Torres", "position": "Jefe de operaciones", "ves": 5000, "usd": 0, "cestaticket": 40, "foreign_bonus": 0},
    {"code": "DEMO-009", "name": "Daniela Rojas", "position": "Marketing", "ves": 2500, "usd": 200, "cestaticket": 0, "foreign_bonus": 200},
    {"code": "DEMO-010", "name": "Andrés Blanco", "position": "Supervisor", "ves": 1800, "usd": 0, "cestaticket": 40, "foreign_bonus": 0},
]


def _param_status(activate: bool) -> str:
    return "ACTIVE" if activate else "DRAFT"


def seed_reference_parameters(session: Session, *, activate: bool = False, actor: str = "system") -> int:
    """插入缺失的参数；已存在同 code/effective/version 的不覆盖。"""
    status = _param_status(activate)
    created = 0
    for item in REFERENCE_PARAMETERS:
        existing = session.exec(
            select(PayrollParameter).where(
                PayrollParameter.code == item["code"],
                PayrollParameter.effective_from == PARAM_EFFECTIVE_FROM,
                PayrollParameter.version == PARAM_VERSION,
            )
        ).first()
        if existing:
            if activate and existing.status == "DRAFT":
                existing.status = "ACTIVE"
                existing.approved_by = actor
                existing.updated_at = _now()
                session.add(existing)
            continue
        session.add(
            PayrollParameter(
                **item,
                effective_from=PARAM_EFFECTIVE_FROM,
                version=PARAM_VERSION,
                status=status,
                legal_ref=LEGAL_NOTE,
                source_url="https://www.sistematemis.com/",
                created_by=actor,
                approved_by=actor if activate else None,
                created_at=_now(),
                updated_at=_now(),
            )
        )
        created += 1
    session.commit()
    return created


def seed_reference_concepts(session: Session, *, actor: str = "system") -> int:
    created = 0
    for item in REFERENCE_CONCEPTS:
        existing = session.exec(select(PayrollConcept).where(PayrollConcept.code == item["code"])).first()
        if existing:
            continue
        session.add(
            PayrollConcept(
                **item,
                base_type="GROSS",
                is_active=True,
                effective_from=PARAM_EFFECTIVE_FROM,
                notes=LEGAL_NOTE,
                updated_by=actor,
                created_at=_now(),
                updated_at=_now(),
            )
        )
        created += 1
    session.commit()
    return created


def _demo_profile(seed: dict[str, Any]) -> PayrollProfile:
    return PayrollProfile(
        employee_id=None,  # 由调用方在 flush 后赋值
        salary_type="MONTHLY",
        base_salary=float(seed["ves"]),
        salary_mode="MONTHLY",
        monthly_base_ves=float(seed["ves"]),
        monthly_base_usd=float(seed["usd"]),
        cestaticket_usd=float(seed["cestaticket"]),
        foreign_bonus_usd=float(seed["foreign_bonus"]),
        bonus_is_salarial=False,
        utilidades_days=30,
        vacation_days=15,
        vacation_bonus_days=15,
        currency="VES",
        pay_frequency="MONTHLY",
        is_active=True,
        effective_from=PARAM_EFFECTIVE_FROM,
        notes="DEMO 合成档案；非真实员工",
    )


def seed_demo_employees(session: Session, *, count: int = 10, actor: str = "system") -> int:
    """只创建 DEMO-*；已存在的跳过，绝不改真实员工。"""
    created = 0
    for index, seed in enumerate(DEMO_EMPLOYEES[:count], start=1):
        employee = session.exec(select(Employee).where(Employee.employee_code == seed["code"])).first()
        if employee:
            continue
        employee = Employee(
            employee_code=seed["code"],
            full_name=seed["name"],
            position=seed["position"],
            department="DEMO",
            hire_date="2023-01-15",
            contract_type="INDEFINITE",
            ivss_registered=True,
            status="ACTIVE",
            notes="DEMO 合成员工；用于工资模块验收，非真实数据",
            created_by=actor,
            updated_by=actor,
        )
        session.add(employee)
        session.flush()
        profile = _demo_profile(seed)
        profile.employee_id = employee.id
        session.add(profile)
        session.flush()
        session.add(
            PayrollProfileVersion(
                profile_id=profile.id,
                employee_id=employee.id,
                effective_from=PARAM_EFFECTIVE_FROM,
                salary_mode="MONTHLY",
                monthly_base_ves=profile.monthly_base_ves,
                monthly_base_usd=profile.monthly_base_usd,
                cestaticket_usd=profile.cestaticket_usd,
                foreign_bonus_usd=profile.foreign_bonus_usd,
                bonus_is_salarial=False,
                utilidades_days=30,
                vacation_days=15,
                vacation_bonus_days=15,
                notes="DEMO 合成档案版本",
                created_by=actor,
                created_at=_now(),
            )
        )
        created += 1
    session.commit()
    return created


def active_parameter_values(session: Session, on_date: str) -> dict[str, Any]:
    """取每个 code 在指定日期生效的最新 ACTIVE 参数值。

    没有 ACTIVE 参数时返回空字典，由调用方决定是否回退参考默认值；
    不在查询里偷偷编法律数字。
    """
    rows = session.exec(
        select(PayrollParameter)
        .where(PayrollParameter.status == "ACTIVE")
        .where(PayrollParameter.effective_from <= on_date)
        .order_by(PayrollParameter.code, PayrollParameter.effective_from.desc())
    ).all()
    values: dict[str, Any] = {}
    for row in rows:
        if row.effective_to and row.effective_to < on_date:
            continue
        values.setdefault(row.code, row.value)
    return values


def build_engine_parameters(values: dict[str, Any], *, version: str = PARAM_VERSION, effective_from: str = PARAM_EFFECTIVE_FROM) -> PayrollParameters:
    """把数据库参数装配为纯函数引擎参数；缺项时明确回退参考默认值。"""
    def value(code: str, fallback: Any) -> Any:
        raw = values.get(code)
        return dec(raw) if raw is not None else dec(fallback)

    params = PayrollParameters(
        minimum_wage_ves=value("MIN_WAGE_VES", 130),
        ivss_employee_rate=value("IVSS_EMPLOYEE_RATE", "0.04"),
        ivss_employer_rate=value("IVSS_EMPLOYER_RATE", "0.09"),
        ivss_cap_min_wages=value("IVSS_CAP_MIN_WAGES", 5),
        rpe_employee_rate=value("RPE_EMPLOYEE_RATE", "0.005"),
        rpe_employer_rate=value("RPE_EMPLOYER_RATE", "0.02"),
        rpe_cap_min_wages=value("RPE_CAP_MIN_WAGES", 10),
        faov_employee_rate=value("FAOV_EMPLOYEE_RATE", "0.01"),
        faov_employer_rate=value("FAOV_EMPLOYER_RATE", "0.02"),
        inces_employer_rate=value("INCES_EMPLOYER_RATE", "0.02"),
        pension_employer_rate=value("PENSION_EMPLOYER_RATE", "0.09"),
        pension_min_base_ves=value("PENSION_MIN_BASE_VES", 0),
        lopcymat_employer_rate=(
            value("LOPCYMAT_REFERENCE_RATE", "0.0075")
            if dec(values.get("LOPCYMAT_ENABLED") or 0) > 0
            else dec(0)
        ),
        vacation_days=int(value("VACATION_DAYS", 15)),
        vacation_bonus_days=int(value("VACATION_BONUS_DAYS", 15)),
        utilidades_days=int(value("UTILIDADES_DAYS", 30)),
        version=version,
        effective_from=effective_from,
        legal_ref=LEGAL_NOTE,
    )
    params.validate()
    return params


def _snapshot_number(value: Any) -> Any:
    if isinstance(value, bool):
        return value
    if isinstance(value, int):
        return value
    try:
        return str(dec(value))
    except Exception:
        return value


def parameter_snapshot_json(params: PayrollParameters, values: dict[str, Any]) -> str:
    """工资期快照：同时保留装配后的参数和原始 ACTIVE 值。"""
    numeric_fields = (
        "minimum_wage_ves",
        "ivss_employee_rate",
        "ivss_employer_rate",
        "ivss_cap_min_wages",
        "rpe_employee_rate",
        "rpe_employer_rate",
        "rpe_cap_min_wages",
        "faov_employee_rate",
        "faov_employer_rate",
        "inces_employer_rate",
        "pension_employer_rate",
        "pension_min_base_ves",
        "lopcymat_employer_rate",
    )
    return json.dumps(
        {
            "version": params.version,
            "effective_from": params.effective_from,
            "effective_to": params.effective_to,
            "legal_ref": params.legal_ref,
            "parameters": {
                **{key: str(dec(getattr(params, key))) for key in numeric_fields},
                "vacation_days": params.vacation_days,
                "vacation_bonus_days": params.vacation_bonus_days,
                "utilidades_days": params.utilidades_days,
            },
            "source_values": {key: _snapshot_number(val) for key, val in values.items()},
        },
        ensure_ascii=False,
        sort_keys=True,
    )
