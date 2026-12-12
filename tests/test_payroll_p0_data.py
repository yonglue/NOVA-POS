"""工资 P0 数据底座：参数版本、DEMO 档案、建期规则快照与参数 API。"""
import json

import pytest
from sqlmodel import select

from app.models import (
    Employee,
    PayrollConcept,
    PayrollCost,
    PayrollItem,
    PayrollParameter,
    PayrollPeriod,
    PayrollProfile,
    PayrollProfileVersion,
)
from app.services.payroll_seed import (
    active_parameter_values,
    build_engine_parameters,
    parameter_snapshot_json,
    seed_demo_employees,
    seed_reference_concepts,
    seed_reference_parameters,
)


def test_reference_parameters_are_idempotent_and_activate(session):
    created = seed_reference_parameters(session, activate=False)
    assert created == 18
    assert len(session.exec(select(PayrollParameter).where(PayrollParameter.status == "DRAFT")).all()) == 18

    activated = seed_reference_parameters(session, activate=True)
    assert activated == 0
    assert len(session.exec(select(PayrollParameter).where(PayrollParameter.status == "ACTIVE")).all()) == 18

    values = active_parameter_values(session, "2026-11-21")
    params = build_engine_parameters(values)
    assert str(params.minimum_wage_ves) == "130.000000"
    assert str(params.ivss_employee_rate) == "0.040000"
    assert str(params.rpe_cap_min_wages) == "10.000000"

    snapshot = json.loads(parameter_snapshot_json(params, values))
    assert snapshot["version"] == "ve-2026-reference"
    assert snapshot["parameters"]["minimum_wage_ves"] == "130.000000"
    assert snapshot["source_values"]["MIN_WAGE_VES"] == "130.000000"


def test_seed_demo_employees_creates_profiles_and_versions_without_duplicates(session):
    first = seed_demo_employees(session, count=10)
    second = seed_demo_employees(session, count=10)
    assert first == 10
    assert second == 0

    employees = session.exec(select(Employee).where(Employee.employee_code.like("DEMO-%"))).all()
    assert len(employees) == 10
    profiles = session.exec(select(PayrollProfile)).all()
    versions = session.exec(select(PayrollProfileVersion)).all()
    assert len(profiles) == 10
    assert len(versions) == 10
    assert all(profile.salary_mode == "MONTHLY" for profile in profiles)
    assert any(float(profile.foreign_bonus_usd or 0) == 200 for profile in profiles)


def test_reference_concepts_are_idempotent(session):
    first = seed_reference_concepts(session)
    second = seed_reference_concepts(session)
    assert first == 8
    assert second == 0
    concepts = session.exec(select(PayrollConcept)).all()
    assert len(concepts) == 8
    assert {concept.code for concept in concepts} >= {"IVSS_EMP", "RPE_EMP", "FAOV_EMP", "PENSION_PAT"}


def test_period_freezes_active_parameter_snapshot(client, session):
    seed_reference_parameters(session, activate=True)
    seed_demo_employees(session, count=3)
    employee_ids = [employee.id for employee in session.exec(select(Employee)).all()]

    response = client.post(
        "/api/payroll/periods",
        json={"period_start": "2026-11-01", "period_end": "2026-11-21", "employee_ids": employee_ids, "bcv_rate": 100},
    )
    assert response.status_code == 200, response.text

    period_id = response.json()["id"]
    period = session.get(PayrollPeriod, period_id)
    assert float(period.minimum_wage_ves or 0) == 130.0
    snapshot = json.loads(period.rule_snapshot_json)
    assert snapshot["version"] == "ve-2026-reference"
    assert snapshot["source_values"]["MIN_WAGE_VES"] == "130.000000"

    items = session.exec(select(PayrollItem).where(PayrollItem.period_id == period_id)).all()
    assert len(items) == 3


