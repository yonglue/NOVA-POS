"""全店挂单池：Detal / Mayor / Facturación 互相可见，并记录来源。"""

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


def test_held_orders_are_one_store_pool(client, session):
    fiscal = _hold(client, sale_mode="detal", sales_channel="fiscal", client_name="Factura A")
    mayor = _hold(client, sale_mode="mayor", sales_channel="mayor", client_name="Mayor B")

    # 即使旧客户端仍带 sale_mode=mayor，也应看到 Detal / Facturación 的单。
    response = client.get("/api/held-orders", params={"sale_mode": "mayor"})
    assert response.status_code == 200, response.text
    rows = response.json()
    ids = {row["id"] for row in rows}

    assert {fiscal["id"], mayor["id"]} <= ids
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
