"""Nómina：薪资档案、期间快照、审批治理、逐人付款、工资单 PDF 与权限边界。"""
from sqlalchemy import func
from sqlmodel import select

from app.deps import Actor, get_current_actor
from app.models import Expense, PayrollItem, PayrollPeriod, StaffUser


def _actor(permissions):
    return Actor(username="nomina_admin", role="manager", permissions=permissions)


def _seed_staff(session, usernames=("ana", "luis")):
    for username in usernames:
        session.add(
            StaffUser(
                username=username,
                password_hash="x",
                role="staff",
                full_name=username.title(),
            )
        )
    session.commit()


def _staff_id(session, username):
    return session.exec(
        select(StaffUser.id).where(StaffUser.username == username)
    ).one()


def _configure(client, staff_id, **overrides):
    payload = {
        "salary_type": "MONTHLY",
        "base_salary": 100,
        "currency": "USD",
        "pay_frequency": "MONTHLY",
        "payment_method": "Transferencia",
        "is_active": True,
    }
    payload.update(overrides)
    return client.put(f"/api/payroll/profiles/{staff_id}", json=payload)


def _use(perms):
    from app.main import app

    app.dependency_overrides[get_current_actor] = lambda: _actor(perms)


def _create_period(client, start="2026-11-01", end="2026-11-15"):
    return client.post(
        "/api/payroll/periods",
        json={"period_start": start, "period_end": end},
    )


def test_profile_upsert_and_period_snapshots_salary(client, session):
    _seed_staff(session)
    _use(["payroll:view", "payroll:manage"])

    ana = _staff_id(session, "ana")
    luis = _staff_id(session, "luis")
    assert _configure(client, ana, base_salary=120, payment_method="Transferencia").status_code == 200
    assert _configure(
        client,
        luis,
        base_salary=240,
        currency="VES",
        pay_frequency="BIWEEKLY",
        payment_method="Efectivo",
    ).status_code == 200

    profiles = client.get("/api/payroll/profiles").json()
    assert [row["staff_username"] for row in profiles] == ["ana", "luis"]
    assert all(row["configured"] and row["is_active"] for row in profiles)

    response = _create_period(client)
    assert response.status_code == 200, response.text
    period = response.json()
    assert period["status"] == "DRAFT"
    assert period["created_by"] == "nomina_admin"
    assert period["items_count"] == 2
    assert period["total_net_usd"] == 120
    assert period["total_net_ves"] == 240

    detail = client.get(f"/api/payroll/periods/{period['id']}").json()
    rows = {row["staff_username"]: row for row in detail["items"]}
    assert rows["ana"]["base_salary"] == 120
    assert rows["ana"]["net_salary"] == 120
    assert rows["ana"]["salary_profile_id"] is not None
    assert rows["ana"]["profile_base_salary"] == 120
    assert rows["ana"]["snapshot_at"]
    assert rows["luis"]["currency"] == "VES"
    assert rows["luis"]["net_salary"] == 240
    assert rows["luis"]["payment_status"] == "UNPAID"


def test_period_only_snapshots_active_and_effective_profiles(client, session):
    _seed_staff(session)
    _use(["payroll:view", "payroll:manage"])
    ana = _staff_id(session, "ana")
    luis = _staff_id(session, "luis")
    _configure(client, ana, effective_to="2026-11-30")
    _configure(client, luis, is_active=False)

    period = _create_period(client).json()
    detail = client.get(f"/api/payroll/periods/{period['id']}").json()
    assert [row["staff_username"] for row in detail["items"]] == ["ana"]

    other = _create_period(client, "2026-12-01", "2026-12-15")
    assert other.status_code == 400
    assert "perfiles" in other.json()["detail"].lower()


