"""跨模块深度链路：采购成本必须一路传到库存、POS 成本、退款和财务报表。

这些用例不替代单模块边界测试，而是用真实 API 串起：
采购收货 -> 加权平均成本 -> POS 销售成本 -> 退款冲回 -> 应付/应收 -> 现金钱箱。
"""

from datetime import date, datetime
from decimal import Decimal
from types import SimpleNamespace

from sqlmodel import Session, select

from app.models import Client, Order, OrderItem, Product, _VENEZUELA_TZ


def _today_ve() -> date:
    return datetime.now(_VENEZUELA_TZ).date()


def _pin_rate(monkeypatch) -> None:
    monkeypatch.setattr(
        "app.services.fx.get_effective_rate",
        lambda session=None, force_refresh=False: SimpleNamespace(rate=Decimal("40")),
    )


def _open_shift(client) -> int:
    res = client.post(
        "/api/pos/shifts/open",
        json={"opening_float_usd": 0, "opening_float_bs": 0, "notes": "deep chain"},
    )
    assert res.status_code == 200, res.text
    return res.json()["shift"]["id"]


def test_purchase_cost_flows_through_pos_cogs_refund_and_reports(
    client, session: Session, monkeypatch
):
    """收货价改变加权成本后，POS 的 COGS、退款冲回和报表必须用同一成本。"""
    _pin_rate(monkeypatch)
    _open_shift(client)

    product = Product(
        code="DEEP-COST",
        name="Deep Cost Product",
        brand="DEEP",
        stock=10,
        cost_price=10.0,
        price=30.0,
        tax_rate=0.0,
    )
    session.add(product)
    session.commit()
    session.refresh(product)

    supplier = client.post("/api/suppliers", json={"name": "Deep Cost Supplier"})
    assert supplier.status_code == 200, supplier.text
    supplier_id = supplier.json()["id"]

    po = client.post(
        "/api/purchase-orders",
        json={
            "supplier_name": "Deep Cost Supplier",
            "supplier_invoice_no": "DEEP-F-001",
            "items": [
                {
                    "code": product.code,
                    "name": product.name,
                    "brand": product.brand,
                    "quantity": 10,
                    "unit_price": 20.0,
                }
            ],
        },
    )
    assert po.status_code == 200, po.text
    po_id = po.json()["po_id"]

    receive = client.post(
        f"/api/purchase-orders/{po_id}/receive",
        json={"confirm_price_anomaly": True},
    )
    assert receive.status_code == 200, receive.text

    session.expire_all()
    product = session.get(Product, product.id)
    # (10 * 10 + 10 * 20) / 20 = 15
    assert float(product.stock) == 20.0
    assert float(product.cost_price) == 15.0

    sale = client.post(
        "/api/pos/orders",
        json={
            "client_name": "Deep Cost Client",
            "payment_method": "Cash_USD",
            "items": [
                {
                    "code": product.code,
                    "name": product.name,
                    "brand": product.brand,
                    "quantity": 2,
                    "price": 30.0,
                }
            ],
        },
    )
    assert sale.status_code == 200, sale.text
    order = session.exec(select(Order).where(Order.order_no == sale.json()["order_no"])).one()
    item = session.exec(select(OrderItem).where(OrderItem.order_id == order.id)).one()
    assert item.cost_price_usd == 15.0
    assert item.subtotal_usd == 60.0

    session.expire_all()
    assert float(session.get(Product, product.id).stock) == 18.0

    refund = client.post(
        f"/api/pos/orders/{order.id}/refund",
        json={
            "refund_method": "Cash_USD",
            "items": [{"order_item_id": item.id, "quantity": 1}],
        },
    )
    assert refund.status_code == 200, refund.text

    session.expire_all()
    assert float(session.get(Product, product.id).stock) == 19.0

    today = _today_ve().isoformat()
    summary_res = client.get(
        f"/api/reports/center/summary?start_date={today}&end_date={today}&lang=es"
    )
    assert summary_res.status_code == 200, summary_res.text
    summary = summary_res.json()["summary"]
    # 卖 2 退 1，按 15 的成本只留下 1 件 COGS；收款 60 - 退款 30。
    assert summary["revenue_net"] == 30.0
    assert summary["tax"] == 0.0
    assert summary["cost"] == 15.0
    assert summary["gross_profit"] == 15.0
    assert summary["collected"] == 30.0

    # 采购应付从 200 开始，付 50 后剩 150。
    suppliers = client.get("/api/suppliers").json()
    supplier_row = next(s for s in suppliers if s["id"] == supplier_id)
    assert supplier_row["debt_usd"] == 200.0
    pay = client.post(
        f"/api/suppliers/{supplier_id}/pay",
        json={
            "amount_paid": 50.0,
            "currency": "USD",
            "payment_method": "Cash_USD",
            "attachment_url": "/uploads/deep-cost.pdf",
        },
    )
    assert pay.status_code == 200, pay.text
    assert pay.json()["remaining_debt"] == 150.0