def test_parameter_api_create_and_activate_new_version(client, session):
    seed_reference_parameters(session, activate=True)
    response = client.get("/api/payroll/parameters")
    assert response.status_code == 200
    assert len(response.json()) == 18

    response = client.post(
        "/api/payroll/parameters",
        json={
            "code": "MIN_WAGE_VES",
            "name": "Salario mínimo 2027",
            "category": "MIN_WAGE",
            "value": 200,
            "unit": "VES",
            "effective_from": "2027-01-01",
            "version": "2027.1",
            "status": "DRAFT",
        },
    )
    assert response.status_code == 200, response.text
    new_id = response.json()["id"]

    response = client.post(f"/api/payroll/parameters/{new_id}/activate")
    assert response.status_code == 200, response.text

    old = session.exec(
        select(PayrollParameter).where(
            PayrollParameter.code == "MIN_WAGE_VES",
            PayrollParameter.version == "ve-2026-reference",
        )
    ).one()
    assert old.effective_to == "2026-12-31"
    assert active_parameter_values(session, "2027-01-01")["MIN_WAGE_VES"] == 200


def test_ve_legal_period_writes_components_and_dual_net(client, session):
    seed_reference_parameters(session, activate=True)
    seed_demo_employees(session, count=3)
    employee_ids = [employee.id for employee in session.exec(select(Employee)).all()]

    response = client.post(
        "/api/payroll/periods",
        json={
            "period_start": "2026-11-01",
            "period_end": "2026-11-21",
            "employee_ids": employee_ids,
            "bcv_rate": 100,
        },
    )
    assert response.status_code == 200, response.text
    period = session.get(PayrollPeriod, response.json()["id"])
    assert period.calculation_mode == "VE_LEGAL"

    data = client.get(f"/api/payroll/periods/{period.id}").json()
    items = data["items"]
    assert len(items) == 3
    minimum = next(item for item in items if item["employee_code"] == "DEMO-001")
    assert minimum["currency"] == "VES"
    assert minimum["net_ves"] == 86.04
    assert minimum["net_usd"] == 0
    assert minimum["ivss_weeks"] == 3
    assert minimum["normal_base_ves"] == 91.0
    assert any(component["code"] == "SALARIO_BASE" for component in minimum["components"])
    assert any(detail["concept_code"] == "PENSION_PAT" for detail in minimum["details"])
    assert len(minimum["details"]) == 8

    with_cestaticket = next(item for item in items if item["employee_code"] == "DEMO-003")
    assert with_cestaticket["net_usd"] == 28.0
    cesta = next(component for component in with_cestaticket["components"] if component["code"] == "CESTATICKET")
    assert cesta["amount_usd"] == 28.0
    assert cesta["is_salary"] is False
    assert cesta["affects_pension"] is True
    assert cesta["affects_ivss"] is False

    blocked = client.put(
        f"/api/payroll/periods/{period.id}/items",
        json={"items": [{"id": items[0]["id"], "base_salary": 999, "currency": "VES"}]},
    )
    assert blocked.status_code == 400
    assert "LOTTT" in blocked.json()["detail"]


def test_profile_api_persists_monthly_legal_fields_and_version(client, session):
    seed_demo_employees(session, count=3)
    employee = session.exec(select(Employee).where(Employee.employee_code == "DEMO-003")).one()

    response = client.put(
        f"/api/payroll/profiles/{employee.id}",
        json={
            "salary_mode": "MONTHLY",
            "salary_type": "MONTHLY",
            "currency": "VES",
            "pay_frequency": "MONTHLY",
            "monthly_base_ves": 8000,
            "monthly_base_usd": 50,
            "cestaticket_usd": 40,
            "foreign_bonus_usd": 25,
            "bonus_is_salarial": False,
            "utilidades_days": 30,
            "vacation_days": 15,
            "vacation_bonus_days": 15,
            "effective_from": "2026-01-01",
            "is_active": True,
        },
    )
    assert response.status_code == 200, response.text
    data = response.json()
    assert data["salary_mode"] == "MONTHLY"
    assert data["monthly_base_ves"] == 8000
    assert data["monthly_base_usd"] == 50
    assert data["cestaticket_usd"] == 40
    assert data["foreign_bonus_usd"] == 25

    profile = session.exec(select(PayrollProfile).where(PayrollProfile.employee_id == employee.id)).one()
    assert profile.salary_mode == "MONTHLY"
    assert float(profile.monthly_base_ves) == 8000
    version = session.exec(
        select(PayrollProfileVersion).where(
            PayrollProfileVersion.employee_id == employee.id,
            PayrollProfileVersion.effective_from == "2026-01-01",
        )
    ).one()
    assert float(version.monthly_base_ves) == 8000
    assert float(version.cestaticket_usd) == 40