def test_create_period_can_select_employees_and_exposes_eligibility(client, session):
    _seed_staff(session)
    _use(["payroll:view", "payroll:manage"])
    ana = _staff_id(session, "ana")
    luis = _staff_id(session, "luis")
    _configure(client, ana, base_salary=150)
    _configure(client, luis, base_salary=200)

    profiles = client.get(
        "/api/payroll/profiles?period_start=2026-11-01&period_end=2026-11-15"
    ).json()
    assert {row["staff_username"]: row["eligible"] for row in profiles} == {
        "ana": True,
        "luis": True,
    }

    response = client.post(
        "/api/payroll/periods",
        json={
            "period_start": "2026-11-01",
            "period_end": "2026-11-15",
            "staff_ids": [ana],
        },
    )
    assert response.status_code == 200, response.text
    period = response.json()
    assert period["items_count"] == 1
    detail = client.get(f"/api/payroll/periods/{period['id']}").json()
    assert [row["staff_username"] for row in detail["items"]] == ["ana"]

    empty = client.post(
        "/api/payroll/periods",
        json={
            "period_start": "2026-12-01",
            "period_end": "2026-12-15",
            "staff_ids": [],
        },
    )
    assert empty.status_code == 400
    assert "al menos" in empty.json()["detail"].lower()

    invalid = client.post(
        "/api/payroll/periods",
        json={
            "period_start": "2026-12-01",
            "period_end": "2026-12-15",
            "staff_ids": [999999],
        },
    )
    assert invalid.status_code == 400
    assert "perfil" in invalid.json()["detail"].lower()


def test_period_without_applicable_profiles_is_rejected(client, session):
    _seed_staff(session)
    _use(["payroll:view", "payroll:manage"])
    ana = _staff_id(session, "ana")
    _configure(client, ana, effective_from="2027-01-01")

    response = _create_period(client)
    assert response.status_code == 400
    assert "perfiles" in response.json()["detail"].lower()


def test_rejects_overlapping_period(client, session):
    _seed_staff(session, ("ana",))
    _use(["payroll:view", "payroll:manage"])
    _configure(client, _staff_id(session, "ana"))

    assert _create_period(client).status_code == 200
    response = _create_period(client)
    assert response.status_code == 400
    assert "solapa" in response.json()["detail"].lower()


def test_update_items_computes_net_and_is_atomic_in_draft(client, session):
    _seed_staff(session, ("ana",))
    _use(["payroll:view", "payroll:manage"])
    _configure(client, _staff_id(session, "ana"), base_salary=100)
    period = _create_period(client).json()
    item = client.get(f"/api/payroll/periods/{period['id']}").json()["items"][0]

    response = client.put(
        f"/api/payroll/periods/{period['id']}/items",
        json={
            "items": [
                {
                    "id": item["id"],
                    "base_salary": 120,
                    "bonus": 30,
                    "deductions": 15.5,
                    "currency": "USD",
                    "payment_method": "Transferencia",
                }
            ]
        },
    )
    assert response.status_code == 200, response.text
    assert response.json()["total_net"] == 134.5

    updated = session.get(PayrollItem, item["id"])
    assert updated.net_salary == 134.5
    assert updated.payment_method == "Transferencia"

    negative = client.put(
        f"/api/payroll/periods/{period['id']}/items",
        json={"items": [{"id": item["id"], "base_salary": -1}]},
    )
    assert negative.status_code == 400


def test_approval_locks_items_and_reopen_requires_reason(client, session):
    _seed_staff(session, ("ana",))
    _use(["payroll:view", "payroll:manage", "payroll:approve"])
    _configure(client, _staff_id(session, "ana"))
    period = _create_period(client).json()
    url = f"/api/payroll/periods/{period['id']}"
    item = client.get(url).json()["items"][0]

    assert client.put(url, json={"status": "PAID"}).status_code == 400
    approved = client.put(url, json={"status": "APPROVED"})
    assert approved.status_code == 200
    assert approved.json()["status"] == "APPROVED"
    assert approved.json()["approved_by"] == "nomina_admin"

    blocked = client.put(
        f"{url}/items",
        json={"items": [{"id": item["id"], "base_salary": 10}]},
    )
    assert blocked.status_code == 400
    assert "borrador" in blocked.json()["detail"].lower()

    no_reason = client.put(url, json={"status": "DRAFT"})
    assert no_reason.status_code == 400
    assert "motivo" in no_reason.json()["detail"].lower()

    reopened = client.put(url, json={"status": "DRAFT", "reason": "Ajuste de comisión"})
    assert reopened.status_code == 200
    assert reopened.json()["status"] == "DRAFT"
    assert reopened.json()["reopen_count"] == 1
    assert reopened.json()["reopen_reason"] == "Ajuste de comisión"
    assert reopened.json()["approved_by"] is None


