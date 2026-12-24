"""挂单池：Detal / Mayor 按 sale_mode 隔离，并记录来源。"""

from app.models import HeldOrder


def _hold(client, *, sale_mode="detal", sales_channel="detal", client_name="Cliente general"):
    payload = {
        "client_name": client_name,
        "payment_method": "Pago_Mixto",
        "sale_mode": sale_mode,
        "sales_channel": sales_channel,
        "items": [
            {
                "code": "HOLD-001",
                "name": "挂单测试件",
                "quantity": 1,
                "price": 10.0,
            }
        ],
        "total_amount": 10.0,
    }
    response = client.post("/api/held-orders", json=payload)
    assert response.status_code == 200, response.text
    return response.json()["held_order"]


def test_held_orders_are_isolated_by_sale_mode(client, session):
    fiscal = _hold(client, sale_mode="detal", sales_channel="fiscal", client_name="Factura A")
    mayor = _hold(client, sale_mode="mayor", sales_channel="mayor", client_name="Mayor B")

    detal = client.get("/api/held-orders", params={"sale_mode": "detal"})
    assert detal.status_code == 200, detal.text
    detal_ids = {row["id"] for row in detal.json()}
    assert detal_ids == {fiscal["id"]}

    wholesale = client.get("/api/held-orders", params={"sale_mode": "mayor"})
    assert wholesale.status_code == 200, wholesale.text
    wholesale_ids = {row["id"] for row in wholesale.json()}
    assert wholesale_ids == {mayor["id"]}

    # 不传 sale_mode 才返回全店池，供历史调用方或管理视图使用。
    everything = client.get("/api/held-orders")
    assert everything.status_code == 200, everything.text
    rows = everything.json()
    assert {fiscal["id"], mayor["id"]} <= {row["id"] for row in rows}
    by_id = {row["id"]: row for row in rows}
    assert by_id[fiscal["id"]]["sales_channel"] == "fiscal"
    assert by_id[mayor["id"]]["sales_channel"] == "mayor"
    assert all(row["created_by"] == "test_bot" for row in rows)


def test_held_order_records_channel_and_operator(client, session):
    created = _hold(client, sale_mode="detal", sales_channel="fiscal", client_name="Factura C")

    session.expire_all()
    row = session.get(HeldOrder, created["id"])
    assert row is not None
    assert row.sales_channel == "fiscal"
    assert row.created_by == "test_bot"


def test_cross_cashier_checkout_transfers_salesperson_and_consumes_held_order(client, session):
    """A 挂单、普通收银员 B 取单结账：operator 记 B，salesperson 记 A，且原子删除挂单。"""
    from app.deps import Actor, get_current_actor
    from app.models import Order, Product
    from tests.shift_helpers import open_cash_shift

    session.add(
        Product(
            code="HOLD-001",
            name="挂单测试件",
            brand="GENERAL",
            stock=10,
            price=10.0,
            cost_price=5.0,
            tax_rate=0.16,
        )
    )
    session.commit()

    # A 账号创建挂单
    client.app.dependency_overrides[get_current_actor] = lambda: Actor(
        "cajero_a", "cashier", ["pos:hold"]
    )
    held = _hold(client, sale_mode="detal", sales_channel="detal", client_name="Cliente Pool")
    held_id = held["id"]

    # 切换为普通收银员 B（无删他人挂单权限），开班后带 held_order_id 结账
    client.app.dependency_overrides[get_current_actor] = lambda: Actor(
        "cajero_b", "cashier", ["pos:access", "pos:hold", "pos:checkout"]
    )
    open_cash_shift(client)

    checkout_payload = {
        "client_name": "Cliente Pool",
        "items": [
            {
                "code": "HOLD-001",
                "name": "挂单测试件",
                "brand": "GENERAL",
                "quantity": 1,
                "price": 10.0,
            }
        ],
        "payment_method": "Cash_USD",
        "bcv_rate": 100.0,
        "igtf_amount": 0.0,
        "held_order_id": held_id,
        "request_id": "held-checkout-1",
    }
    res = client.post("/api/pos/orders", json=checkout_payload)
    assert res.status_code == 200, res.text
    data = res.json()
    assert data["operator"] == "cajero_b"
    assert data["salesperson"] == "cajero_a"

    session.expire_all()
    order = session.get(Order, data["order_id"])
    assert order is not None
    assert order.operator == "cajero_b"
    assert order.salesperson == "cajero_a"
    assert session.get(HeldOrder, held_id) is None

    # 同一 held_order_id 再次结账（换新 request_id）必须返回 409 HELD_ORDER_ALREADY_USED
    dup_payload = dict(checkout_payload, request_id="held-checkout-2")
    dup = client.post("/api/pos/orders", json=dup_payload)
    assert dup.status_code == 409, dup.text
    detail = dup.json().get("detail")
    assert isinstance(detail, dict) and detail.get("code") == "HELD_ORDER_ALREADY_USED"

    # 直接开单（无 held_order_id）：operator 与 salesperson 均归 B
    direct_payload = {
        k: v for k, v in checkout_payload.items() if k not in ("held_order_id", "request_id")
    }
    direct_payload["request_id"] = "direct-checkout-1"
    direct = client.post("/api/pos/orders", json=direct_payload)
    assert direct.status_code == 200, direct.text
    direct_data = direct.json()
    assert direct_data["operator"] == "cajero_b"
    assert direct_data["salesperson"] == "cajero_b"

    session.expire_all()
    direct_order = session.get(Order, direct_data["order_id"])
    assert direct_order is not None
    assert direct_order.operator == "cajero_b"
    assert direct_order.salesperson == "cajero_b"
