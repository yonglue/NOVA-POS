from sqlmodel import Session
from app.models import AutoPart, Order


def _create_part(engine, oem="POS-TEST", stock=10, price=100.0, tax_rate=0.16):
    with Session(engine) as s:
        p = AutoPart(oem=oem, name="POS测试件", brand="GENERAL",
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
        p = s.get(AutoPart, pid)
        assert p.stock == 9
        order = s.get(Order, data["order_id"])
        assert abs(order.total_usd - 100.0) < 0.01
        assert abs(order.base_amount_usd + order.tax_amount_usd - 100.0) < 0.01


def test_pos_checkout_igtf_exceeded(concurrent_client, concurrent_engine):
    _create_part(concurrent_engine, oem="POS-TEST-IGTF")
    res = concurrent_client.post("/api/pos/orders",
                                 json=_payload(oem="POS-TEST-IGTF", igtf=10.0))
    assert res.status_code == 400, res.text


def test_pos_checkout_splits_mismatch(concurrent_client, concurrent_engine):
    _create_part(concurrent_engine, oem="POS-TEST-SPLIT")
    # 总额 100，但 splits 换算后加起来是 200
    res = concurrent_client.post("/api/pos/orders",
                                 json=_payload(oem="POS-TEST-SPLIT",
                                               splits={"cashUsd": 100, "cardPos": 10000}))
    assert res.status_code == 400, res.text
    assert "cuadre" in res.text or "pago" in res.text.lower()


def test_pos_checkout_insufficient_stock(concurrent_client, concurrent_engine):
    _create_part(concurrent_engine, oem="POS-TEST-LOW", stock=5)
    res = concurrent_client.post("/api/pos/orders",
                                 json=_payload(oem="POS-TEST-LOW", qty=10))
    assert res.status_code == 400, res.text
