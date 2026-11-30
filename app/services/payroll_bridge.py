"""把 LOTTT 纯计算引擎接到现有 payroll_* 表。

边界：
- 只有 calculation_mode=VE_LEGAL 的期间走这里；LEGACY 继续旧 gross 逻辑。
- 这里不审批、不付款，只把“算对的钱”写入 item/component/detail。
- 所有金额仍由 Decimal 引擎计算，落库时才转 float（现有列类型）。
"""
from __future__ import annotations

import json
from datetime import date
from typing import Any

from sqlmodel import Session, select

from app.models import (
    PayrollConcept,
    PayrollItem,
    PayrollItemComponent,
    PayrollItemDetail,
    PayrollPeriod,
    PayrollProfile,
)
from app.services.payroll_seed import build_engine_parameters
from app.services.payroll_ve import (
    PayrollParameters,
    calculate_payroll,
    dec,
    q2,
)


def parameters_from_period(period: PayrollPeriod) -> PayrollParameters:
    """从期间快照恢复参数；快照损坏时明确回退参考默认值。"""
    try:
        raw = json.loads(period.rule_snapshot_json or "{}")
        values = raw.get("parameters") or {}
        if values:
            return PayrollParameters(
                minimum_wage_ves=dec(values["minimum_wage_ves"]),
                ivss_employee_rate=dec(values["ivss_employee_rate"]),
                ivss_employer_rate=dec(values["ivss_employer_rate"]),
                ivss_cap_min_wages=dec(values["ivss_cap_min_wages"]),
                rpe_employee_rate=dec(values["rpe_employee_rate"]),
                rpe_employer_rate=dec(values["rpe_employer_rate"]),
                rpe_cap_min_wages=dec(values["rpe_cap_min_wages"]),
                faov_employee_rate=dec(values["faov_employee_rate"]),
                faov_employer_rate=dec(values["faov_employer_rate"]),
                inces_employer_rate=dec(values["inces_employer_rate"]),
                pension_employer_rate=dec(values["pension_employer_rate"]),
                pension_min_base_ves=dec(values.get("pension_min_base_ves", 0)),
                lopcymat_employer_rate=dec(values.get("lopcymat_employer_rate", 0)),
                vacation_days=int(values.get("vacation_days", 15)),
                vacation_bonus_days=int(values.get("vacation_bonus_days", 15)),
                utilidades_days=int(values.get("utilidades_days", 30)),
                version=str(raw.get("version") or "ve-2026-reference"),
                effective_from=str(raw.get("effective_from") or "2026-01-01"),
                effective_to=raw.get("effective_to"),
                legal_ref=str(raw.get("legal_ref") or ""),
            )
    except Exception:
        return build_engine_parameters({})


def profile_monthly_inputs(profile: PayrollProfile, rate: float) -> dict[str, Any]:
    """把档案/Bs/USD 拆成引擎需要的月度工资与非工资输入。"""
    if (profile.salary_mode or "PERIOD").upper() != "MONTHLY":
        raise ValueError("El perfil debe estar en modo MONTHLY para calcular con LOTTT")

    base_normal = dec(profile.monthly_base_ves or 0)
    if base_normal <= 0 and dec(profile.monthly_base_usd or 0) > 0:
        if rate <= 0:
            raise ValueError("Perfil en USD requiere tasa BCV para calcular")
        base_normal = q2(dec(profile.monthly_base_usd) * dec(rate))
    if base_normal <= 0:
        # 兼容旧档案：只作为最后回退，且必须已经切到 MONTHLY。
        base_normal = dec(profile.base_salary or 0)

    foreign_usd = dec(profile.foreign_bonus_usd or 0)
    salary_bonus = q2(foreign_usd * dec(rate)) if profile.bonus_is_salarial and foreign_usd > 0 else q2(0)
    non_salary_usd = dec(profile.cestaticket_usd or 0)
    if not profile.bonus_is_salarial:
        non_salary_usd += foreign_usd

    return {
        "base_normal_ves": q2(base_normal),
        "salary_bonus_ves": salary_bonus,
        "monthly_normal_ves": q2(base_normal + salary_bonus),
        "monthly_non_salary_ves": q2(0),
        "monthly_non_salary_usd": q2(non_salary_usd),
        "cestaticket_usd": q2(dec(profile.cestaticket_usd or 0)),
        "foreign_bonus_usd": q2(foreign_usd),
    }