def test_ve_approval_posts_cost_from_employer_cost_ves(client, session):
    seed_reference_parameters(session, activate=True)
    seed_demo_employees(session, count=3)
    employee = session.exec(select(Employee).where(Employee.employee_code == "DEMO-003")).one()

    response = client.post(
        "/api/payroll/periods",
        json={
            "period_start": "2026-11-01",
            "period_end": "2026-11-21",
            "employee_ids": [employee.id],
            "bcv_rate": 100,
        },
    )
    assert response.status_code == 200, response.text
    period_id = response.json()["id"]
    item = client.get(f"/api/payroll/periods/{period_id}").json()["items"][0]
    assert item["net_usd"] == 28.0
    assert float(item["employer_cost_ves"]) > 7000

    approved = client.put(f"/api/payroll/periods/{period_id}", json={"status": "APPROVED"})
    assert approved.status_code == 200, approved.text
    cost = session.exec(select(PayrollCost).where(PayrollCost.period_id == period_id)).one()
    assert cost.status == "POSTED"
    assert cost.total_cost_ves == pytest.approx(float(item["employer_cost_ves"]), abs=0.01)
    assert cost.net_payable_usd > 28.0


def test_period_creation_rolls_back_period_and_items_on_engine_error(client, session, monkeypatch):
    seed_reference_parameters(session, activate=True)
    seed_demo_employees(session, count=1)
    employee = session.exec(select(Employee).where(Employee.employee_code == "DEMO-001")).one()
    before_periods = len(session.exec(select(PayrollPeriod)).all())
    before_items = len(session.exec(select(PayrollItem)).all())

    def boom(*args, **kwargs):
        raise ValueError("Tasa BCV requerida")

    # 期间创建已拆到 payroll_periods 子路由，补丁要打在真正调用它的模块上。
    monkeypatch.setattr("app.routers.payroll_periods.apply_ve_calculation", boom)
    response = client.post(
        "/api/payroll/periods",
        json={
            "period_start": "2026-11-01",
            "period_end": "2026-11-21",
            "employee_ids": [employee.id],
            "bcv_rate": 100,
        },
    )
    assert response.status_code == 400
    assert "Tasa BCV" in response.json()["detail"]
    session.expire_all()
    assert len(session.exec(select(PayrollPeriod)).all()) == before_periods
    assert len(session.exec(select(PayrollItem)).all()) == before_items


def test_ve_dual_currency_payment_settles_ves_and_usd_separately(client, session):
    seed_reference_parameters(session, activate=True)
    seed_demo_employees(session, count=3)
    employee = session.exec(select(Employee).where(Employee.employee_code == "DEMO-003")).one()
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
    period_id = created.json()["id"]
    approved = client.put(f"/api/payroll/periods/{period_id}", json={"status": "APPROVED"})
    assert approved.status_code == 200, approved.text
    item = client.get(f"/api/payroll/periods/{period_id}").json()["items"][0]
    net_ves = float(item["net_ves"])
    net_usd = float(item["net_usd"])
    assert net_ves > 0 and net_usd == 28.0

    pay_ves = client.post(
        f"/api/payroll/periods/{period_id}/items/{item['id']}/payment",
        json={"currency": "VES", "amount": net_ves, "payment_method": "TRANSFER"},
    )
    assert pay_ves.status_code == 200, pay_ves.text
    assert pay_ves.json()["item"]["payment_status"] == "PARTIAL"
    assert pay_ves.json()["item"]["paid_ves"] == net_ves
    assert pay_ves.json()["item"]["paid_usd"] == 0

    over_usd = client.post(
        f"/api/payroll/periods/{period_id}/items/{item['id']}/payment",
        json={"currency": "USD", "amount": 40, "payment_method": "TRANSFER"},
    )
    assert over_usd.status_code == 400
    assert "USD" in over_usd.json()["detail"]

    pay_usd = client.post(
        f"/api/payroll/periods/{period_id}/items/{item['id']}/payment",
        json={"currency": "USD", "amount": net_usd, "payment_method": "TRANSFER"},
    )
    assert pay_usd.status_code == 200, pay_usd.text
    data = pay_usd.json()
    assert data["item"]["payment_status"] == "PAID"
    assert data["item"]["paid_usd"] == net_usd
    assert data["period"]["status"] == "PAID"
    assert data["period"]["total_paid_ves"] == net_ves
    assert data["period"]["total_paid_usd"] == net_usd
