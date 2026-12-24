"""第 0 批：每笔交易都有归属（终端 + 操作员 + 营业日）。

口径：shift_id 只管现金抽屉，不承担“这单是谁在哪台机开的”。
所以每张订单都必须有 terminal_id 与 business_date，即使没有班次也一样。
"""

from datetime import datetime

from sqlmodel import Session, select

from app.deps import Actor, get_current_actor
from app.main import app
from app.models import (
    CashDailySettlement,
    CashRegisterSession,
    Order,
    Product,
    _VENEZUELA_TZ,
)

TERM_A = {"X-Terminal-Id": "caja-a", "X-Terminal-Label": "Caja A"}
TERM_B = {"X-Terminal-Id": "caja-b", "X-Terminal-Label": "Caja B"}


def _payload(code="ATTR-1", price=100.0):
    return {
        "client_name": "Cliente General",
        "items": [
            {"code": code, "name": "Prueba", "brand": "GENERAL", "quantity": 1, "price": price}
        ],
        "payment_method": "Cash_USD",
        "bcv_rate": 100.0,
    }


def _seed(session: Session, code="ATTR-1"):
    session.add(
        Product(code=code, name="Prueba", brand="GENERAL", stock=10, price=100.0, cost_price=50.0)
    )
    session.commit()


def _open(client, headers):
    res = client.post(
        "/api/pos/shifts/open",
        json={"opening_float_usd": 0.0, "opening_float_bs": 0.0},
        headers=headers,
    )
    assert res.status_code == 200, res.text
    return res.json()["shift"]


def test_order_records_terminal_and_business_date(client, session):
    _seed(session)
    _open(client, TERM_A)

    res = client.post("/api/pos/orders", json=_payload(), headers=TERM_A)
    assert res.status_code == 200, res.text

    order = session.exec(select(Order)).first()
    assert order is not None
    assert order.terminal_id == "caja-a"
    assert order.business_date == datetime.now(_VENEZUELA_TZ).strftime("%Y-%m-%d")
    assert order.operator, "操作员必须落库"


def test_two_terminals_write_distinct_attribution(client, session):
    """同一收银员不能同时开两个钱箱，所以第二台机用另一名收银员操作。"""
    _seed(session, "ATTR-1")
    _seed(session, "ATTR-2")
    _open(client, TERM_A)

    original = app.dependency_overrides[get_current_actor]
    try:
        app.dependency_overrides[get_current_actor] = lambda: Actor(
            username="test_bot_b", role="super_admin", permissions=["*"]
        )
        _open(client, TERM_B)
        r2 = client.post("/api/pos/orders", json=_payload("ATTR-2"), headers=TERM_B)
        assert r2.status_code == 200, r2.text
    finally:
        app.dependency_overrides[get_current_actor] = original

    r1 = client.post("/api/pos/orders", json=_payload("ATTR-1"), headers=TERM_A)
    assert r1.status_code == 200, r1.text

    orders = session.exec(select(Order).order_by(Order.id)).all()
    assert sorted(o.terminal_id for o in orders) == ["caja-a", "caja-b"]
    assert all(o.business_date for o in orders)


def test_close_shift_builds_terminal_day_settlement(client, session):
    _seed(session)
    shift = _open(client, TERM_A)
    res = client.post("/api/pos/orders", json=_payload(), headers=TERM_A)
    assert res.status_code == 200, res.text

    close = client.post(
        "/api/pos/shifts/current/close",
        json={
            "actual_cash_usd": 100.0,
            "actual_cash_bs": 0.0,
            "actual_card_pos": 0.0,
            "actual_biopago": 0.0,
            "actual_pago_movil": 0.0,
            "notes": "",
            "difference_reason": "",
        },
        headers=TERM_A,
    )
    assert close.status_code == 200, close.text

    row = session.exec(select(CashDailySettlement)).first()
    assert row is not None, "关班后必须落一行终端日结"
    assert row.terminal_id == "caja-a"
    assert row.shift_count == 1
    assert row.status == "CONFIRMED"
    assert row.expected_usd == 100.0
    assert row.counted_usd == 100.0
    assert row.difference_usd == 0.0


def test_terminal_day_endpoint_reports_orders(client, session):
    _seed(session)
    _open(client, TERM_A)
    res = client.post("/api/pos/orders", json=_payload(), headers=TERM_A)
    assert res.status_code == 200, res.text

    body = client.get("/api/pos/terminal-day", headers=TERM_A, params={"terminal_id": "caja-a"})
    assert body.status_code == 200, body.text
    data = body.json()
    assert data["terminal_id"] == "caja-a"
    assert data["orders"]["order_count"] == 1
    assert data["orders"]["total_usd"] == 100.0