def test_per_employee_payment_closes_period_only_when_all_paid(client, session):
    _seed_staff(session, ("ana", "luis"))
    _use(["payroll:view", "payroll:manage", "payroll:approve", "payroll:pay"])
    _configure(client, _staff_id(session, "ana"), base_salary=100)
    _configure(client, _staff_id(session, "luis"), base_salary=200)

    period = _create_period(client).json()
    url = f"/api/payroll/periods/{period['id']}"
    assert client.put(url, json={"status": "APPROVED"}).status_code == 200
    items = client.get(url).json()["items"]
    ana = next(row for row in items if row["staff_username"] == "ana")
    luis = next(row for row in items if row["staff_username"] == "luis")

    first = client.post(
        f"{url}/items/{ana['id']}/payment",
        json={"reference": "TRF-001"},
    )
    assert first.status_code == 200, first.text
    assert first.json()["period"]["status"] == "APPROVED"
    assert first.json()["period"]["paid_count"] == 1
    assert first.json()["item"]["payment_status"] == "PAID"
    assert first.json()["item"]["paid_amount"] == 100
    assert first.json()["item"]["paid_by"] == "nomina_admin"

    blocked_reopen = client.put(url, json={"status": "DRAFT", "reason": "Error"})
    assert blocked_reopen.status_code == 400
    assert "pagos" in blocked_reopen.json()["detail"].lower()

    last = client.post(
        f"{url}/items/{luis['id']}/payment",
        json={"reference": "TRF-002"},
    )
    assert last.status_code == 200
    assert last.json()["period"]["status"] == "PAID"
    assert last.json()["period"]["paid_count"] == 2
    assert last.json()["period"]["paid_at"]

    locked = client.put(
        f"{url}/items",
        json={"items": [{"id": ana["id"], "base_salary": 1}]},
    )
    assert locked.status_code == 400


def test_view_and_manage_permissions_are_separated(client, session):
    _seed_staff(session, ("ana",))
    _configure(client, _staff_id(session, "ana"))

    _use(["payroll:view"])
    assert _create_period(client).status_code == 403
    assert client.put(
        f"/api/payroll/profiles/{_staff_id(session, 'ana')}",
        json={"base_salary": 1},
    ).status_code == 403

    _use(["payroll:approve"])
    period = _create_period(client)
    assert period.status_code == 403

    _use(["payroll:view", "payroll:manage"])
    period_id = _create_period(client).json()["id"]
    assert client.put(
        f"/api/payroll/periods/{period_id}",
        json={"status": "APPROVED"},
    ).status_code == 403


def test_pdf_export_returns_pdf_and_does_not_touch_expenses(client, session):
    _seed_staff(session, ("ana",))
    _use(["payroll:view", "payroll:manage", "payroll:approve", "payroll:pay"])
    _configure(client, _staff_id(session, "ana"), base_salary=50)
    period = _create_period(client).json()
    url = f"/api/payroll/periods/{period['id']}"
    client.put(url, json={"status": "APPROVED"})
    item = client.get(url).json()["items"][0]
    client.post(f"{url}/items/{item['id']}/payment", json={"reference": "CASH-1"})

    response = client.get(f"{url}/pdf")

    assert response.status_code == 200
    assert response.headers["content-type"] == "application/pdf"
    assert response.content.startswith(b"%PDF")
    assert session.exec(select(func.count(Expense.id))).one() == 0
    period_row = session.get(PayrollPeriod, period["id"])
    assert period_row.status == "PAID"
