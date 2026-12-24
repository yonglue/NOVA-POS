"""Finanzas 跨模块集成：销售/退款、费用、工资、应收应付与报表口径必须闭环。

这里不重复单模块的边界用例，而是用一条真实业务链验证：
POS 成交 -> 部分退款 -> 日常开支 -> 已入账工资 -> 采购收货/付款 -> 客户回款
最终在 /api/reports/center/summary、/financial-daily 和导出中保持同一口径。
"""

from datetime import date, datetime, timedelta

from sqlmodel import Session, select

from app.models import (
    Client,
    Expense,
    Order,
    OrderItem,
    PayrollCost,
    PayrollPeriod,
    Product,
    _VENEZUELA_TZ,
)


def _today_ve() -> date:
    # 测试库里的 Order.created_at 与退款记录都按委内瑞拉本地时间存 naive。
    return datetime.now(_VENEZUELA_TZ).date()


def _seed_cash_sale(session: Session, *, order_no: str = "FIN-ORDER-1") -> tuple[int, int]:
    product = Product(
        code="FIN-SKU-1",
        name="Finanzas Producto",
        brand="FIN",
        stock=10,
        cost_price=50.0,
        price=100.0,
        tax_rate=0.16,
    )
    session.add(product)
    session.flush()

    today = _today_ve()
    order = Order(
        order_no=order_no,
        client_name="Cliente Finanzas",
        operator="fin_bot",
        payment_method="CASH_USD",
        bcv_rate=40.0,
        base_amount_usd=200.0,
        tax_amount_usd=32.0,
        igtf_amount_usd=6.96,
        total_usd=238.96,
        total_bs=9558.4,
        status="COMPLETED",
        payment_status="PAID",
        paid_at_sale_usd=238.96,
        paid_amount_usd=238.96,
        created_at=datetime.combine(today, datetime.min.time()) + timedelta(hours=10),
    )
    session.add(order)
    session.flush()

    item = OrderItem(
        order_id=order.id,
        code=product.code,
        name=product.name,
        quantity=2,
        price_usd=100.0,
        subtotal_usd=200.0,
        base_subtotal_usd=200.0,
        tax_subtotal_usd=32.0,
        tax_rate=16.0,
        cost_price_usd=50.0,
    )
    session.add(item)
    session.commit()
    return order.id, item.id


def test_financial_daily_nets_partial_refund_like_summary(client, session: Session):
    """部分退款必须同时冲减财务日汇总的净销售、实收、成本和毛利。

    这是 Finanzas 页面下方“Resumen Diario”的数据源；只修 summary 卡片
    而漏掉 daily 时，页面顶部和下方会互相打架。
    """
    order_id, item_id = _seed_cash_sale(session)
    today = _today_ve().isoformat()

    refund = client.post(
        f"/api/pos/orders/{order_id}/refund",
        json={
            "refund_method": "Pago_Movil",
            "items": [{"order_item_id": item_id, "quantity": 1}],
        },
    )
    assert refund.status_code == 200, refund.text

    assert refund.json()["order_status"] == "COMPLETED"

    summary_res = client.get(
        f"/api/reports/center/summary?start_date={today}&end_date={today}&lang=es"
    )
    assert summary_res.status_code == 200, summary_res.text
    summary = summary_res.json()["summary"]

    daily_res = client.get(
        f"/api/reports/center/financial-daily?start_date={today}&end_date={today}"
    )
    assert daily_res.status_code == 200, daily_res.text
    day = daily_res.json()["days"][0]

    # 2 件中退 1 件：base 100 / IVA 16 / IGTF 3.48 / 成本 50。
    assert summary["revenue_net"] == 100.0
    assert summary["tax"] == 16.0
    assert summary["igtf"] == 3.48
    assert summary["cost"] == 50.0
    assert summary["gross_profit"] == 50.0
    assert summary["collected"] == 119.48

    assert day["revenue_net"] == summary["revenue_net"]
    assert day["tax"] == summary["tax"]
    assert day["igtf"] == summary["igtf"]
    assert day["collected"] == summary["collected"]
    assert day["cost"] == summary["cost"]
    assert day["gross_profit"] == summary["gross_profit"]
    payments = daily_res.json()["payments"]
    assert round(sum(p["amount_usd"] for p in payments), 2) == summary["collected"]