def _component(
    *,
    item_id: int,
    code: str,
    name: str,
    kind: str,
    amount_ves,
    rate: float,
    is_salary: bool,
    flags: tuple[str, ...],
    legal_ref: str,
    original_amount=None,
    currency: str = "VES",
) -> PayrollItemComponent:
    amount = q2(amount_ves)
    return PayrollItemComponent(
        item_id=item_id,
        code=code,
        name=name,
        kind=kind,
        amount_original=float(dec(original_amount)) if original_amount is not None else float(amount),
        currency=currency,
        bcv_rate=float(rate),
        amount_ves=float(amount),
        amount_usd=float(q2(amount / dec(rate))) if rate > 0 else 0.0,
        is_salary=is_salary,
        affects_normal="normal" in flags,
        affects_integral="integral" in flags,
        affects_ivss="ivss" in flags,
        affects_rpe="rpe" in flags,
        affects_faov="faov" in flags,
        affects_inces="inces" in flags,
        affects_prestaciones="prestaciones" in flags,
        affects_pension="pension" in flags,
        legal_ref=legal_ref,
        source="VE_LEGAL_ENGINE",
    )


def _add_detail(
    session: Session,
    *,
    item_id: int,
    concept: PayrollConcept | None,
    code: str,
    name: str,
    kind: str,
    base: Any,
    rate: Any,
    amount: Any,
    calc_base: str,
    weeks: int,
    version: str,
    legal_ref: str,
) -> None:
    session.add(
        PayrollItemDetail(
            item_id=item_id,
            concept_id=concept.id if concept else None,
            concept_code=code,
            concept_name=name,
            kind=kind,
            calculation="PERCENT",
            base_type="GROSS",
            calc_base=calc_base,
            rule_version=version,
            legal_ref=legal_ref,
            weeks=weeks,
            rate=float(rate),
            base_normal_ves=float(q2(base)),
            base_integral_ves=float(q2(base)) if calc_base == "INTEGRAL" else 0.0,
            base_amount=float(q2(base)),
            amount=float(q2(amount)),
            amount_ves=float(q2(amount)),
            amount_usd=0.0,
            currency="VES",
        )
    )


