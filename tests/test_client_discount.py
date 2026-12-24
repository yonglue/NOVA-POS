"""客户折扣：类型价之后再减、POS 单笔授权覆盖、订单与明细快照闭环。"""
import pytest
from sqlmodel import Session, select

from app.main import app
from app.deps import Actor, get_current_actor
from app.models import Client, InventoryTransaction, Order, OrderItem, Product, QuotationRecord


def _create_part(engine, code="DISC-PART", price=100.0, cost=50.0):
    with Session(engine) as s:
        p = Product(
            code=code, name="折扣测试件", brand="GENERAL", stock=20,
            price=price, cost_price=cost, tax_rate=0.16,
        )
        s.add(p)
        s.commit()
        s.refresh(p)
        return p.id


def _create_client(engine, name="Cliente Descuento", percent=10.0):
    with Session(engine) as s:
        c = Client(
            name=name,
            client_type="Regular",
            discount_percent=percent,
            credit_limit=1000.0,
            payment_terms=30,
        )
        s.add(c)
        s.commit()
        s.refresh(c)
        return c.id


def _payload(client_id=None, client_name="Consumidor final", code="DISC-PART", qty=1, price=100.0):
    return {
        "client_id": client_id,
        "client_name": client_name,
        "items": [{
            "code": code, "name": "折扣测试件", "brand": "GENERAL",
            "quantity": qty, "price": price,
        }],
        "payment_method": "Cash_USD",
        "bcv_rate": 100.0,
        "igtf_amount": 0.0,
        "payment_splits": {"cashUsd": 1000},
    }


def test_pos_order_ignores_customer_discount_for_retail(concurrent_client, concurrent_engine):
    """Detal/Facturación 默认 0 折扣；客户档案折扣不再自动带入。"""
    _create_part(concurrent_engine)
    cid = _create_client(concurrent_engine, percent=10.0)

    res = concurrent_client.post(
        "/api/pos/orders",
        json=_payload(client_id=cid, client_name="Cliente Descuento"),
    )
    assert res.status_code == 200, res.text
    data = res.json()
    assert data["gross_amount_usd"] == 100.0
    assert data["discount_amount_usd"] == 0.0
    assert data["client_discount_percent"] == 0.0
    assert data["total_usd"] == 100.0
    assert abs(data["base_amount_usd"] + data["tax_amount_usd"] - 100.0) < 0.01

    with Session(concurrent_engine) as s:
        order = s.get(Order, data["order_id"])
        item = s.exec(select(OrderItem).where(OrderItem.order_id == order.id)).first()
        assert order.client_discount_percent == 0.0
        assert order.gross_amount_usd == 100.0
        assert order.discount_amount_usd == 0.0
        assert order.total_usd == 100.0
        assert item.list_price_usd == 100.0
        assert item.gross_subtotal_usd == 100.0
        assert item.price_usd == 100.0
        assert item.subtotal_usd == 100.0
        assert item.discount_percent == 0.0
        assert item.discount_amount_usd == 0.0

        tx = s.exec(
            select(InventoryTransaction)
            .where(InventoryTransaction.part_code == "DISC-PART")
            .order_by(InventoryTransaction.id.desc())
        ).first()
        assert tx.total_amount == 100.0

    # 订单 A4 必须能带折扣行正常生成
    pdf = concurrent_client.get(
        f"/api/quotations/download/{data['order_id']}?source=order"
    )
    assert pdf.status_code == 200, pdf.text
    assert pdf.headers["content-type"].startswith("application/pdf")
    assert len(pdf.content) > 1000


def test_authorized_override_replaces_customer_discount(concurrent_client, concurrent_engine):
    _create_part(concurrent_engine, code="DISC-OVERRIDE")
    cid = _create_client(concurrent_engine, name="Cliente Override", percent=10.0)

    payload = _payload(client_id=cid, client_name="Cliente Override", code="DISC-OVERRIDE")
    payload["discount_override_percent"] = 20.0
    res = concurrent_client.post("/api/pos/orders", json=payload)
    assert res.status_code == 200, res.text
    data = res.json()
    assert data["gross_amount_usd"] == 100.0
    assert data["discount_amount_usd"] == 20.0
    assert data["client_discount_percent"] == 20.0
    assert data["total_usd"] == 80.0


def test_override_requires_discount_permission(concurrent_client, concurrent_engine):
    _create_part(concurrent_engine, code="DISC-FORBIDDEN")
    cid = _create_client(concurrent_engine, name="Cliente Sin Permiso", percent=10.0)

    def _limited_actor():
        # 这里只是凑一个“能结账、但没有折扣覆盖权”的收银员；
        # fiscal:internal_sale 已是历史权限，顺带覆盖“带着它也不放行折扣覆盖”。
        return Actor(
            username="cashier",
            role="cashier",
            permissions=["pos:checkout", "fiscal:internal_sale"],
        )

    app.dependency_overrides[get_current_actor] = _limited_actor
    try:
        payload = _payload(client_id=cid, client_name="Cliente Sin Permiso", code="DISC-FORBIDDEN")
        payload["discount_override_percent"] = 20.0
        res = concurrent_client.post("/api/pos/orders", json=payload)
        assert res.status_code == 403, res.text
    finally:
        app.dependency_overrides[get_current_actor] = lambda: Actor(
            username="test_bot", role="super_admin", permissions=["*"]
        )


def test_quotation_snapshots_customer_discount(client, session):
    """报价必须按客户折扣落折后总额，并保留原价/折扣快照。"""
    c = Client(
        name="Cliente Cotizacion Descuento",
        client_type="Regular",
        discount_percent=10.0,
        credit_limit=1000.0,
        payment_terms=30,
    )
    session.add(c)
    session.commit()
    session.refresh(c)

    res = client.post("/api/quotations/generate", json={
        "client_id": c.id,
        "client_name": c.name,
        "payment_method": "Cash_USD",
        "items": [{
            "code": "QUOTE-DISC-1",
            "name": "报价折扣件",
            "brand": "GENERAL",
            "quantity": 2,
            "price": 10.50,
        }],
    })
    assert res.status_code == 200, res.text

    session.expire_all()
    q = session.exec(
        select(QuotationRecord).order_by(QuotationRecord.id.desc())
    ).first()
    assert q.client_id == c.id
    assert q.client_discount_percent == 10.0
    assert q.gross_total_usd == 21.0
    assert q.discount_amount_usd == 2.1
    assert q.total_usd == 18.9

    import json
    item = json.loads(q.items_json)[0]
    assert item["list_price"] == 10.5
    assert item["price"] == 9.45
    assert item["gross_subtotal"] == 21.0
    assert item["discount_amount"] == 2.1
    assert item["subtotal"] == 18.9

    pdf = client.get(f"/api/quotations/download/{q.id}?source=quotation")
    assert pdf.status_code == 200, pdf.text
    assert pdf.headers["content-type"].startswith("application/pdf")
    assert len(pdf.content) > 1000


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
