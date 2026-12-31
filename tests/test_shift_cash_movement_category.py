"""班中现金动作分类：保存、回读、校验与代管回归。"""

from sqlmodel import select

from app.deps import Actor, get_current_actor
from app.main import app
from app.models import AuditLog, CashMovement, CashRegisterSession
from app.services import shifts


def _open(client):
    res = client.post(
        "/api/pos/shifts/open",
        json={"opening_float_usd": 100.0, "opening_float_bs": 0.0},
    )
    assert res.status_code == 200, res.text
    return res.json()["shift"]


def test_movement_category_saved_and_visible_in_cash_close(client, session):
    _open(client)

    res = client.post(
        "/api/pos/shifts/current/movements",
        json={
            "movement_type": "CASH_OUT",
            "category": "WITHDRAWAL",
            "amount": 25,
            "currency": "USD",
            "reference": "RET-01",
            "notes": "Retiro a caja fuerte",
        },
    )
    assert res.status_code == 200, res.text
    movement = res.json()
    assert movement["category"] == "WITHDRAWAL"
    assert movement["movement_type"] == "CASH_OUT"
    assert movement["reference"] == "RET-01"

    close_res = client.get("/api/pos/cash-close")
    assert close_res.status_code == 200, close_res.text
    payload = close_res.json()
    assert payload["movements"][-1]["category"] == "WITHDRAWAL"
    # 分类只是记录维度，不改变原有现金汇总口径：100 - 25 = 75
    assert payload["cash"]["expected_usd"] == 75.0

    actions = session.exec(
        select(AuditLog).where(AuditLog.action == "SHIFT_CASH_MOVEMENT")
    ).all()
    assert len(actions) == 1


def test_invalid_movement_category_is_rejected(client, session):
    _open(client)

    res = client.post(
        "/api/pos/shifts/current/movements",
        json={
            "movement_type": "CASH_IN",
            "category": "NOT_A_CATEGORY",
            "amount": 10,
            "currency": "USD",
        },
    )
    assert res.status_code == 400, res.text
    assert "Categoría de movimiento inválida" in res.json()["detail"]
    assert session.exec(select(CashMovement)).all() == []


def test_legacy_payload_without_category_keeps_working(client):
    _open(client)

    res = client.post(
        "/api/pos/shifts/current/movements",
        json={"movement_type": "CASH_IN", "amount": 10, "currency": "USD"},
    )
    assert res.status_code == 200, res.text
    assert res.json()["category"] == ""


def test_proxy_movement_saves_category_and_keeps_owner(client, session):
    shift = shifts.ensure_open_shift(session, "cashier_cat")
    session.commit()

    original = app.dependency_overrides[get_current_actor]
    try:
        app.dependency_overrides[get_current_actor] = lambda: Actor(
            username="manager_cat", role="manager", permissions=["shift:manage"]
        )
        res = client.post(
            f"/api/pos/shifts/{shift.id}/movements",
            json={
                "movement_type": "CASH_OUT",
                "category": "DEPOSIT",
                "amount": 1000,
                "currency": "BS",
                "reference": "CAJA-FUERTE",
            },
        )
        assert res.status_code == 200, res.text
        body = res.json()
        assert body["category"] == "DEPOSIT"
        assert body["created_by"] == "manager_cat"

        session.expire_all()
        owner = session.get(CashRegisterSession, shift.id)
        assert owner.operator == "cashier_cat"

        actions = session.exec(
            select(AuditLog).where(AuditLog.action == "SHIFT_CASH_MOVEMENT_PROXY")
        ).all()
        assert len(actions) == 1
    finally:
        app.dependency_overrides[get_current_actor] = original
