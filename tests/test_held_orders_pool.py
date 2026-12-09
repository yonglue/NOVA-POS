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
                "oem": "HOLD-001",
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