def apply_ve_calculation(
    session: Session,
    period: PayrollPeriod,
    item: PayrollItem,
    profile: PayrollProfile,
) -> None:
    """计算单个员工并写 item / component / detail；不提交事务。"""
    params = parameters_from_period(period)
    rate = float(period.bcv_rate or item.bcv_rate or 0)
    inputs = profile_monthly_inputs(profile, rate)
    if inputs["monthly_non_salary_usd"] > 0 and rate <= 0:
        raise ValueError("Hay ingresos en USD y la tasa BCV del período es 0")

    start = date.fromisoformat(period.period_start)
    end = date.fromisoformat(period.period_end)
    result = calculate_payroll(
        period_start=start,
        period_end=end,
        monthly_normal_ves=inputs["monthly_normal_ves"],
        monthly_non_salary_ves=inputs["monthly_non_salary_ves"],
        monthly_non_salary_usd=inputs["monthly_non_salary_usd"],
        bcv_rate=rate,
        params=params,
    )

    factor = dec(result.snapshot["period"]["monthly_factor"])
    period_base_normal = q2(inputs["base_normal_ves"] * factor)
    period_salary_bonus = q2(inputs["salary_bonus_ves"] * factor)
    period_cestaticket_usd = q2(inputs["cestaticket_usd"] * factor)
    period_foreign_bonus_usd = q2(inputs["foreign_bonus_usd"] * factor)

    employer_total = q2(
        result.ivss_employer_ves
        + result.rpe_employer_ves
        + result.faov_employer_ves
        + result.inces_employer_ves
        + result.pension_employer_ves
        + result.lopcymat_employer_ves
    )

    # 旧列保持可用，但新列才是法定口径。
    item.base_salary = float(period_base_normal)
    item.bonus = float(result.period_non_salary_ves)
    item.gross_salary = float(q2(result.period_normal_ves + result.period_non_salary_ves))
    item.deductions = float(result.employee_deductions_ves)
    item.manual_deductions = 0.0
    item.employer_contributions = float(employer_total)
    item.total_cost = float(result.employer_cost_ves)
    item.net_salary = float(result.net_ves)
    item.currency = "VES"
    item.bcv_rate = rate
    item.normal_base_ves = float(result.period_normal_ves)
    item.integral_base_ves = float(dec(result.snapshot["bases"]["faov_base_ves"]))
    item.ivss_weeks = int(result.ivss_weeks)
    item.net_ves = float(result.net_ves)
    item.net_usd = float(result.net_usd)
    item.employer_cost_ves = float(result.employer_cost_ves)
    item.internal_cost_ves = float(result.employer_cost_ves)
    item.calculation_snapshot_json = json.dumps(
        {
            "engine": result.snapshot,
            "inputs": {key: str(value) for key, value in inputs.items()},
        },
        ensure_ascii=False,
        sort_keys=True,
    )

    for old in session.exec(select(PayrollItemComponent).where(PayrollItemComponent.item_id == item.id)).all():
        session.delete(old)
    for old in session.exec(select(PayrollItemDetail).where(PayrollItemDetail.item_id == item.id)).all():
        session.delete(old)
    session.flush()

    base_flags = ("normal", "integral", "ivss", "rpe", "faov", "inces", "prestaciones", "pension")
    session.add(
        _component(
            item_id=item.id,
            code="SALARIO_BASE",
            name="Salario base normal",
            kind="EARNING",
            amount_ves=period_base_normal,
            rate=rate,
            is_salary=True,
            flags=base_flags,
            legal_ref="LOTTT Art. 104",
        )
    )
    if inputs["salary_bonus_ves"] > 0:
        session.add(
            _component(
                item_id=item.id,
                code="BONO_SALARIAL",
                name="Bono extranjero con carácter salarial",
                kind="EARNING",
                amount_ves=period_salary_bonus,
                rate=rate,
                is_salary=True,
                flags=base_flags,
                legal_ref="TSJ 523/2025:分析的逐项定性",
                original_amount=period_foreign_bonus_usd,
                currency="USD",
            )
        )
    if inputs["cestaticket_usd"] > 0:
        session.add(
            _component(
                item_id=item.id,
                code="CESTATICKET",
                name="Cestaticket (no salarial)",
                kind="EARNING",
                amount_ves=q2(period_cestaticket_usd * dec(rate)),
                rate=rate,
                is_salary=False,
                flags=("pension",),
                legal_ref="Cestaticket no forma salario (confirmar criterio local)",
                original_amount=period_cestaticket_usd,
                currency="USD",
            )
        )
    if inputs["foreign_bonus_usd"] > 0 and not profile.bonus_is_salarial:
        session.add(
            _component(
                item_id=item.id,
                code="BONO_EXTRANJERO",
                name="Bono extranjero no salarial",
                kind="EARNING",
                amount_ves=q2(period_foreign_bonus_usd * dec(rate)),
                rate=rate,
                is_salary=False,
                flags=("pension",),
                legal_ref="TSJ 523/2025: socially motivated supplement; evidence required",
                original_amount=period_foreign_bonus_usd,
                currency="USD",
            )
        )

    concepts = {concept.code: concept for concept in session.exec(select(PayrollConcept)).all()}

    def add_deduction(code: str, name: str, amount, base, calc_base: str, weeks: int, legal: str) -> None:
        session.add(
            _component(
                item_id=item.id,
                code=code,
                name=name,
                kind="DEDUCTION",
                amount_ves=q2(amount),
                rate=rate,
                is_salary=False,
                flags=(),
                legal_ref=legal,
            )
        )
        _add_detail(
            session,
            item_id=item.id,
            concept=concepts.get(code),
            code=code,
            name=name,
            kind="EMPLOYEE_DEDUCTION",
            base=base,
            rate=params.__dict__[{
                "IVSS_EMP": "ivss_employee_rate",
                "RPE_EMP": "rpe_employee_rate",
                "FAOV_EMP": "faov_employee_rate",
            }[code]],
            amount=amount,
            calc_base=calc_base,
            weeks=weeks,
            version=params.version,
            legal_ref=legal,
        )

    add_deduction(
        "IVSS_EMP",
        "IVSS 4%",
        result.ivss_employee_ves,
        result.snapshot["bases"]["ivss_base_ves"],
        "NORMAL",
        result.ivss_weeks,
        "LSS Art. 19",
    )
    add_deduction(
        "RPE_EMP",
        "RPE 0,5%",
        result.rpe_employee_ves,
        result.snapshot["bases"]["rpe_base_ves"],
        "NORMAL",
        result.ivss_weeks,
        "Decreto RPE",
    )
    add_deduction(
        "FAOV_EMP",
        "FAOV 1%",
        result.faov_employee_ves,
        result.snapshot["bases"]["faov_base_ves"],
        "INTEGRAL",
        0,
        "Ley FAOV",
    )

    def add_employer(code: str, name: str, amount, base, calc_base: str, rate_value, weeks: int, legal: str) -> None:
        session.add(
            _component(
                item_id=item.id,
                code=code,
                name=name,
                kind="EMPLOYER_CONTRIBUTION",
                amount_ves=q2(amount),
                rate=rate,
                is_salary=False,
                flags=(),
                legal_ref=legal,
            )
        )
        _add_detail(
            session,
            item_id=item.id,
            concept=concepts.get(code),
            code=code,
            name=name,
            kind="EMPLOYER_CONTRIBUTION",
            base=base,
            rate=rate_value,
            amount=amount,
            calc_base=calc_base,
            weeks=weeks,
            version=params.version,
            legal_ref=legal,
        )

    add_employer(
        "IVSS_PAT",
        "IVSS patronal",
        result.ivss_employer_ves,
        result.snapshot["bases"]["ivss_base_ves"],
        "NORMAL",
        params.ivss_employer_rate,
        result.ivss_weeks,
        "LSS Art. 19",
    )
    add_employer(
        "RPE_PAT",
        "RPE patronal 2%",
        result.rpe_employer_ves,
        result.snapshot["bases"]["rpe_base_ves"],
        "NORMAL",
        params.rpe_employer_rate,
        result.ivss_weeks,
        "Decreto RPE",
    )
    add_employer(
        "FAOV_PAT",
        "FAOV patronal 2%",
        result.faov_employer_ves,
        result.snapshot["bases"]["faov_base_ves"],
        "INTEGRAL",
        params.faov_employer_rate,
        0,
        "Ley FAOV",
    )
    add_employer(
        "INCES_PAT",
        "INCES patronal 2%",
        result.inces_employer_ves,
        result.snapshot["bases"]["monthly_normal_ves"],
        "NORMAL",
        params.inces_employer_rate,
        0,
        "Ley INCES",
    )
    add_employer(
        "PENSION_PAT",
        "Contribución especial 9%",
        result.pension_employer_ves,
        result.snapshot["bases"]["pension_base_ves"],
        "TOTAL_REMUNERATION",
        params.pension_employer_rate,
        0,
        "Contribución especial (confirmar criterio local)",
    )
    if result.lopcymat_employer_ves > 0:
        add_employer(
            "LOPCYMAT_PAT",
            "LOPCYMAT patronal",
            result.lopcymat_employer_ves,
            result.snapshot["bases"]["lopcymat_base_ves"],
            "NORMAL",
            params.lopcymat_employer_rate,
            0,
            "LOPCYMAT Art. 83 (tasa según clasificación INPSASEL)",
        )
