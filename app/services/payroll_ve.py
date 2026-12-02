"""委内瑞拉法定工资计算内核（P0，纯函数，不依赖数据库/UI）。

设计原则：
- 金额一律 Decimal，量化到分；禁止 float 进入计算。
- 法律参数全部从外部传入并形成快照；本模块只提供 2026 参考默认值，不是法律意见。
- 工资/非工资严格分离：非工资奖金不进 IVSS/RPE/FAOV/INCES/prestaciones，
  但按现行 9% 养老金特别贡献口径进入 pension 基数。
- IVSS/RPE 按期间实际周一数按周计；FAOV/养老金按自然月比例分摊。
"""
from __future__ import annotations

from calendar import monthrange
from dataclasses import asdict, dataclass
from datetime import date, timedelta
from decimal import Decimal, ROUND_HALF_UP
from typing import Any


CENT = Decimal("0.01")
ZERO = Decimal("0.00")


def dec(value: Any) -> Decimal:
    if isinstance(value, Decimal):
        return value
    return Decimal(str(value if value is not None else 0))


def q2(value: Any) -> Decimal:
    return dec(value).quantize(CENT, rounding=ROUND_HALF_UP)


def q4(value: Any) -> Decimal:
    return dec(value).quantize(Decimal("0.0001"), rounding=ROUND_HALF_UP)


def count_mondays(start: date, end: date) -> int:
    """期间内实际周一数；IVSS/RPE 的周 cotisation 以周一为操作参考。"""
    if end < start:
        raise ValueError("period_end 不能早于 period_start")
    count = 0
    current = start
    while current <= end:
        if current.weekday() == 0:
            count += 1
        current += timedelta(days=1)
    return count


def monthly_factor(start: date, end: date) -> Decimal:
    """按自然月切分，返回该期间占“一个月”的比例。

    整月为 1.0000；11 月 1–15 日为 15/30=0.5000；
    跨月期间分别按各月天数计算，避免用固定 0.5/0.25 拍脑袋。
    """
    if end < start:
        raise ValueError("period_end 不能早于 period_start")
    total = Decimal("0")
    cursor = start
    while cursor <= end:
        month_end = date(cursor.year, cursor.month, monthrange(cursor.year, cursor.month)[1])
        segment_end = min(end, month_end)
        days = (segment_end - cursor).days + 1
        total += Decimal(days) / Decimal(monthrange(cursor.year, cursor.month)[1])
        cursor = segment_end + timedelta(days=1)
    return q4(total)


def full_years(years_of_service: Any) -> int:
    """Art. 142：服务零头超过 6 个月按一年；不超过 6 个月不计。"""
    years = dec(years_of_service)
    if years <= 0:
        return 0
    whole = int(years)
    fraction = years - whole
    return whole + (1 if fraction > Decimal("0.5") else 0)


@dataclass(frozen=True)
class PayrollParameters:
    """一次工资计算使用的法律参数快照，不随代码版本变化。"""

    minimum_wage_ves: Decimal = Decimal("130")
    ivss_employee_rate: Decimal = Decimal("0.04")
    ivss_employer_rate: Decimal = Decimal("0.09")
    ivss_cap_min_wages: Decimal = Decimal("5")
    rpe_employee_rate: Decimal = Decimal("0.005")
    rpe_employer_rate: Decimal = Decimal("0.02")
    rpe_cap_min_wages: Decimal = Decimal("10")
    faov_employee_rate: Decimal = Decimal("0.01")
    faov_employer_rate: Decimal = Decimal("0.02")
    inces_employer_rate: Decimal = Decimal("0.02")
    pension_employer_rate: Decimal = Decimal("0.09")
    # 可选情景参数：默认 0 表示不启用，避免在未确认公司档案前改变现有工资结果。
    pension_min_base_ves: Decimal = Decimal("0")
    lopcymat_employer_rate: Decimal = Decimal("0")
    vacation_days: int = 15
    vacation_bonus_days: int = 15
    utilidades_days: int = 30
    version: str = "ve-2026-reference"
    effective_from: str = "2026-01-01"
    effective_to: str | None = None
    legal_ref: str = "LOTTT 2012; LSS; RPE; FAOV; INCES; Pension contribution. Confirm with local accountant."

    def validate(self) -> None:
        for name in (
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
        ):
            if dec(getattr(self, name)) < 0:
                raise ValueError(f"{name} 不能为负")
        if dec(self.minimum_wage_ves) <= 0:
            raise ValueError("minimum_wage_ves 必须大于 0")
        if dec(self.ivss_cap_min_wages) <= 0 or dec(self.rpe_cap_min_wages) <= 0:
            raise ValueError("封顶倍数必须大于 0")
        if self.effective_to and self.effective_to < self.effective_from:
            raise ValueError("effective_to 不能早于 effective_from")
        if self.vacation_days < 0 or self.vacation_bonus_days < 0 or self.utilidades_days < 0:
            raise ValueError("假期/福利天数不能为负")


