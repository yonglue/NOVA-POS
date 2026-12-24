"""跨表恒等式回归测试。

来源：全链路测试第二层的核对逻辑（scripts/consistency_check.py）。
这里的断言只针对**本测试自己创建的对象**，不依赖全库状态，
因此可安全进 CI，不受其他测试残留影响。

若某条恒等式未来被破坏，说明资金路径出现了账目漂移。
"""
import pytest
import json

from sqlmodel import Session, select

from app.models import (Product, Client, InventoryTransaction, Order,
                        OrderItem, PurchaseOrder, Supplier)


def _id(resp, *keys):
    """从 API 返回体提取 id，兼容不同端点的字段名。"""
    if not isinstance(resp, dict):
        raise AssertionError(f"返回体不是 dict: {resp!r}")
    body = resp.get("data") if isinstance(resp.get("data"), dict) else resp
    for k in keys:
        if k in body:
            return body[k]
    raise AssertionError(f"返回体无 id 字段 {keys}: {resp!r}")


def _mk_part(client, code, brand="GENERAL", price="10", cost="5"):
    r = client.post("/api/parts/json", json={
        "code": code, "name": f"INV-{code}", "brand": brand, "category": "T",
        "stock": 0, "price": price, "cost_price": cost, "tax_rate": "0",
    })
    assert r.status_code in (200, 201), r.text
    return _id(r.json(), "id", "part_id")


def _receive(client, supplier_name, code, brand, qty, unit_price):
    r = client.post("/api/purchase-orders", json={
        "supplier_name": supplier_name,
        "items": [{"code": code, "name": f"INV-{code}", "brand": brand,
                   "quantity": qty, "unit_price": unit_price}],
    })
    assert r.status_code in (200, 201), r.text
    po_id = _id(r.json(), "po_id", "id")
    r = client.post(f"/api/purchase-orders/{po_id}/receive", json={})
    assert r.status_code in (200, 201), r.text
    return po_id


def test_inventory_ledger_continuous(concurrent_client, concurrent_engine):
    """恒等式 1：每个商品的 stock == 其最新一条流水的 balance_after。

    覆盖收货（if 分支：复用已有商品）、销售出库、退款入库三种流水类型。
    """
    code = "INV-LEDGER"
    pid = _mk_part(concurrent_client, code)
    _receive(concurrent_client, "INV Sup A", code, "GENERAL", 50, 5.0)

    # 现金卖 10
    r = concurrent_client.post("/api/pos/orders", json={
        "client_name": "Walk-in", "payment_method": "Cash_USD", "bcv_rate": 900.0,
        "items": [{"code": code, "name": f"INV-{code}", "brand": "GENERAL",
                   "quantity": 10, "price": "10"}],
    })
    assert r.status_code in (200, 201), r.text
    oid = _id(r.json(), "id", "order_id")

    # 整单退
    r = concurrent_client.post(f"/api/pos/orders/{oid}/refund", json={})
    assert r.status_code in (200, 201), r.text

    with Session(concurrent_engine) as s:
        part = s.get(Product, pid)
        last_tx = s.exec(
            select(InventoryTransaction)
            .where(InventoryTransaction.part_id == pid)
            .order_by(InventoryTransaction.timestamp.desc(),
                      InventoryTransaction.id.desc())
        ).first()
        assert part is not None and last_tx is not None
        assert float(part.stock) == float(last_tx.balance_after), (
            f"台账漂移: stock={part.stock} 最新流水 balance_after={last_tx.balance_after}"
        )


def test_order_total_equals_items_sum(concurrent_client, concurrent_engine):
    """恒等式 2：订单 total_usd == 其明细 subtotal_usd 之和。"""
    code = "INV-SUM"
    _mk_part(concurrent_client, code)
    _receive(concurrent_client, "INV Sup B", code, "GENERAL", 20, 5.0)

    r = concurrent_client.post("/api/pos/orders", json={
        "client_name": "Walk-in", "payment_method": "Cash_USD", "bcv_rate": 900.0,
        "items": [
            {"code": code, "name": f"INV-{code}", "brand": "GENERAL",
             "quantity": 2, "price": "10"},
            {"code": code, "name": f"INV-{code}", "brand": "GENERAL",
             "quantity": 3, "price": "10"},
        ],
    })
    assert r.status_code in (200, 201), r.text
    oid = _id(r.json(), "id", "order_id")

    with Session(concurrent_engine) as s:
        order = s.get(Order, oid)
        items = s.exec(select(OrderItem).where(OrderItem.order_id == oid)).all()
        assert len(items) >= 1
        items_sum = sum(float(i.subtotal_usd) for i in items)
        assert abs(float(order.total_usd) - items_sum) < 0.01, (
            f"订单 total={order.total_usd} != 明细和={items_sum}"
        )


