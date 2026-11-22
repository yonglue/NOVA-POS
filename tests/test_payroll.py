"""Nómina：期间快照、明细更新、状态流转、工资单 PDF 与权限边界。"""
from sqlalchemy import func
from sqlmodel import select

from app.deps import Actor, get_current_actor
from app.models import Expense, PayrollItem, StaffUser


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


def test_create_period_snapshots_staff(client, session):
    _seed_staff(session)
    client.app.dependency_overrides[get_current_actor] = lambda: _actor(
        ["payroll:view", "payroll:manage", "users:manage"]
    )

    response = client.post(
        "/api/payroll/periods",
        json={"period_start": "2026-11-01", "period_end": "2026-11-15"},
    )

    assert response.status_code == 200, response.text
    period = response.json()
    assert period["status"] == "DRAFT"
    assert period["items_count"] == 2

    detail = client.get(f"/api/payroll/periods/{period['id']}").json()
    assert [row["staff_username"] for row in detail["items"]] == ["ana", "luis"]
    assert all(row["base_salary"] == 0 and row["net_salary"] == 0 for row in detail["items"])


def test_rejects_overlapping_period(client, session):
    _seed_staff(session, ("ana",))
    client.app.dependency_overrides[get_current_actor] = lambda: _actor(
        ["payroll:view", "payroll:manage"]
    )
    payload = {"period_start": "2026-11-01", "period_end": "2026-11-15"}

    assert client.post("/api/payroll/periods", json=payload).status_code == 200
    response = client.post("/api/payroll/periods", json=payload)

    assert response.status_code == 400
    assert "solapa" in response.json()["detail"].lower()


def test_update_items_computes_net_and_is_atomic(client, session):
    _seed_staff(session, ("ana",))
    client.app.dependency_overrides[get_current_actor] = lambda: _actor(
        ["payroll:view", "payroll:manage"]
    )
    period = client.post(
        "/api/payroll/periods",
        json={"period_start": "2026-11-01", "period_end": "2026-11-15"},
    ).json()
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


def test_rejects_negative_amounts(client, session):
    _seed_staff(session, ("ana",))
    client.app.dependency_overrides[get_current_actor] = lambda: _actor(
        ["payroll:view", "payroll:manage"]
    )
    period = client.post(
        "/api/payroll/periods",
        json={"period_start": "2026-11-01", "period_end": "2026-11-15"},
    ).json()
    item = client.get(f"/api/payroll/periods/{period['id']}").json()["items"][0]

    response = client.put(
        f"/api/payroll/periods/{period['id']}/items",
        json={"items": [{"id": item["id"], "base_salary": -1}]},
    )

    assert response.status_code == 400


def test_status_flow_and_paid_period_is_read_only(client, session):
    _seed_staff(session, ("ana",))
    client.app.dependency_overrides[get_current_actor] = lambda: _actor(
        ["payroll:view", "payroll:manage"]
    )
    period = client.post(
        "/api/payroll/periods",
        json={"period_start": "2026-11-01", "period_end": "2026-11-15"},
    ).json()
    url = f"/api/payroll/periods/{period['id']}"

    assert client.put(url, json={"status": "PAID"}).status_code == 400
    assert client.put(url, json={"status": "APPROVED"}).json()["status"] == "APPROVED"
    assert client.put(url, json={"status": "PAID"}).json()["status"] == "PAID"

    item = client.get(url).json()["items"][0]
    blocked = client.put(
        f"{url}/items",
        json={"items": [{"id": item["id"], "base_salary": 10}]},
    )
    assert blocked.status_code == 400


def test_pdf_export_returns_pdf_and_does_not_touch_expenses(client, session):
    _seed_staff(session, ("ana",))
    client.app.dependency_overrides[get_current_actor] = lambda: _actor(
        ["payroll:view", "payroll:manage"]
    )
    period = client.post(
        "/api/payroll/periods",
        json={"period_start": "2026-11-01", "period_end": "2026-11-15"},
    ).json()
    item = client.get(f"/api/payroll/periods/{period['id']}").json()["items"][0]
    client.put(
        f"/api/payroll/periods/{period['id']}/items",
        json={"items": [{"id": item["id"], "base_salary": 50, "bonus": 5}]},
    )

    response = client.get(f"/api/payroll/periods/{period['id']}/pdf")

    assert response.status_code == 200
    assert response.headers["content-type"] == "application/pdf"
    assert response.content.startswith(b"%PDF")
    assert session.exec(select(func.count(Expense.id))).one() == 0


def test_view_permission_cannot_create_period(client, session):
    client.app.dependency_overrides[get_current_actor] = lambda: _actor(["payroll:view"])

    response = client.post(
        "/api/payroll/periods",
        json={"period_start": "2026-11-01", "period_end": "2026-11-15"},
    )

    assert response.status_code == 403


def test_profiles_are_serialized_with_staff_permissions(client, session):
    _seed_staff(session, ("ana",))
    client.app.dependency_overrides[get_current_actor] = lambda: _actor(["users:manage"])
    staff_id = session.exec(
        select(StaffUser.id).where(StaffUser.username == "ana")
    ).one()

    response = client.put(
        f"/api/staff/{staff_id}",
        json={"phone": "0414-1234567", "position": "Cajero", "notes": "  "},
    )

    assert response.status_code == 200, response.text
    row = next(r for r in client.get("/api/staff").json() if r["id"] == staff_id)
    assert row["phone"] == "0414-1234567"
    assert row["position"] == "Cajero"
    assert row["notes"] is None
    assert row["full_name"] == "Ana"