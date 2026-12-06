"""第 4 批数据层：开支作废、审计前后值、订单分页、权限范围。

这一批的共同点：都不是界面问题，而是「账怎么算、谁能看见」的地基。
"""

from datetime import datetime, timedelta, timezone

import pytest
from sqlmodel import select

from app.deps import Actor, get_current_actor
from app.main import app
from app.models import (
    AuditLog,
    CashRegisterSession,
    Client,
    Expense,
    Order,
    StaffUser,
)


def _now():
    return datetime.now(timezone.utc).replace(tzinfo=None)


def _as(client, actor: Actor):
    """把后续请求切成指定身份。"""
    app.dependency_overrides[get_current_actor] = lambda: actor
    return client


def _mk_order(session, operator: str, order_no: str) -> Order:
    order = Order(
        order_no=order_no,
        client_name="Consumidor final",
        total_usd=10.0,
        total_bs=0.0,
        bcv_rate=0.0,
        payment_method="Cash_USD",
        base_amount_usd=10.0,
        tax_amount_usd=0.0,
        operator=operator,
        status="COMPLETED",
        created_at=_now(),
    )
    session.add(order)
    session.commit()
    session.refresh(order)
    return order


def _mk_shift(session, operator: str) -> CashRegisterSession:
    shift = CashRegisterSession(
        operator=operator,
        opened_by=operator,
        opening_float_usd=0.0,
        opening_float_bs=0.0,
        opened_at=_now(),
        status="OPEN",
        terminal_id="",
    )
    session.add(shift)
    session.commit()
    session.refresh(shift)
    return shift


# ───────────────────────── 开支作废 ─────────────────────────


def test_expense_void_hides_from_list_but_keeps_record(client, session):
    created = client.post(
        "/api/expenses",
        json={"category": "Alquiler", "amount": 120.0, "description": "Alquiler"},
    ).json()["data"]
    expense_id = created["id"]

    response = client.post(
        f"/api/expenses/{expense_id}/void",
        json={"reason": "Cargado dos veces"},
    )
    assert response.status_code == 200, response.text
    payload = response.json()
    assert payload["data"]["voided_by"] == "test_bot"
    assert payload["data"]["void_reason"] == "Cargado dos veces"

    # 默认列表：看不到
    ids = [row["id"] for row in client.get("/api/expenses").json()]
    assert expense_id not in ids

    # 显式要求：能看到，而且记录还在（不是物理删除）
    with_voided = client.get("/api/expenses?include_voided=true").json()
    assert expense_id in [row["id"] for row in with_voided]
    assert session.get(Expense, expense_id) is not None


def test_expense_void_twice_is_conflict(client):
    expense_id = client.post(
        "/api/expenses",
        json={"category": "Varios", "amount": 5.0, "description": "x"},
    ).json()["data"]["id"]

    first = client.post(f"/api/expenses/{expense_id}/void", json={"reason": "error de carga"})
    assert first.status_code == 200
    second = client.post(f"/api/expenses/{expense_id}/void", json={"reason": "otra vez"})
    assert second.status_code == 409


def test_expense_void_writes_audit_snapshot(client, session):
    expense_id = client.post(
        "/api/expenses",
        json={"category": "Flete", "amount": 40.0, "description": "Flete"},
    ).json()["data"]["id"]

    client.post(f"/api/expenses/{expense_id}/void", json={"reason": "proveedor equivocado"})

    log = session.exec(
        select(AuditLog).where(AuditLog.action == "VOID_EXPENSE").order_by(AuditLog.id.desc())
    ).first()
    assert log is not None
    assert '"voided": true' in (log.after_json or "")
    assert "proveedor equivocado" in (log.after_json or "")


def test_expense_void_rolls_back_open_shift_cash(client, session):
    """挂在开班班次上的开支作废后，该班次汇总里的开支归零。"""
    shift = _mk_shift(session, "test_bot")

    created = client.post(
        "/api/expenses",
        json={
            "category": "Varios",
            "amount": 25.0,
            "description": "Caja chica",
            "pay_from_shift": True,
        },
    ).json()["data"]
    assert created["shift_id"] == shift.id

    before = client.get(f"/api/pos/shifts/{shift.id}/summary")
    assert before.status_code == 200, before.text
    expenses_before = float(before.json()["summary"]["summary"]["total_expenses_usd"])
    assert expenses_before == pytest.approx(25.0, abs=0.01)

    client.post(f"/api/expenses/{created['id']}/void", json={"reason": "monto incorrecto"})

    after = client.get(f"/api/pos/shifts/{shift.id}/summary")
    assert float(after.json()["summary"]["summary"]["total_expenses_usd"]) == pytest.approx(0.0, abs=0.01)