def test_client_debt_equals_unpaid_orders(concurrent_client, concurrent_engine):
    """恒等式 3：client.debt == 未退款未付清订单的余额之和。

    场景：挂账 2 单 → 部分还款（FIFO 核销）→ 校验两套账一致。
    """
    code = "INV-DEBT"
    _mk_part(concurrent_client, code)
    _receive(concurrent_client, "INV Sup C", code, "GENERAL", 50, 5.0)

    r = concurrent_client.post("/api/clients", json={
        "name": "INV 客户", "credit_limit": 1000, "debt": 0, "payment_terms": 30,
    })
    assert r.status_code in (200, 201), r.text
    cid = _id(r.json(), "id", "client_id")

    for qty in (5, 3):
        r = concurrent_client.post("/api/pos/orders", json={
            "client_name": "INV 客户", "client_id": cid,
            "payment_method": "Fiado", "sale_mode": "mayor", "bcv_rate": 900.0,
            "items": [{"code": code, "name": f"INV-{code}", "brand": "GENERAL",
                       "quantity": qty, "price": "10"}],
        })
        assert r.status_code in (200, 201), r.text

    r = concurrent_client.post("/api/clients/repay", json={
        "client_name": "INV 客户", "client_id": cid,
        "amount_paid": 30, "currency": "USD", "payment_method": "CASH_USD",
    })
    assert r.status_code in (200, 201), r.text

    with Session(concurrent_engine) as s:
        client = s.get(Client, cid)
        assert client is not None
        active = s.exec(
            select(Order)
            .where(Order.client_id == cid)
            .where(Order.payment_status != "PAID")
            .where(Order.status.notin_(["REFUNDED", "CANCELLED"]))
        ).all()
        unpaid_sum = sum(float(o.total_usd) - float(o.paid_amount_usd) for o in active)
        assert abs(float(client.debt) - unpaid_sum) < 0.01, (
            f"两套账不一致: debt={client.debt} 未付订单余额和={unpaid_sum}"
        )
        assert float(client.debt) >= -0.01, f"负欠款: {client.debt}"


def test_supplier_debt_equals_received_unpaid_pos(concurrent_client, concurrent_engine):
    """恒等式 4：supplier.debt_usd == 已收货未付清 PO 的余额之和。

    PENDING（未收货）的 PO 不产生应付，不应计入。
    """
    code = "INV-SUP"
    _mk_part(concurrent_client, code)
    _receive(concurrent_client, "INV Sup D", code, "GENERAL", 100, 5.0)  # 应付 500

    with Session(concurrent_engine) as s:
        sup = s.exec(select(Supplier).where(Supplier.name == "INV Sup D")).first()
        assert sup is not None
        sid = sup.id

    r = concurrent_client.post(f"/api/suppliers/{sid}/pay", json={
        "amount_paid": 200, "currency": "USD",
        "exchange_rate": 900.0, "payment_method": "CASH_USD",
        "attachment_url": "/uploads/test.pdf",
    })
    assert r.status_code in (200, 201), r.text

    with Session(concurrent_engine) as s:
        sup = s.get(Supplier, sid)
        pos = s.exec(
            select(PurchaseOrder)
            .where(PurchaseOrder.supplier_id == sid)
            .where(PurchaseOrder.status == "RECEIVED")
            .where(PurchaseOrder.payment_status != "PAID")
        ).all()
        owed = sum(float(p.total_amount_usd) - float(p.paid_amount_usd) for p in pos)
        assert abs(float(sup.debt_usd) - owed) < 0.01, (
            f"供应商两套账不一致: debt={sup.debt_usd} 未付PO余额和={owed}"
        )


def test_no_overpaid_orders(concurrent_client, concurrent_engine):
    """恒等式 5：不存在 paid_amount_usd > total_usd 的订单。"""
    code = "INV-OVER"
    _mk_part(concurrent_client, code)
    _receive(concurrent_client, "INV Sup E", code, "GENERAL", 20, 5.0)

    r = concurrent_client.post("/api/clients", json={
        "name": "INV 超付客户", "credit_limit": 1000, "debt": 0, "payment_terms": 30,
    })
    cid = _id(r.json(), "id", "client_id")

    r = concurrent_client.post("/api/pos/orders", json={
        "client_name": "INV 超付客户", "client_id": cid,
        "payment_method": "Fiado", "sale_mode": "mayor", "bcv_rate": 900.0,
        "items": [{"code": code, "name": f"INV-{code}", "brand": "GENERAL",
                   "quantity": 5, "price": "10"}],
    })
    assert r.status_code in (200, 201), r.text
    oid = _id(r.json(), "id", "order_id")

    # 全额还款 50，订单应转 PAID 且 paid == total，不超付
    r = concurrent_client.post("/api/clients/repay", json={
        "client_name": "INV 超付客户", "client_id": cid,
        "amount_paid": 50, "currency": "USD", "payment_method": "CASH_USD",
    })
    assert r.status_code in (200, 201), r.text

    with Session(concurrent_engine) as s:
        o = s.get(Order, oid)
        assert float(o.paid_amount_usd) <= float(o.total_usd) + 0.01, (
            f"超付: paid={o.paid_amount_usd} total={o.total_usd}"
        )
        assert o.payment_status == "PAID"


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
