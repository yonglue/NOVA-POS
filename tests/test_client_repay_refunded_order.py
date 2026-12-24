"""还款核销必须排除已退款/已取消订单。

背景：退款后 order.payment_status 仍为 UNPAID、paid_amount_usd 仍为 0，
allocate_payment_to_orders 的 FIFO 只排除 payment_status == "PAID"，
导致后续还款错误地核销到已退款的订单上（实测：退款单 paid=30，真欠款单 paid=0）。
"""
import pytest
import json
from sqlmodel import Session, select
from app.models import (Supplier, PurchaseOrder, Product, Client,
                        Order, ClientPaymentRecord)


def test_repay_skips_refunded_orders(concurrent_client, concurrent_engine):
    """已退款订单不得吃掉后续还款；还款必须落到未退款欠款单上。"""
    with Session(concurrent_engine) as s:
        # 造商品
        p = Product(code="REPAY-REF", name="t", brand="GENERAL",
                     stock=10, price=10.0, cost_price=5.0, tax_rate=0.0)
        s.add(p); s.commit(); s.refresh(p); pid = p.id
        # 造客户，额度够
        c = Client(name="Repay Refund Client", credit_limit=10000, debt=0)
        s.add(c); s.commit(); s.refresh(c); cid = c.id

    # 1) 挂账 1：total=50
    r = concurrent_client.post("/api/pos/orders", json={
        "client_name": "Repay Refund Client", "client_id": cid,
        "payment_method": "Fiado", "sale_mode": "mayor", "bcv_rate": 900.0,
        "items": [{"code": "REPAY-REF", "name": "t", "brand": "GENERAL",
                   "quantity": 5, "price": "10"}],
    })
    assert r.status_code in (200, 201), r.text
    oid1 = r.json().get("id") or r.json().get("order_id")

    # 2) 退款 1
    r = concurrent_client.post(f"/api/pos/orders/{oid1}/refund", json={})
    assert r.status_code in (200, 201), r.text

    # 3) 挂账 2：total=50
    r = concurrent_client.post("/api/pos/orders", json={
        "client_name": "Repay Refund Client", "client_id": cid,
        "payment_method": "Fiado", "sale_mode": "mayor", "bcv_rate": 900.0,
        "items": [{"code": "REPAY-REF", "name": "t", "brand": "GENERAL",
                   "quantity": 5, "price": "10"}],
    })
    assert r.status_code in (200, 201), r.text
    oid2 = r.json().get("id") or r.json().get("order_id")
    assert oid2 != oid1

    # 4) 还款 30 —— 必须落到 oid2，绝不能落到 oid1
    r = concurrent_client.post("/api/clients/repay", json={
        "client_name": "Repay Refund Client", "client_id": cid,
        "amount_paid": 30, "currency": "USD", "payment_method": "CASH_USD",
    })
    assert r.status_code in (200, 201), r.text

    with Session(concurrent_engine) as s:
        o1 = s.get(Order, oid1)
        o2 = s.get(Order, oid2)
        # 已退款单：不应被后续还款触及
        assert o1.status == "REFUNDED"
        assert o1.paid_amount_usd == 0.0, \
            f"已退款单被错误核销 paid={o1.paid_amount_usd}"
        # 真实欠款单：应被 FIFO 核销
        assert o2.paid_amount_usd == 30.0, \
            f"真欠款单未被核销 paid={o2.paid_amount_usd}"
        assert o2.payment_status == "PARTIAL"
        # 恒等式：client.debt == 未退款未付清订单的余额之和
        c = s.get(Client, cid)
        assert abs(c.debt - 20.0) < 0.01
        active = s.exec(
            select(Order)
            .where(Order.client_id == cid)
            .where(Order.payment_status != "PAID")
            .where(Order.status.notin_(["REFUNDED", "CANCELLED"]))
        ).all()
        unpaid_sum = sum(float(o.total_usd) - float(o.paid_amount_usd) for o in active)
        assert abs(unpaid_sum - c.debt) < 0.01, \
            f"两套账不一致: debt={c.debt} 未付订单余额和={unpaid_sum}"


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
