"""工资情景矩阵：IVSS 风险费率、LOPCYMAT、养老金最低基数。

这些测试只验证“参数化后引擎能按情景正确计算”，不宣称某个费率就是公司实际核定值。
"""
from dataclasses import replace
from datetime import date
from decimal import Decimal

import pytest
from sqlmodel import select

from app.models import Employee, PayrollItem, PayrollItemComponent, PayrollItemDetail
from app.services.payroll_seed import (
    build_engine_parameters,
    seed_demo_employees,
    seed_reference_parameters,
)
from app.services.payroll_ve import PayrollParameters, calculate_payroll


PARAMS = PayrollParameters()


@pytest.mark.parametrize(
    ("employer_rate", "expected"),
    [("0.09", Decimal("8.10")), ("0.10", Decimal("9.00")), ("0.11", Decimal("9.90"))],
)
def test_ivss_employer_risk_rates_are_switchable(employer_rate, expected):
    params = replace(PARAMS, ivss_employer_rate=Decimal(employer_rate))
    result = calculate_payroll(
        period_start=date(2026, 11, 1),
        period_end=date(2026, 11, 21),
        monthly_normal_ves=130,
        bcv_rate=100,
        params=params,
    )
    assert result.ivss_weeks == 3
    assert result.ivss_employer_ves == expected
    assert result.ivss_employee_ves == Decimal("3.60")
    assert result.snapshot["parameters"]["ivss_employer_rate"] == f"{Decimal(employer_rate):.4f}"


def test_lopcymat_is_optional_employer_cost_and_does_not_touch_net():
    base = calculate_payroll(
        period_start=date(2026, 11, 1),
        period_end=date(2026, 11, 21),
        monthly_normal_ves=6000,
        bcv_rate=100,
        params=PARAMS,
    )
    with_lopcymat = calculate_payroll(
        period_start=date(2026, 11, 1),
        period_end=date(2026, 11, 21),
        monthly_normal_ves=6000,
        bcv_rate=100,
        params=replace(PARAMS, lopcymat_employer_rate=Decimal("0.10")),
    )
    # 21 天 = 0.7 个月；normal 6000 × 0.7 = 4200；10% = 420。
    assert with_lopcymat.lopcymat_employer_ves == Decimal("420.00")
    assert with_lopcymat.employer_cost_ves - base.employer_cost_ves == Decimal("420.00")
    assert with_lopcymat.net_ves == base.net_ves
    assert with_lopcymat.ivss_employee_ves == base.ivss_employee_ves
    assert with_lopcymat.snapshot["bases"]["lopcymat_base_ves"] == "4200.00"


def test_pension_minimum_base_only_applies_when_explicitly_set():
    no_floor = calculate_payroll(
        period_start=date(2026, 11, 1),
        period_end=date(2026, 11, 21),
        monthly_normal_ves=130,
        bcv_rate=100,
        params=PARAMS,
    )
    with_floor = calculate_payroll(
        period_start=date(2026, 11, 1),
        period_end=date(2026, 11, 21),
        monthly_normal_ves=130,
        bcv_rate=100,
        params=replace(PARAMS, pension_min_base_ves=Decimal("10000")),
    )
    assert no_floor.snapshot["bases"]["pension_base_raw_ves"] == "91.00"
    assert no_floor.snapshot["bases"]["pension_base_ves"] == "91.00"
    # 10000 × 0.7 = 7000；9% = 630。
    assert with_floor.snapshot["bases"]["pension_floor_ves"] == "7000.00"
    assert with_floor.snapshot["bases"]["pension_base_ves"] == "7000.00"
    assert with_floor.pension_employer_ves == Decimal("630.00")
    assert with_floor.net_ves == no_floor.net_ves


