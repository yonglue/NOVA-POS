"""第 3 层：数据范围（own / store / all）跨接口矩阵。

重点不是“能不能进页面”，而是同一个有权限的账号能不能看到别人的钱箱。
"""

from datetime import datetime

from fastapi.testclient import TestClient
from sqlmodel import Session

from app.deps import Actor, data_scope, get_current_actor
from app.main import app
from app.models import CashRegisterSession, _VENEZUELA_TZ


def _act_as(actor: Actor) -> None:
    app.dependency_overrides[get_current_actor] = lambda: actor


def _mk_shift(session: Session, operator: str) -> CashRegisterSession:
    shift = CashRegisterSession(
        operator=operator,
        opened_by=operator,
        opening_float_usd=10.0,
        opening_float_bs=0.0,
        opened_at=datetime.now(_VENEZUELA_TZ).strftime("%Y-%m-%d %H:%M:%S"),
        status="OPEN",
        terminal_id="",
    )
    session.add(shift)
    session.commit()
    session.refresh(shift)
    return shift


def test_data_scope_tiers_are_derived_from_role_and_store_permissions():
    assert data_scope(Actor("qa_staff", "staff", ["pos:access"])) == "own"
    assert data_scope(Actor("qa_cashier", "cashier", ["pos:access"])) == "own"
    assert data_scope(Actor("qa_manager", "manager", [])) == "store"
    assert data_scope(Actor("qa_accountant", "accountant", [])) == "store"
    assert data_scope(Actor("qa_admin", "admin", ["*"])) == "all"
    assert data_scope(Actor("qa_super", "super_admin", ["*"])) == "all"

    for permission in (
        "sales:history_all",
        "financial:view",
        "shift:report",
        "transactions:history",
        "data:profit_view",
        "users:manage",
    ):
        assert data_scope(Actor(f"qa_{permission}", "staff", [permission])) == "store"


def test_cashier_cannot_read_other_shift_through_detail_endpoints(
    client: TestClient, session: Session
):
    mine = _mk_shift(session, "cashier_scope")
    other = _mk_shift(session, "otro_cajero")
    _act_as(
        Actor(
            "cashier_scope",
            "cashier",
            ["pos:access", "pos:checkout", "shift:manage"],
        )
    )

    # 本人班次仍然可用。
    assert client.get(f"/api/pos/shifts/{mine.id}/summary").status_code == 200

    for path in (
        f"/api/pos/shifts/{other.id}/summary",
        f"/api/pos/shifts/{other.id}/flow",
        f"/api/pos/shifts/{other.id}/audit",
        f"/api/pos/shifts/{other.id}/flow.pdf",
        f"/api/pos/cash-close/summary.pdf?shift_id={other.id}",
    ):
        response = client.get(path)
        assert response.status_code == 403, f"{path}: {response.status_code} {response.text[:200]}"

    open_ids = [row["id"] for row in client.get("/api/pos/shifts/open").json()["shifts"]]
    assert mine.id in open_ids
    assert other.id not in open_ids


def test_manager_with_store_scope_can_read_other_shift_details(
    client: TestClient, session: Session
):
    mine = _mk_shift(session, "cashier_scope")
    other = _mk_shift(session, "otro_cajero")
    _act_as(
        Actor(
            "gerente",
            "manager",
            ["pos:access", "pos:checkout", "shift:report"],
        )
    )

    assert client.get(f"/api/pos/shifts/{other.id}/summary").status_code == 200
    assert client.get(f"/api/pos/shifts/{other.id}/flow").status_code == 200
    assert client.get(f"/api/pos/shifts/{other.id}/audit").status_code == 200

    open_ids = [row["id"] for row in client.get("/api/pos/shifts/open").json()["shifts"]]
    assert mine.id in open_ids
    assert other.id in open_ids


def test_cashier_cannot_use_store_scope_shift_admin_endpoints(
    client: TestClient, session: Session
):
    mine = _mk_shift(session, "cashier_scope")
    other = _mk_shift(session, "otro_cajero")
    _act_as(
        Actor(
            "cashier_scope",
            "cashier",
            ["pos:access", "pos:checkout", "shift:manage"],
        )
    )

    # Cierre 历史不整页拒绝：own 范围只返回本人经手的班次。
    history = client.get("/api/pos/shift-records")
    assert history.status_code == 200, history.text
    assert {row["id"] for row in history.json()["items"]} == {mine.id}
    exported = client.get("/api/pos/shift-records/export")
    assert exported.status_code == 200, exported.text
    assert "otro_cajero" not in exported.text

    for path in (
        "/api/pos/shifts/cashiers",
        "/api/pos/day-close",
        "/api/pos/day-close/pdf",
    ):
        response = client.get(path)
        assert response.status_code == 403, f"{path}: {response.status_code}"

    assert (
        client.post(
            "/api/pos/shifts/open-proxy",
            json={"operator": "otro_cajero"},
        ).status_code
        == 403
    )
    assert (
        client.post(
            f"/api/pos/shifts/{other.id}/opening-float", json={}
        ).status_code
        == 403
    )
    assert (
        client.post(
            f"/api/pos/shifts/{other.id}/movements",
            json={"movement_type": "CASH_IN", "amount": 1},
        ).status_code
        == 403
    )
    assert (
        client.post(f"/api/pos/shifts/{other.id}/close", json={}).status_code
        == 403
    )
    assert (
        client.post(
            "/api/pos/terminal-day/rebuild",
            json={"business_date": "2026-12-09"},
        ).status_code
        == 403
    )


def test_manager_can_read_store_scope_shift_admin_lists(
    client: TestClient, session: Session
):
    _mk_shift(session, "cashier_scope")
    _act_as(
        Actor(
            "gerente",
            "manager",
            ["pos:access", "pos:checkout", "shift:report", "shift:manage"],
        )
    )

    assert client.get("/api/pos/shifts/cashiers").status_code == 200
    assert client.get("/api/pos/shift-records").status_code == 200
    assert client.get("/api/pos/shift-records/export").status_code == 200
    assert client.get("/api/pos/day-close").status_code == 200