def test_credit_collection_and_refund_share_one_cash_drawer(
    client, session: Session, monkeypatch
):
    """现金销售、赊销回款、退款必须落到同一个钱箱，且报表的 AR/ Collected 对得上。"""
    _pin_rate(monkeypatch)
    shift_id = _open_shift(client)

    product = Product(
        code="DEEP-CASH",
        name="Deep Cash Product",
        brand="DEEP",
        stock=10,
        cost_price=50.0,
        price=100.0,
        tax_rate=0.0,
    )
    customer = Client(name="Deep Cash Client", debt=0.0, credit_limit=500.0)
    session.add(product)
    session.add(customer)
    session.commit()
    session.refresh(customer)

    cash_sale = client.post(
        "/api/pos/orders",
        json={
            "client_name": "Deep Cash Client",
            "payment_method": "Cash_USD",
            "items": [
                {
                    "code": product.code,
                    "name": product.name,
                    "brand": product.brand,
                    "quantity": 2,
                    "price": 100.0,
                }
            ],
        },
    )
    assert cash_sale.status_code == 200, cash_sale.text
    cash_order = session.exec(
        select(Order).where(Order.order_no == cash_sale.json()["order_no"])
    ).one()
    cash_item = session.exec(
        select(OrderItem).where(OrderItem.order_id == cash_order.id)
    ).one()

    credit_sale = client.post(
        "/api/pos/orders",
        json={
            "client_id": customer.id,
            "client_name": customer.name,
            "payment_method": "Fiado_USD",
            "sale_mode": "mayor",
            "payment_splits": {"cashUsd": 0, "cashBs": 0, "cardPos": 0, "pagoMovil": 0},
            "items": [
                {
                    "code": product.code,
                    "name": product.name,
                    "brand": product.brand,
                    "quantity": 1,
                    "price": 100.0,
                }
            ],
        },
    )
    assert credit_sale.status_code == 200, credit_sale.text
    assert credit_sale.json()["client_debt_after"] == 100.0

    repay = client.post(
        "/api/clients/repay",
        json={
            "client_id": customer.id,
            "client_name": customer.name,
            "amount_paid": 40.0,
            "currency": "USD",
            "payment_method": "Cash_USD",
            "bcv_rate": 40.0,
        },
    )
    assert repay.status_code == 200, repay.text
    assert repay.json()["remaining_debt"] == 60.0

    refund = client.post(
        f"/api/pos/orders/{cash_order.id}/refund",
        json={
            "refund_method": "Cash_USD",
            "items": [{"order_item_id": cash_item.id, "quantity": 1}],
        },
    )
    assert refund.status_code == 200, refund.text

    current = client.get("/api/pos/shifts/current").json()
    assert current["shift"]["id"] == shift_id
    drawer = current["summary"]["expected_cash_drawer"]
    # 现金销售 200 + 回款 40 - 退款 100 = 140
    assert drawer["cashUsd"] == 140.0

    today = _today_ve().isoformat()
    summary_res = client.get(
        f"/api/reports/center/summary?start_date={today}&end_date={today}&lang=es"
    )
    assert summary_res.status_code == 200, summary_res.text
    summary = summary_res.json()["summary"]
    # 现金 200 + 赊销 100 - 退款 100 = 200；成本 2 件 * 50 = 100。
    assert summary["revenue_net"] == 200.0
    assert summary["cost"] == 100.0
    assert summary["gross_profit"] == 100.0
    assert summary["collected"] == 140.0
    assert summary["ar"] == 60.0

    close = client.post(
        "/api/pos/shifts/current/close",
        json={
            "actual_cash_usd": 140.0,
            "actual_cash_bs": 0.0,
            "actual_card_pos_bs": 0.0,
            "actual_pago_movil_bs": 0.0,
            "actual_transfer_bs": 0.0,
            "actual_zelle_usd": 0.0,
            "actual_usdt_usd": 0.0,
        },
    )
    assert close.status_code == 200, close.text
    assert close.json()["shift"]["status"] == "CLOSED"
    assert close.json()["difference_usd"] == 0.0
