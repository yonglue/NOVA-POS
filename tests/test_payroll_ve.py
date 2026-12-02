"""P0 工资内核金标测试：只跑纯计算，不接数据库、不接 UI。"""
from datetime import date
from decimal import Decimal

import pytest

from app.services.payroll_ve import (
    PayrollParameters,
    calculate_payroll,
    count_mondays,
    full_years,
    monthly_factor,
    salary_integral,
    termination_settlement,
    utilidades_amount,
    vacation_amounts,
)


PARAMS = PayrollParameters()


def test_monday_count_and_monthly_factor():
    assert count_mondays(date(2026, 11, 1), date(2026, 11, 21)) == 3  # 2, 9, 16
    assert monthly_factor(date(2026, 11, 1), date(2026, 11, 15)) == Decimal("0.5000")
    assert monthly_factor(date(2026, 11, 1), date(2026, 11, 30)) == Decimal("1.0000")
    assert monthly_factor(date(2026, 11, 1), date(2026, 12, 31)) == Decimal("2.0000")


def test_minimum_wage_ivss_and_rpe_for_three_mondays():
    result = calculate_payroll(
        period_start=date(2026, 11, 1),
        period_end=date(2026, 11, 21),
        monthly_normal_ves=130,
        bcv_rate=100,
        params=PARAMS,
    )
    assert result.ivss_weeks == 3
    assert result.ivss_employee_ves == Decimal("3.60")
    assert result.ivss_employer_ves == Decimal("8.10")
    assert result.rpe_employee_ves == Decimal("0.45")
    assert result.rpe_employer_ves == Decimal("1.80")
    assert result.net_ves == Decimal("86.04")


def test_high_salary_uses_ivss_5x_and_rpe_10x_caps():
    result = calculate_payroll(
        period_start=date(2026, 11, 1),
        period_end=date(2026, 11, 21),
        monthly_normal_ves=6000,
        bcv_rate=100,
        params=PARAMS,
    )
    # IVSS：650×12/52×4%×3 = 18；RPE：1300×12/52×0.5%×3 = 4.50
    assert result.ivss_employee_ves == Decimal("18.00")
    assert result.rpe_employee_ves == Decimal("4.50")
    assert result.net_ves == Decimal("4135.32")


def test_non_salary_usd_does_not_affect_ivss_faov_but_affects_pension():
    result = calculate_payroll(
        period_start=date(2026, 11, 1),
        period_end=date(2026, 11, 21),
        monthly_normal_ves=130,
        monthly_non_salary_usd=200,
        bcv_rate=100,
        params=PARAMS,
    )
    assert result.ivss_employee_ves == Decimal("3.60")
    assert result.faov_employee_ves == Decimal("0.91")
    assert result.net_ves == Decimal("86.04")
    assert result.net_usd == Decimal("140.00")
    # 养老金基数 = (130 + 200×100)×0.7×9%
    assert result.pension_employer_ves == Decimal("1268.19")


def test_mixed_currency_keeps_net_ves_and_net_usd_separate():
    result = calculate_payroll(
        period_start=date(2026, 11, 1),
        period_end=date(2026, 11, 30),
        monthly_normal_ves=6000,
        monthly_non_salary_ves=100,
        monthly_non_salary_usd=50,
        bcv_rate=100,
        params=PARAMS,
    )
    assert result.period_non_salary_ves == Decimal("100.00")
    assert result.period_non_salary_usd == Decimal("50.00")
    assert result.net_ves == Decimal("6002.25")  # 6000 + 100 - (18 + 4.50 + 60.25)
    assert result.net_usd == Decimal("50.00")


def test_salary_integral_and_quarter_deposit():
    daily, util_aliq, vac_aliq, integral_monthly, integral_daily = salary_integral(3000, PARAMS)
    assert daily == Decimal("100.0000")
    assert util_aliq == Decimal("8.3333")
    assert vac_aliq == Decimal("4.1667")
    assert integral_monthly == Decimal("3012.50")
    assert integral_daily == Decimal("100.4167")
    assert PARAMS.vacation_days == 15
    assert vacation_amounts(3000, PARAMS) == (Decimal("1500.00"), Decimal("1500.00"))
    assert utilidades_amount(3000, PARAMS) == Decimal("3000.00")


def test_termination_compares_ledger_vs_30_days_per_year_and_deducts_advance():
    assert full_years(Decimal("3.4")) == 3
    assert full_years(Decimal("3.6")) == 4
    settlement = termination_settlement(
        monthly_normal_ves=3000,
        years_of_service=3.4,
        ledger_balance_ves=5000,
        advances_ves=1000,
        params=PARAMS,
    )
    # 30 × 100.4167 × 3 = 9037.50 > 台账 5000；扣 1000 = 8037.50
    assert settlement == Decimal("8037.50")


def test_snapshot_contains_parameter_version_and_bases():
    result = calculate_payroll(
        period_start=date(2026, 11, 1),
        period_end=date(2026, 11, 21),
        monthly_normal_ves=130,
        bcv_rate=100,
        params=PARAMS,
    )
    assert result.snapshot["parameters"]["version"] == PARAMS.version
    assert result.snapshot["bases"]["ivss_base_ves"] == "130.00"
    assert result.snapshot["bases"]["rpe_base_ves"] == "130.00"
    assert result.snapshot["period"]["ivss_weeks"] == 3


def test_usd_component_requires_bcv_rate():
    with pytest.raises(ValueError):
        calculate_payroll(
            period_start=date(2026, 11, 1),
            period_end=date(2026, 11, 21),
            monthly_normal_ves=130,
            monthly_non_salary_usd=10,
            bcv_rate=0,
            params=PARAMS,
        )