@dataclass(frozen=True)
class PayrollResult:
    period_normal_ves: Decimal
    period_non_salary_ves: Decimal
    period_non_salary_usd: Decimal
    ivss_weeks: int
    ivss_employee_ves: Decimal
    ivss_employer_ves: Decimal
    rpe_employee_ves: Decimal
    rpe_employer_ves: Decimal
    faov_employee_ves: Decimal
    faov_employer_ves: Decimal
    inces_employer_ves: Decimal
    pension_employer_ves: Decimal
    lopcymat_employer_ves: Decimal
    employee_deductions_ves: Decimal
    net_ves: Decimal
    net_usd: Decimal
    employer_cost_ves: Decimal
    normal_daily_ves: Decimal
    integral_monthly_ves: Decimal
    integral_daily_ves: Decimal
    vacation_pay_ves: Decimal
    vacation_bonus_ves: Decimal
    utilidades_ves: Decimal
    prestaciones_quarter_ves: Decimal
    termination_settlement_ves: Decimal
    snapshot: dict[str, Any]


def salary_integral(monthly_normal_ves: Any, params: PayrollParameters) -> tuple[Decimal, ...]:
    """返回 (normal_daily, utilidades_alicuota, vacaciones_alicuota, integral_monthly, integral_daily)。"""
    normal = q2(monthly_normal_ves)
    daily = (normal / Decimal("30")).quantize(Decimal("0.0001"), rounding=ROUND_HALF_UP)
    util_aliq = (daily * Decimal(params.utilidades_days) / Decimal("360")).quantize(
        Decimal("0.0001"), rounding=ROUND_HALF_UP
    )
    vac_aliq = (daily * Decimal(params.vacation_bonus_days) / Decimal("360")).quantize(
        Decimal("0.0001"), rounding=ROUND_HALF_UP
    )
    integral_monthly = q2(normal + util_aliq + vac_aliq)
    integral_daily = (integral_monthly / Decimal("30")).quantize(
        Decimal("0.0001"), rounding=ROUND_HALF_UP
    )
    return daily, util_aliq, vac_aliq, integral_monthly, integral_daily


def vacation_amounts(monthly_normal_ves: Any, params: PayrollParameters) -> tuple[Decimal, Decimal]:
    """年度 vacaciones 与 bono vacacional 的参考金额（不按月分摊）。"""
    daily, _, _, _, _ = salary_integral(monthly_normal_ves, params)
    return q2(daily * Decimal(params.vacation_days)), q2(daily * Decimal(params.vacation_bonus_days))


def utilidades_amount(monthly_normal_ves: Any, params: PayrollParameters) -> Decimal:
    daily, _, _, _, _ = salary_integral(monthly_normal_ves, params)
    return q2(daily * Decimal(params.utilidades_days))


def prestaciones_quarter(monthly_normal_ves: Any, params: PayrollParameters) -> Decimal:
    _, _, _, _, integral_daily = salary_integral(monthly_normal_ves, params)
    return q2(integral_daily * Decimal("15"))


