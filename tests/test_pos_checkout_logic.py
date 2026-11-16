from sqlmodel import Session
from app.models import Product, Order


def _create_part(engine, oem="POS-TEST", stock=10, price=100.0, tax_rate=0.16):
    with Session(engine) as s:
        p = Product(oem=oem, name="POS测试件", brand="GENERAL",
                     stock=stock, price=price, cost_price=50.0, tax_rate=tax_rate)
        s.add(p)
        s.commit()
        s.refresh(p)
        return p.id


def _payload(oem="POS-TEST", qty=1, price=100.0, bcv_rate=100.0, igtf=0.0,
             splits=None, payment_method="Cash_USD"):
    return {
        "client_name": "Cliente General",
        "items": [{"oem": oem, "name": "POS测试件", "brand": "GENERAL", "quantity": qty, "price": price}],
        "payment_method": payment_method,
        "bcv_rate": bcv_rate,
        "igtf_amount": igtf,
        "payment_splits": splits,
    }


def test_pos_checkout_success(concurrent_client, concurrent_engine):
    pid = _create_part(concurrent_engine)
    res = concurrent_client.post("/api/pos/orders", json=_payload())
    assert res.status_code == 200, res.text
    data = res.json()
    assert data["status"] == "success"
    assert "order_id" in data

    with Session(concurrent_engine) as s:
        p = s.get(Product, pid)
        assert p.stock == 9
        order = s.get(Order, data["order_id"])
        assert abs(order.total_usd - 100.0) < 0.01
        assert abs(order.base_amount_usd + order.tax_amount_usd - 100.0) < 0.01


def test_pos_checkout_igtf_exceeded(concurrent_client, concurrent_engine):
    _create_part(concurrent_engine, oem="POS-TEST-IGTF")
    res = concurrent_client.post("/api/pos/orders",
                                 json=_payload(oem="POS-TEST-IGTF", igtf=10.0))
    assert res.status_code == 400, res.text


def test_pos_checkout_overpay_records_change(concurrent_client, concurrent_engine):
    """现金超收：按应收 100 入账，找零 20，渠道净额只记 100。"""
    _create_part(concurrent_engine, oem="POS-TEST-CHANGE")
    res = concurrent_client.post(
        "/api/pos/orders",
        json=_payload(oem="POS-TEST-CHANGE", splits={"cashUsd": 120}),
    )
    assert res.status_code == 200, res.text
    data = res.json()
    assert abs(data["paid_amount_usd"] - 100.0) < 0.01
    assert abs(data["change_usd"] - 20.0) < 0.01

    import json
    with Session(concurrent_engine) as s:
        o = s.get(Order, data["order_id"])
        assert abs(o.paid_amount_usd - 100.0) < 0.01
        assert abs(o.change_usd - 20.0) < 0.01
        assert o.payment_status == "PAID"
        splits = json.loads(o.payment_splits)
        assert abs(splits["cashUsd"] - 100.0) < 0.01


def test_pos_checkout_card_overpay_rejected(concurrent_client, concurrent_engine):
    """卡/移动支付不属于现金，不能用它找零，超收必须拒绝。"""
    _create_part(concurrent_engine, oem="POS-TEST-CARD-CHANGE")
    res = concurrent_client.post(
        "/api/pos/orders",
        json=_payload(oem="POS-TEST-CARD-CHANGE", splits={"cardPos": 1000000}),
    )
    assert res.status_code == 400, res.text


def test_pos_checkout_insufficient_stock(concurrent_client, concurrent_engine):
    _create_part(concurrent_engine, oem="POS-TEST-LOW", stock=5)
    res = concurrent_client.post("/api/pos/orders",
                                 json=_payload(oem="POS-TEST-LOW", qty=10))
    assert res.status_code == 400, res.text