# ───────────────────────── 审计前后值 ─────────────────────────


def test_client_update_audit_records_only_changed_fields(client, session):
    created = client.post(
        "/api/clients",
        json={"name": "Cliente Auditoría", "phone": "+584120000001"},
    )
    assert created.status_code == 200, created.text
    client_id = created.json()["id"]

    body = created.json().copy()
    body["phone"] = "+584120000099"
    updated = client.put(f"/api/clients/{client_id}", json=body)
    assert updated.status_code == 200, updated.text

    log = session.exec(
        select(AuditLog).where(AuditLog.action == "UPDATE_CLIENT").order_by(AuditLog.id.desc())
    ).first()
    assert log is not None
    before = log.before_json or ""
    after = log.after_json or ""
    assert "+584120000001" in before
    assert "+584120000099" in after
    # 没改的字段不该进审计：审计表不是整行快照
    assert '"name"' not in before


def test_staff_update_audit_records_permission_diff(client, session):
    staff = StaffUser(
        username="cajero_audit",
        password_hash="x",
        role="cashier",
        permissions_json='["pos:access"]',
    )
    session.add(staff)
    session.commit()
    session.refresh(staff)

    response = client.put(
        f"/api/staff/{staff.id}",
        json={"role": "cashier", "permissions": ["pos:access", "pos:refund"]},
    )
    assert response.status_code == 200, response.text

    log = session.exec(
        select(AuditLog).where(AuditLog.action == "UPDATE_STAFF").order_by(AuditLog.id.desc())
    ).first()
    assert log is not None
    assert "pos:refund" in (log.after_json or "")
    assert "pos:refund" not in (log.before_json or "")


# ───────────────────────── 订单分页 ─────────────────────────


def test_orders_offset_returns_next_page_and_total(client, session):
    for index in range(3):
        _mk_order(session, "test_bot", f"T-{index}")

    first = client.get("/api/pos/orders?limit=2&offset=0")
    assert first.status_code == 200, first.text
    assert first.headers.get("X-Total-Count") == "3"
    assert len(first.json()) == 2

    second = client.get("/api/pos/orders?limit=2&offset=2")
    assert second.status_code == 200
    assert second.headers.get("X-Total-Count") == "3"
    assert len(second.json()) == 1
    # 两页不重复
    assert {o["dbId"] for o in first.json()}.isdisjoint({o["dbId"] for o in second.json()})


# ───────────────────────── 权限范围 ─────────────────────────


def test_shift_list_scoped_to_own_for_cashier(client, session):
    mine = _mk_shift(session, "cashier_scope")
    other = _mk_shift(session, "otro_cajero")

    _as(client, Actor(username="cashier_scope", role="cashier", permissions=["shift:manage"]))
    rows = client.get("/api/pos/shifts").json()

    ids = [row["id"] for row in rows]
    assert mine.id in ids
    assert other.id not in ids


def test_shift_list_visible_to_report_role(client, session):
    mine = _mk_shift(session, "cashier_scope")
    other = _mk_shift(session, "otro_cajero")

    _as(client, Actor(username="gerente", role="manager", permissions=["shift:report"]))
    ids = [row["id"] for row in client.get("/api/pos/shifts").json()]
    assert mine.id in ids
    assert other.id in ids


def test_role_templates_endpoint_exposes_cost_preset(client):
    response = client.get("/api/staff/role-templates")
    assert response.status_code == 200, response.text
    templates = response.json()["data"]

    # 店长能看成本与利润；收银员不能（这正是两套预设的差别）
    assert "data:cost_view" in templates["manager"]
    assert "data:profit_view" in templates["manager"]
    assert "data:cost_view" not in templates["cashier"]
    # 收银员没有全店销售历史，因此数据范围落到 own
    assert "sales:history_all" not in templates["cashier"]


def test_role_templates_use_only_known_permissions():
    from app.models import ALL_PERMISSIONS
    from app.services.role_templates import assert_templates_use_known_permissions

    assert_templates_use_known_permissions(ALL_PERMISSIONS)