def _seed_finance_products(session: Session) -> tuple[Product, Product, Client]:
    cash_product = Product(
        code="FIN-CASH",
        name="Finanzas Contado",
        brand="FIN",
        stock=10,
        cost_price=50.0,
        price=100.0,
        tax_rate=0.16,
    )
    credit_product = Product(
        code="FIN-CREDIT",
        name="Finanzas Credito",
        brand="FIN",
        stock=5,
        cost_price=10.0,
        price=50.0,
        tax_rate=0.0,
    )
    client = Client(
        name="Finanzas Cliente",
        debt=0.0,
        credit_limit=500.0,
    )
    session.add(cash_product)
    session.add(credit_product)
    session.add(client)
    session.commit()
    session.refresh(cash_product)
    session.refresh(credit_product)
    session.refresh(client)
    return cash_product, credit_product, client


def _open_shift(session: Session, today: str) -> None:
    from app.models import CashRegisterSession

    session.add(
        CashRegisterSession(
            opened_at=f"{today} 08:00:00",
            closed_at=None,
            status="OPEN",
            opened_by="test_bot",
            operator="test_bot",
            terminal_id="",
            bcv_rate_snapshot=40.0,
            opening_float_usd=0.0,
            opening_float_bs=0.0,
        )
    )
    session.commit()


