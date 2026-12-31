"""挂单跨终端占用锁：一台收银机取回后，另一台不能同时处理同一张挂单。"""

from datetime import timedelta

from app.models import HeldOrder
from app.services import held_order_lock as hold_lock


def _hold(client):
    payload = {
        "client_name": "Cliente Lock",
        "payment_method": "Pago_Mixto",
        "sale_mode": "detal",
        "sales_channel": "detal",
        "items": [
            {
                "code": "LOCK-001",
                "name": "互斥测试件",
                "quantity": 1,
                "price": 10.0,
            }
        ],
        "total_amount": 10.0,
    }
    response = client.post("/api/held-orders", json=payload)
    assert response.status_code == 200, response.text
    return response.json()["held_order"]


def test_claim_blocks_other_terminal_and_release_frees(client, session):
    held = _hold(client)
    hid = held["id"]

    r1 = client.post(
        f"/api/held-orders/{hid}/claim", headers={"X-Terminal-Id": "caja-1"}
    )
    assert r1.status_code == 200, r1.text
    body = r1.json()["held_order"]
    assert body["locked_by"] == "test_bot"
    assert body["locked_terminal"] == "caja-1"

    # 另一台终端取回同一张挂单被拒绝
    r2 = client.post(
        f"/api/held-orders/{hid}/claim", headers={"X-Terminal-Id": "caja-2"}
    )
    assert r2.status_code == 409
    detail = r2.json()["detail"]
    assert detail["code"] == "HELD_ORDER_LOCKED"
    assert detail["locked_terminal"] == "caja-1"

    # 同一台终端重复取回幂等
    assert (
        client.post(
            f"/api/held-orders/{hid}/claim", headers={"X-Terminal-Id": "caja-1"}
        ).status_code
        == 200
    )

    # 列表附带 lock_active 供弹窗展示“处理中”
    rows = client.get("/api/held-orders").json()
    row = next(r for r in rows if r["id"] == hid)
    assert row["lock_active"] is True

    # 普通收银员在另一台终端不能释放他人占用
    from app.deps import Actor, get_current_actor

    original = client.app.dependency_overrides.get(get_current_actor)
    client.app.dependency_overrides[get_current_actor] = lambda: Actor(
        "cajero_b", "cashier", ["pos:hold"]
    )
    try:
        r3 = client.post(
            f"/api/held-orders/{hid}/release", headers={"X-Terminal-Id": "caja-2"}
        )
        assert r3.status_code == 403, r3.text
    finally:
        if original is None:
            client.app.dependency_overrides.pop(get_current_actor, None)
        else:
            client.app.dependency_overrides[get_current_actor] = original

    # 占用者释放后，另一台终端可以取回
    assert (
        client.post(
            f"/api/held-orders/{hid}/release", headers={"X-Terminal-Id": "caja-1"}
        ).status_code
        == 200
    )
    assert (
        client.post(
            f"/api/held-orders/{hid}/claim", headers={"X-Terminal-Id": "caja-2"}
        ).status_code
        == 200
    )


def test_expired_lock_can_be_taken_over(client, session):
    held = _hold(client)
    hid = held["id"]
    assert (
        client.post(
            f"/api/held-orders/{hid}/claim", headers={"X-Terminal-Id": "caja-1"}
        ).status_code
        == 200
    )

    session.expire_all()
    row = session.get(HeldOrder, hid)
    row.locked_at = (
        hold_lock.now_ve() - timedelta(seconds=hold_lock.HOLD_LOCK_TTL_SECONDS + 5)
    ).isoformat()
    session.add(row)
    session.commit()

    r = client.post(
        f"/api/held-orders/{hid}/claim", headers={"X-Terminal-Id": "caja-2"}
    )
    assert r.status_code == 200, r.text
    assert r.json()["held_order"]["locked_terminal"] == "caja-2"


def test_checkout_rejects_held_order_locked_by_another_terminal(client, session):
    from app.deps import Actor, get_current_actor
    from app.models import Product
    from tests.shift_helpers import open_cash_shift

    session.add(
        Product(
            code="LOCK-001",
            name="互斥测试件",
            brand="GENERAL",
            stock=10,
            price=10.0,
            cost_price=5.0,
            tax_rate=0.16,
        )
    )
    session.commit()

    client.app.dependency_overrides[get_current_actor] = lambda: Actor(
        "cajero_a", "cashier", ["pos:access", "pos:hold", "pos:checkout"]
    )
    held = _hold(client)
    hid = held["id"]
    assert (
        client.post(
            f"/api/held-orders/{hid}/claim", headers={"X-Terminal-Id": "caja-1"}
        ).status_code
        == 200
    )
    open_cash_shift(client)

    payload = {
        "client_name": "Cliente Lock",
        "items": [
            {
                "code": "LOCK-001",
                "name": "互斥测试件",
                "brand": "GENERAL",
                "quantity": 1,
                "price": 10.0,
            }
        ],
        "payment_method": "Cash_USD",
        "bcv_rate": 100.0,
        "igtf_amount": 0.0,
        "held_order_id": hid,
        "request_id": "held-lock-checkout-1",
    }
    blocked = client.post(
        "/api/pos/orders", json=payload, headers={"X-Terminal-Id": "caja-2"}
    )
    assert blocked.status_code == 409, blocked.text
    assert blocked.json()["detail"]["code"] == "HELD_ORDER_LOCKED"

    # 占用终端自己结账可以通过
    ok = client.post("/api/pos/orders", json=payload, headers={"X-Terminal-Id": "caja-1"})
    assert ok.status_code == 200, ok.text