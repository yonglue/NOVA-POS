"""工资期逐人付款：流水反转、余额重算、期间回退与班次口径。"""
from datetime import datetime, timedelta

from sqlmodel import select

from app.deps import Actor, get_current_actor
from app.models import Employee, PayrollPayment, StaffUser, _VENEZUELA_TZ


def _use(perms):
    from app.main import app

    app.dependency_overrides[get_current_actor] = lambda: Actor(
        username="nomina_admin", role="manager", permissions=perms
    )


def _seed_staff(session, username="ana"):
    session.add(StaffUser(username=username, password_hash="x", role="staff", full_name=username.title()))
    session.commit()
    return session.exec(select(StaffUser.id).where(StaffUser.username == username)).one()


def _legacy_period(client, session, method="Transferencia"):
    staff_id = _seed_staff(session)
    from app.main import app

    app.dependency_overrides[get_current_actor] = lambda: Actor(
        username="nomina_admin",
        role="manager",
        permissions=["payroll:view", "payroll:manage", "payroll:approve", "payroll:pay"],
    )
    resp = client.put(
        f"/api/payroll/profiles/{staff_id}",
        json={
            "salary_type": "MONTHLY",
            "base_salary": 100,
            "currency": "USD",
            "pay_frequency": "MONTHLY",
            "payment_method": method,
            "is_active": True,
        },
    )
    assert resp.status_code == 200, resp.text
    period = client.post(
        "/api/payroll/periods",
        json={"period_start": "2026-11-01", "period_end": "2026-11-15"},
    )
    assert period.status_code == 200, period.text
    pid = period.json()["id"]
    assert client.put(f"/api/payroll/periods/{pid}", json={"status": "APPROVED"}).status_code == 200
    return pid, client.get(f"/api/payroll/periods/{pid}").json()["items"][0]


def test_reverse_partial_and_full_legacy_payment_restores_item_and_period(client, session):
    pid, item = _legacy_period(client, session)
    url = f"/api/payroll/periods/{pid}/items/{item['id']}"

    first = client.post(f"{url}/payment", json={"amount": 40, "reference": "TRF-40"})
    assert first.status_code == 200, first.text
    payment_id = first.json()["item"]["payments"][0]["id"]
    last = client.post(f"{url}/payment", json={"amount": 60, "reference": "TRF-60"})
    assert last.status_code == 200
    assert last.json()["period"]["status"] == "PAID"

    reversed_ = client.post(
        f"{url}/payments/{payment_id}/reverse",
        json={"reason": "Transferencia rechazada"},
    )
    assert reversed_.status_code == 200, reversed_.text
    body = reversed_.json()
    assert body["payment"]["status"] == "REVERSED"
    assert body["payment"]["reversal_reason"] == "Transferencia rechazada"
    assert body["item"]["paid_amount"] == 60
    assert body["item"]["payment_status"] == "PARTIAL"
    assert body["period"]["status"] == "APPROVED"
    assert body["period"]["paid_count"] == 0

    again = client.post(f"{url}/payments/{payment_id}/reverse", json={"reason": "Repetir"})
    assert again.status_code == 400

    rest = client.post(f"{url}/payment", json={"amount": 40, "reference": "TRF-80"})
    assert rest.status_code == 200
    assert rest.json()["period"]["status"] == "PAID"
    assert rest.json()["item"]["payment_status"] == "PAID"


def test_reverse_cash_payment_exits_shift_summary(client, session):
    pid, item = _legacy_period(client, session, method="Efectivo")
    _use([
        "payroll:view",
        "payroll:manage",
        "payroll:approve",
        "payroll:pay",
        "pos:checkout",
        "shift:operate",
    ])
    shift = client.post("/api/pos/shifts/open", json={"opening_float_usd": 0})
    assert shift.status_code == 200, shift.text
    shift_id = shift.json()["shift"]["id"]

    paid = client.post(
        f"/api/payroll/periods/{pid}/items/{item['id']}/payment",
        json={"payment_method": "Efectivo", "reference": "CAJA-REV"},
    )
    assert paid.status_code == 200, paid.text
    payment_id = paid.json()["item"]["payments"][0]["id"]

    from app.services.shift_summary import compute_period_summary

    now = datetime.now(_VENEZUELA_TZ).replace(tzinfo=None)
    before = compute_period_summary(
        session,
        start_ve=now - timedelta(minutes=5),
        end_ve=now + timedelta(minutes=5),
        fallback_rate=10.0,
        expense_window="created_at",
        shift_id=shift_id,
    )
    assert before["summary"]["total_payroll_usd"] == 100.0

    reversed_ = client.post(
        f"/api/payroll/periods/{pid}/items/{item['id']}/payments/{payment_id}/reverse",
        json={"reason": "Efectivo devuelto"},
    )
    assert reversed_.status_code == 200, reversed_.text
    assert reversed_.json()["item"]["payment_status"] == "UNPAID"

    session.expire_all()
    after = compute_period_summary(
        session,
        start_ve=now - timedelta(minutes=5),
        end_ve=now + timedelta(minutes=5),
        fallback_rate=10.0,
        expense_window="created_at",
        shift_id=shift_id,
    )
    assert after["summary"]["total_payroll_usd"] == 0.0
    assert after["expected_cash_drawer"]["cashUsd"] == 0.0


def test_reverse_ve_usd_payment_recomputes_dual_currency(client, session):
    from app.services.payroll_seed import seed_demo_employees, seed_reference_parameters

    seed_reference_parameters(session, activate=True)
    seed_demo_employees(session, count=10)
    employee = session.exec(select(Employee).where(Employee.employee_code == "DEMO-009")).one()
    period = client.post(
        "/api/payroll/periods",
        json={
            "period_start": "2026-11-01",
            "period_end": "2026-11-21",
            "employee_ids": [employee.id],
            "bcv_rate": 100,
        },
    )
    assert period.status_code == 200, period.text
    pid = period.json()["id"]
    assert client.put(f"/api/payroll/periods/{pid}", json={"status": "APPROVED"}).status_code == 200
    item = client.get(f"/api/payroll/periods/{pid}").json()["items"][0]

    ves = client.post(f"/api/payroll/periods/{pid}/items/{item['id']}/payment", json={"currency": "VES", "payment_method": "TRANSFER"})
    assert ves.status_code == 200, ves.text
    usd = client.post(f"/api/payroll/periods/{pid}/items/{item['id']}/payment", json={"currency": "USD", "payment_method": "TRANSFER"})
    assert usd.status_code == 200, usd.text
    assert usd.json()["period"]["status"] == "PAID"
    assert usd.json()["item"]["payment_status"] == "PAID"
    assert usd.json()["item"]["paid_usd"] > 0
    usd_payment_id = usd.json()["item"]["payments"][-1]["id"]

    reversed_ = client.post(
        f"/api/payroll/periods/{pid}/items/{item['id']}/payments/{usd_payment_id}/reverse",
        json={"reason": "Zelle devuelto"},
    )
    assert reversed_.status_code == 200, reversed_.text
    body = reversed_.json()
    assert body["item"]["paid_usd"] == 0
    assert body["item"]["paid_ves"] > 0
    assert body["item"]["payment_status"] == "PARTIAL"
    assert body["period"]["status"] == "APPROVED"
    assert body["period"]["total_paid_usd"] == 0

    session.expire_all()
    payment = session.get(PayrollPayment, usd_payment_id)
    assert payment.status == "REVERSED"
    assert payment.reversed_by