def test_finanzas_full_cross_module_closure(client, session: Session, monkeypatch):
    """一条业务链贯穿 POS、退款、采购应付、客户应收、费用、工资和报表导出。"""
    from decimal import Decimal
    from types import SimpleNamespace

    from app.models import ClientPaymentRecord, SupplierPaymentRecord

    monkeypatch.setattr(
        "app.services.fx.get_effective_rate",
        lambda session=None, force_refresh=False: SimpleNamespace(rate=Decimal("40")),
    )
    cash_product, credit_product, client_row = _seed_finance_products(session)
    today = _today_ve().isoformat()
    _open_shift(session, today)

    cash_sale = client.post(
        "/api/pos/orders",
        json={
            "client_name": "Cliente Finanzas",
            "payment_method": "Cash_USD",
            "items": [
                {
                    "code": cash_product.code,
                    "name": cash_product.name,
                    "brand": cash_product.brand,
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

    refund = client.post(
        f"/api/pos/orders/{cash_order.id}/refund",
        json={
            "refund_method": "Pago_Movil",
            "items": [{"order_item_id": cash_item.id, "quantity": 1}],
        },
    )
    assert refund.status_code == 200, refund.text

    credit_sale = client.post(
        "/api/pos/orders",
        json={
            "client_id": client_row.id,
            "client_name": client_row.name,
            "payment_method": "Fiado_USD",
            "sale_mode": "mayor",
            "payment_splits": {"cashUsd": 0, "cardPos": 0, "pagoMovil": 0, "cashBs": 0},
            "items": [
                {
                    "code": credit_product.code,
                    "name": credit_product.name,
                    "brand": credit_product.brand,
                    "quantity": 1,
                    "price": 50.0,
                }
            ],
        },
    )
    assert credit_sale.status_code == 200, credit_sale.text
    assert credit_sale.json()["client_debt_after"] == 50.0

    supplier = client.post("/api/suppliers", json={"name": "Finanzas Proveedor"})
    assert supplier.status_code == 200, supplier.text
    supplier_id = supplier.json()["id"]

    po = client.post(
        "/api/purchase-orders",
        json={
            "supplier_name": "Finanzas Proveedor",
            "supplier_invoice_no": "FIN-F-001",
            "items": [
                {
                    "code": cash_product.code,
                    "name": cash_product.name,
                    "brand": cash_product.brand,
                    "quantity": 5,
                    "unit_price": 60.0,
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

    supplier_pay = client.post(
        f"/api/suppliers/{supplier_id}/pay",
        json={
            "amount_paid": 100.0,
            "currency": "USD",
            "payment_method": "Cash_USD",
            "attachment_url": "/uploads/finanzas-test.pdf",
        },
    )
    assert supplier_pay.status_code == 200, supplier_pay.text
    assert supplier_pay.json()["remaining_debt"] == 200.0

    expense = client.post(
        "/api/expenses",
        json={
            "category": "Varios",
            "description": "Finanzas integracion",
            "amount": 30.0,
            "currency": "USD",
            "exchange_rate": 1.0,
            "payment_method": "Cash_USD",
        },
    )
    assert expense.status_code == 200, expense.text

    repay = client.post(
        "/api/clients/repay",
        json={
            "client_id": client_row.id,
            "client_name": client_row.name,
            "amount_paid": 20.0,
            "currency": "USD",
            "payment_method": "Cash_USD",
            "bcv_rate": 40.0,
        },
    )
    assert repay.status_code == 200, repay.text
    assert repay.json()["remaining_debt"] == 30.0

    period = PayrollPeriod(
        period_start=today,
        period_end=today,
        status="APPROVED",
        cost_status="POSTED",
        cost_total_usd=20.0,
    )
    session.add(period)
    session.flush()
    session.add(
        PayrollCost(
            period_id=period.id,
            status="POSTED",
            total_cost_usd=20.0,
            posted_by="test_bot",
        )
    )
    session.commit()

    summary_res = client.get(
        f"/api/reports/center/summary?start_date={today}&end_date={today}&lang=es"
    )
    assert summary_res.status_code == 200, summary_res.text
    summary = summary_res.json()["summary"]

    # POS 的 price 是含税价：200 总价拆成 base 172.41 + IVA 27.59，
    # 退 1 件冲回 base 86.21 / IVA 13.79；另一笔赊销 50 base。
    # 成本 100-50+10；费用 30 + 工资 20；客户回款 20 进入 collected。
    assert summary["revenue_net"] == 136.21
    assert summary["tax"] == 13.79
    assert summary["igtf"] == 0.0
    assert summary["cost"] == 60.0
    assert summary["gross_profit"] == 76.21
    assert summary["operating_expenses"] == 30.0
    assert summary["payroll"] == 20.0
    assert summary["expenses"] == 50.0
    assert summary["net_profit"] == 26.21
    assert summary["collected"] == 120.0
    assert summary["orders"] == 2
    assert summary["ar"] == 30.0
    assert summary["ap"] == 200.0

    daily_res = client.get(
        f"/api/reports/center/financial-daily?start_date={today}&end_date={today}"
    )
    assert daily_res.status_code == 200, daily_res.text
    daily = daily_res.json()
    day = daily["days"][0]
    assert day["revenue_net"] == summary["revenue_net"]
    assert day["tax"] == summary["tax"]
    assert day["igtf"] == summary["igtf"]
    assert day["cost"] == summary["cost"]
    assert day["gross_profit"] == summary["gross_profit"]
    assert day["collected"] == summary["collected"]
    assert day["orders"] == 2
    assert (
        round(sum(p["amount_usd"] for p in daily["payments"]), 2)
        == summary["collected"]
    )

    # 各报表 section 都能看到同一条业务链产生的单据。
    for section, marker in {
        "sales": cash_order.order_no,
        "purchases": po.json()["po_no"],
        "clients": client_row.name,
        "suppliers": "Finanzas Proveedor",
        "expenses": "Finanzas integracion",
    }.items():
        section_res = client.get(
            f"/api/reports/center/{section}?start_date={today}&end_date={today}&lang=es"
        )
        assert section_res.status_code == 200, section_res.text
        assert marker in str(section_res.json()["rows"]), section

    export = client.get(
        f"/api/export/reportes?section=summary&format=xlsx&start_date={today}&end_date={today}"
    )
    assert export.status_code == 200, export.text
    assert export.content[:2] == b"PK"

    session.expire_all()
    assert session.exec(select(SupplierPaymentRecord)).one().amount_usd == 100.0
    assert session.exec(
        select(ClientPaymentRecord).where(ClientPaymentRecord.client_id == client_row.id)
    ).one().amount_usd == 20.0
    saved_expense = session.exec(
        select(Expense).where(Expense.description == "Finanzas integracion")
    ).one()
    assert saved_expense.amount == 30.0
