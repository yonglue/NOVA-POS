"""分店独立价目：价目维护、复制模板店、POS 按当前门店取价。"""

from decimal import Decimal
from types import SimpleNamespace

from sqlmodel import select

from app.models import Order, Product
from app.routers import pos_orders as pos_router
from app.services import branches, store_prices
from app.services.inventory_balance import transfer_between_warehouses
from tests.shift_helpers import open_cash_shift


def _create_product(client, code="SP-1", price="10.00", stock=10):
    resp = client.post(
        "/api/parts/json",
        json={
            "code": code,
            "name": f"Producto {code}",
            "brand": "GENERAL",
            "category": "General",
            "stock": stock,
            "price": price,
            "cost_price": "2.00",
            "tax_rate": "0",
        },
    )
    assert resp.status_code == 200, resp.text
    return resp.json()


def test_store_prices_update_list_and_copy(client, session):
    store1 = client.get("/api/stores").json()["items"][0]
    store2 = client.post("/api/stores", json={"code": "S02", "name": "Sucursal Este"}).json()
    product = _create_product(client)

    listing = client.get(f"/api/stores/{store2['id']}/prices").json()
    item = next(i for i in listing["items"] if i["product_id"] == product["id"])
    assert item["price"] == 10.0 and item["is_custom"] is False

    saved = client.put(
        f"/api/stores/{store2['id']}/prices",
        json={"items": [{"product_id": product["id"], "price": 12.5, "mayorista_price": 11.0}]},
    )
    assert saved.status_code == 200, saved.text
    listing2 = client.get(f"/api/stores/{store2['id']}/prices?search=SP-1").json()
    item2 = next(i for i in listing2["items"] if i["product_id"] == product["id"])
    assert item2["price"] == 12.5 and item2["is_custom"] is True
    assert item2["mayorista_price"] == 11.0

    # 默认店未设置门店价，仍回退商品基准价
    base_item = next(
        i for i in client.get(f"/api/stores/{store1['id']}/prices?search=SP-1").json()["items"]
        if i["product_id"] == product["id"]
    )
    assert base_item["price"] == 10.0 and base_item["is_custom"] is False

    # 从 S02 复制价目到新店 S03
    store3 = client.post("/api/stores", json={"code": "S03", "name": "Sucursal Oeste"}).json()
    copied = client.post(
        f"/api/stores/{store3['id']}/prices/copy",
        json={"source_store_id": store2["id"]},
    )
    assert copied.status_code == 200, copied.text
    assert copied.json()["copied"] == 1
    row = store_prices.get_store_price_row(session, store3["id"], product["id"])
    assert row is not None and row.price == 12.5


def test_pos_order_uses_store_price_without_override(client, session, monkeypatch):
    open_cash_shift(client)
    store = client.post("/api/stores", json={"code": "S04", "name": "Sucursal Precio"}).json()
    product = _create_product(client, code="SP-2", price="10.00")
    part = session.get(Product, product["id"])
    default_wh = session.exec(select(__import__("app.models", fromlist=["Warehouse"]).Warehouse).where(__import__("app.models", fromlist=["Warehouse"]).Warehouse.code == "W-S01")).first()
    target_wh = session.get(__import__("app.models", fromlist=["Warehouse"]).Warehouse, store["default_warehouse_id"])
    transfer_between_warehouses(
        session, part, from_warehouse_id=default_wh.id, to_warehouse_id=target_wh.id, quantity=Decimal("3")
    )
    put_resp = client.put(
        f"/api/stores/{store['id']}/prices",
        json={"items": [{"product_id": product["id"], "price": 12.0}]},
    )
    assert put_resp.status_code == 200, put_resp.text
    row = store_prices.get_store_price_row(session, store["id"], product["id"])
    assert row is not None and row.price == 12.0
    monkeypatch.setattr(
        pos_router.fx,
        "get_effective_rate",
        lambda session=None, force_refresh=False: SimpleNamespace(rate=Decimal("40.0000"), stale=False),
    )
    # 商品基准价 10，但 S04 门店价 12；按 12 提交不应触发“手工改价审批”
    resp = client.post(
        "/api/pos/orders",
        headers={"X-Store-Id": "S04"},
        json={
            "client_name": "Cliente General",
            "payment_method": "Pago_Mixto",
            "sale_mode": "detal",
            "bcv_rate": 40.0,
            "igtf_amount": 0.0,
            "payment_splits": {"cashUsd": 0, "cardPos": 480, "pagoMovil": 0, "cashBs": 0},
            "items": [{"code": "SP-2", "name": "Producto SP-2", "brand": "GENERAL", "quantity": 1, "price": 12.0}],
        },
    )
    assert resp.status_code == 200, resp.text
    session.expire_all()
    order = session.exec(select(Order).order_by(Order.id.desc())).first()
    assert order.total_usd == 12.0
    assert order.store_id == store["id"]