def termination_settlement(
    *,
    monthly_normal_ves: Any,
    years_of_service: Any,
    ledger_balance_ves: Any,
    advances_ves: Any = 0,
    params: PayrollParameters,
) -> Decimal:
    """离职比较：台账余额 vs 30 天/年 × 最后 integral daily，取高者，再扣已预支。"""
    _, _, _, _, integral_daily = salary_integral(monthly_normal_ves, params)
    statutory = q2(integral_daily * Decimal("30") * Decimal(full_years(years_of_service)))
    ledger = q2(ledger_balance_ves)
    payable = max(ledger, statutory) - q2(advances_ves)
    return max(payable, ZERO)


def calculate_payroll(
    *,
    period_start: date,
    period_end: date,
    monthly_normal_ves: Any,
    params: PayrollParameters,
    monthly_non_salary_ves: Any = 0,
    monthly_non_salary_usd: Any = 0,
    bcv_rate: Any = 0,
    years_of_service: Any = 0,
    prestaciones_ledger_ves: Any = 0,
    prestaciones_advances_ves: Any = 0,
) -> PayrollResult:
    """计算一个期间。monthly_* 是月度口径；内部按自然月比例分摊到期间。"""
    params.validate()
    normal = q2(monthly_normal_ves)
    non_salary_ves = q2(monthly_non_salary_ves)
    non_salary_usd = q2(monthly_non_salary_usd)
    rate = q4(bcv_rate)
    if non_salary_usd > 0 and rate <= 0:
        raise ValueError("有 USD 非工资收入时必须提供 BCV 汇率")

    factor = monthly_factor(period_start, period_end)
    weeks = count_mondays(period_start, period_end)

    period_normal = q2(normal * factor)
    period_non_salary_ves = q2(non_salary_ves * factor)
    period_non_salary_usd = q2(non_salary_usd * factor)

    ivss_cap = q2(params.minimum_wage_ves * params.ivss_cap_min_wages)
    ivss_base = min(normal, ivss_cap)
    ivss_weekly = (ivss_base * Decimal("12") / Decimal("52")).quantize(
        Decimal("0.0001"), rounding=ROUND_HALF_UP
    )
    ivss_employee = q2(ivss_weekly * params.ivss_employee_rate * weeks)
    ivss_employer = q2(ivss_weekly * params.ivss_employer_rate * weeks)

    rpe_cap = q2(params.minimum_wage_ves * params.rpe_cap_min_wages)
    rpe_base = min(normal, rpe_cap)
    rpe_weekly = (rpe_base * Decimal("12") / Decimal("52")).quantize(
        Decimal("0.0001"), rounding=ROUND_HALF_UP
    )
    rpe_employee = q2(rpe_weekly * params.rpe_employee_rate * weeks)
    rpe_employer = q2(rpe_weekly * params.rpe_employer_rate * weeks)

    normal_daily, util_aliq, vac_aliq, integral_monthly, integral_daily = salary_integral(normal, params)
    faov_base = q2(integral_monthly * factor)
    faov_employee = q2(faov_base * params.faov_employee_rate)
    faov_employer = q2(faov_base * params.faov_employer_rate)

    inces_employer = q2(period_normal * params.inces_employer_rate)

    # 9% 养老金特别贡献：工资 + 非工资奖金（USD 按 BCV 折算）；按月度基数分摊。
    # 可选最低基数：只有显式传入 pension_min_base_ves 时才启用，默认 0 保持旧结果。
    pension_base_raw = q2((normal + non_salary_ves + (non_salary_usd * rate)) * factor)
    pension_floor = q2(params.pension_min_base_ves * factor)
    pension_base = max(pension_base_raw, pension_floor)
    pension_employer = q2(pension_base * params.pension_employer_rate)

    # LOPCYMAT 是雇主单独成本，不扣员工；可选费率默认 0，便于先模拟再启用。
    lopcymat_base = period_normal
    lopcymat_employer = q2(lopcymat_base * params.lopcymat_employer_rate)

    employee_deductions = q2(ivss_employee + rpe_employee + faov_employee)
    net_ves = q2(period_normal + period_non_salary_ves - employee_deductions)
    net_usd = period_non_salary_usd

    employer_cost = q2(
        period_normal
        + period_non_salary_ves
        + (period_non_salary_usd * rate)
        + ivss_employer
        + rpe_employer
        + faov_employer
        + inces_employer
        + pension_employer
        + lopcymat_employer
    )

    vacation_pay, vacation_bonus = vacation_amounts(normal, params)
    utilidades = utilidades_amount(normal, params)
    quarter = prestaciones_quarter(normal, params)
    termination = termination_settlement(
        monthly_normal_ves=normal,
        years_of_service=years_of_service,
        ledger_balance_ves=prestaciones_ledger_ves,
        advances_ves=prestaciones_advances_ves,
        params=params,
    )

    snapshot = {
        "parameters": {
            "version": params.version,
            "effective_from": params.effective_from,
            "effective_to": params.effective_to,
            "legal_ref": params.legal_ref,
            "minimum_wage_ves": str(q2(params.minimum_wage_ves)),
            "ivss_employee_rate": str(q4(params.ivss_employee_rate)),
            "ivss_employer_rate": str(q4(params.ivss_employer_rate)),
            "ivss_cap_min_wages": str(q4(params.ivss_cap_min_wages)),
            "rpe_employee_rate": str(q4(params.rpe_employee_rate)),
            "rpe_employer_rate": str(q4(params.rpe_employer_rate)),
            "rpe_cap_min_wages": str(q4(params.rpe_cap_min_wages)),
            "faov_employee_rate": str(q4(params.faov_employee_rate)),
            "faov_employer_rate": str(q4(params.faov_employer_rate)),
            "inces_employer_rate": str(q4(params.inces_employer_rate)),
            "pension_employer_rate": str(q4(params.pension_employer_rate)),
            "pension_min_base_ves": str(q2(params.pension_min_base_ves)),
            "lopcymat_employer_rate": str(q4(params.lopcymat_employer_rate)),
        },
        "period": {
            "start": period_start.isoformat(),
            "end": period_end.isoformat(),
            "monthly_factor": str(factor),
            "ivss_weeks": weeks,
        },
        "bases": {
            "monthly_normal_ves": str(normal),
            "monthly_integral_ves": str(integral_monthly),
            "ivss_base_ves": str(q2(ivss_base)),
            "rpe_base_ves": str(q2(rpe_base)),
            "faov_base_ves": str(faov_base),
            "pension_base_raw_ves": str(pension_base_raw),
            "pension_floor_ves": str(pension_floor),
            "pension_base_ves": str(pension_base),
            "lopcymat_base_ves": str(q2(lopcymat_base)),
        },
    }

    return PayrollResult(
        period_normal_ves=period_normal,
        period_non_salary_ves=period_non_salary_ves,
        period_non_salary_usd=period_non_salary_usd,
        ivss_weeks=weeks,
        ivss_employee_ves=ivss_employee,
        ivss_employer_ves=ivss_employer,
        rpe_employee_ves=rpe_employee,
        rpe_employer_ves=rpe_employer,
        faov_employee_ves=faov_employee,
        faov_employer_ves=faov_employer,
        inces_employer_ves=inces_employer,
        pension_employer_ves=pension_employer,
        lopcymat_employer_ves=lopcymat_employer,
        employee_deductions_ves=employee_deductions,
        net_ves=net_ves,
        net_usd=net_usd,
        employer_cost_ves=employer_cost,
        normal_daily_ves=normal_daily,
        integral_monthly_ves=integral_monthly,
        integral_daily_ves=integral_daily,
        vacation_pay_ves=vacation_pay,
        vacation_bonus_ves=vacation_bonus,
        utilidades_ves=utilidades,
        prestaciones_quarter_ves=quarter,
        termination_settlement_ves=termination,
        snapshot=snapshot,
    )


def result_as_dict(result: PayrollResult) -> dict[str, Any]:
    data = asdict(result)
    for key, value in data.items():
        if isinstance(value, Decimal):
            data[key] = str(value)
    return data
