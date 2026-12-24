"""POS 手工改价：服务端目录价比对、管理员 PIN、审计快照。"""

import pytest
from sqlmodel import Session, select

from app.models import AdminUser, Client, Order, OrderItem, Product
from app.security import hash_password


def _seed(engine, *, code="PRICE-1", price=100.0, cost=40.0, mayorista=0.0, packaging_qty=1):
    with Session(engine) as s:
        part = Product(
            code=code,
            name="Producto precio manual",
            brand="GENERAL",
            stock=50,
            price=price,
            cost_price=cost,
            mayorista_price=mayorista,
            packaging_qty=packaging_qty,
            tax_rate=0.16,
        )
        client = Client(
            name="Cliente precio manual",
            client_type="Mayorista" if mayorista else "Regular",
            credit_limit=5000.0,
            payment_terms=30,
        )
        admin = AdminUser(
            username="qa_price_admin",
            password_hash=hash_password("PricePass1!"),
            role="super_admin",
        )
        s.add(part)
        s.add(client)
        s.add(admin)
        s.commit()
        s.refresh(part)
        s.refresh(client)
        return part.id, client.id


def _payload(client_id, code, price, *, unit_code="base", sale_mode="detal"):
    return {
        "client_id": client_id,
        "client_name": "Cliente precio manual",
        "sale_mode": sale_mode,
        "payment_method": "Cash_USD",
        "igtf_amount": 0.0,
        "payment_splits": {"cashUsd": 1000},
        "items": [{
            "code": code,
            "name": "Producto precio manual",
            "brand": "GENERAL",
            "quantity": 1,
            "price": price,
            "unit_code": unit_code,
        }],
    }


def test_manual_price_requires_admin_pin(concurrent_client, concurrent_engine):
    _, client_id = _seed(concurrent_engine)
    res = concurrent_client.post(
        "/api/pos/orders",
        json=_payload(client_id, "PRICE-1", 90.0),
    )
    assert res.status_code == 403, res.text
    detail = res.json()["detail"]
    assert detail["code"] == "PRICE_APPROVAL_REQUIRED"
    assert detail["overrides"][0]["catalog_price"] == 100.0
    assert detail["overrides"][0]["submitted_price"] == 90.0


def test_wrong_admin_pin_is_rejected(concurrent_client, concurrent_engine):
    _, client_id = _seed(concurrent_engine, code="PRICE-WRONG")
    payload = _payload(client_id, "PRICE-WRONG", 90.0)
    payload["price_override_pin"] = "incorrecta"
    res = concurrent_client.post("/api/pos/orders", json=payload)
    assert res.status_code == 403, res.text


def test_admin_pin_records_manual_price_audit(concurrent_client, concurrent_engine):
    _, client_id = _seed(concurrent_engine, code="PRICE-OK")
    payload = _payload(client_id, "PRICE-OK", 90.0)
    payload["price_override_pin"] = "PricePass1!"
    payload["price_override_reason"] = "Precio acordado"

    res = concurrent_client.post("/api/pos/orders", json=payload)
    assert res.status_code == 200, res.text
    data = res.json()
    assert data["has_manual_price"] is True
    assert data["manual_price_approved_by"] == "qa_price_admin"
    assert data["total_usd"] == 90.0

    with Session(concurrent_engine) as s:
        order = s.get(Order, data["order_id"])
        item = s.exec(select(OrderItem).where(OrderItem.order_id == order.id)).one()
        assert order.has_manual_price is True
        assert order.manual_price_approved_by == "qa_price_admin"
        assert order.manual_price_reason == "Precio acordado"
        assert item.catalog_price_usd == 100.0
        assert item.list_price_usd == 90.0
        assert item.price_usd == 90.0
        assert item.is_price_override is True


def test_catalog_price_needs_no_pin(concurrent_client, concurrent_engine):
    _, client_id = _seed(concurrent_engine, code="PRICE-CATALOG")
    res = concurrent_client.post(
        "/api/pos/orders",
        json=_payload(client_id, "PRICE-CATALOG", 100.0),
    )
    assert res.status_code == 200, res.text
    data = res.json()
    assert data["has_manual_price"] is False
    assert data["manual_price_approved_by"] is None


def test_packaging_price_compares_against_package_catalog(concurrent_client, concurrent_engine):
    _, client_id = _seed(
        concurrent_engine, code="PRICE-BOX", price=10.0, cost=2.0, packaging_qty=12
    )
    payload = _payload(client_id, "PRICE-BOX", 100.0, unit_code="box")
    payload["price_override_pin"] = "PricePass1!"
    res = concurrent_client.post("/api/pos/orders", json=payload)
    assert res.status_code == 200, res.text
    data = res.json()

    with Session(concurrent_engine) as s:
        item = s.exec(select(OrderItem).where(OrderItem.order_id == data["order_id"])).one()
        assert item.catalog_price_usd == 120.0
        assert item.list_price_usd == 100.0
        assert item.is_price_override is True


def test_mayorista_catalog_price_is_accepted_without_pin(concurrent_client, concurrent_engine):
    _, client_id = _seed(
        concurrent_engine, code="PRICE-MAYOR", price=100.0, mayorista=80.0
    )
    res = concurrent_client.post(
        "/api/pos/orders",
        json=_payload(client_id, "PRICE-MAYOR", 80.0, sale_mode="mayor"),
    )
    assert res.status_code == 200, res.text
    assert res.json()["has_manual_price"] is False


@pytest.fixture(autouse=True)
def _open_drawer(request):
    """4.12.0 起不再自动开班：这些用例都假定抽屉已开，先点钞开班。"""
    if request.node.get_closest_marker("no_drawer"):
        return
    from tests.shift_helpers import open_cash_shift

    if "concurrent_client" in request.fixturenames:
        open_cash_shift(request.getfixturevalue("concurrent_client"))
    else:
        open_cash_shift(request.getfixturevalue("client"))