def test_salary_bonus_changes_ivss_but_non_salary_bonus_does_not():
    common = dict(
        period_start=date(2026, 11, 1),
        period_end=date(2026, 11, 21),
        bcv_rate=10,
        params=PARAMS,
    )
    base = calculate_payroll(monthly_normal_ves=130, **common)
    non_salary = calculate_payroll(
        monthly_normal_ves=130,
        monthly_non_salary_usd=10,
        **common,
    )
    salary_bonus = calculate_payroll(
        monthly_normal_ves=230,  # 130 + 10 USD × 10，作为工资奖金并入 normal
        **common,
    )
    assert non_salary.ivss_employee_ves == base.ivss_employee_ves
    assert non_salary.faov_employee_ves == base.faov_employee_ves
    assert non_salary.pension_employer_ves > base.pension_employer_ves
    assert salary_bonus.ivss_employee_ves > base.ivss_employee_ves
    assert salary_bonus.faov_employee_ves > base.faov_employee_ves
    assert salary_bonus.net_usd == 0
    assert non_salary.net_usd == Decimal("7.00")  # 10 USD × 0.7 个月


def test_build_engine_parameters_only_enables_lopcymat_when_flag_is_set():
    disabled = build_engine_parameters({"PENSION_MIN_BASE_VES": 10000})
    assert disabled.pension_min_base_ves == Decimal("10000.000000")
    assert disabled.lopcymat_employer_rate == 0

    enabled = build_engine_parameters(
        {
            "PENSION_MIN_BASE_VES": 10000,
            "LOPCYMAT_ENABLED": 1,
            "LOPCYMAT_REFERENCE_RATE": "0.05",
        }
    )
    assert enabled.lopcymat_employer_rate == Decimal("0.050000")
    assert enabled.pension_min_base_ves == Decimal("10000.000000")


def _activate_parameter(client, code, value, unit="PERCENT"):
    created = client.post(
        "/api/payroll/parameters",
        json={
            "code": code,
            "name": f"Escenario {code}",
            "category": "LOPCYMAT" if "LOPCYMAT" in code else "PENSION",
            "value": value,
            "unit": unit,
            "currency": "VES",
            "effective_from": "2026-01-01",
            "version": "scenario-test",
            "status": "DRAFT",
        },
    )
    assert created.status_code == 200, created.text
    activated = client.post(f"/api/payroll/parameters/{created.json()['id']}/activate")
    assert activated.status_code == 200, activated.text


def test_period_with_optional_scenario_writes_lopcymat_component_and_detail(client, session):
    seed_reference_parameters(session, activate=True)
    seed_demo_employees(session, count=1)
    _activate_parameter(client, "LOPCYMAT_ENABLED", 1, unit="MULTIPLIER")
    _activate_parameter(client, "PENSION_MIN_BASE_VES", 10000, unit="VES")

    employee = session.exec(select(Employee).where(Employee.employee_code == "DEMO-001")).one()
    created = client.post(
        "/api/payroll/periods",
        json={
            "period_start": "2026-11-01",
            "period_end": "2026-11-21",
            "employee_ids": [employee.id],
            "bcv_rate": 100,
        },
    )
    assert created.status_code == 200, created.text
    pid = created.json()["id"]
    item = client.get(f"/api/payroll/periods/{pid}").json()["items"][0]

    components = {row["code"]: row for row in item["components"]}
    assert components["LOPCYMAT_PAT"]["amount_ves"] == 0.68  # 91 × 0.75%
    assert any(row["concept_code"] == "LOPCYMAT_PAT" for row in item["details"])
    # 10,000 × 0.7 = 7,000；9% = 630；员工净额仍为 86.04。
    assert item["net_ves"] == 86.04
    assert round(float(item["employer_contributions"]), 2) > 0

    real_item = session.get(PayrollItem, item["id"])
    assert real_item is not None
    lopcymat = session.exec(
        select(PayrollItemComponent).where(
            PayrollItemComponent.item_id == real_item.id,
            PayrollItemComponent.code == "LOPCYMAT_PAT",
        )
    ).one()
    assert round(float(lopcymat.amount_ves), 2) == 0.68
    details = session.exec(
        select(PayrollItemDetail).where(PayrollItemDetail.item_id == real_item.id)
    ).all()
    assert any(row.concept_code == "LOPCYMAT_PAT" for row in details)
