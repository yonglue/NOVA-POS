from datetime import datetime
from sqlmodel import Session
from app.models import Order, OrderItem, Product, Expense, Client, _VENEZUELA_TZ

_VE_TZ = _VENEZUELA_TZ

class FakeRate: rate = 10.0

def test_dashboard_stats(concurrent_client, concurrent_engine, monkeypatch):
    monkeypatch.setattr("app.routers.reports.get_effective_rate", lambda session=None, force_refresh=False: FakeRate())

    with Session(concurrent_engine) as session:
        p1 = Product(code="T1", name="P1", stock=10, cost_price=5.0, price=10.0)
        session.add(p1)

        o1 = Order(order_no="O1", client_name="C1", operator="U", payment_method="Cash_USD", total_usd=112.0, total_bs=1120.0, bcv_rate=10.0, base_amount_usd=100.0, tax_amount_usd=10.0, igtf_amount_usd=2.0, status="COMPLETED", payment_status="PAID", paid_amount_usd=112.0, paid_at_sale_usd=112.0, created_at=datetime.now(_VENEZUELA_TZ).replace(tzinfo=None))
        session.add(o1)
        session.flush()

        i1 = OrderItem(order_id=o1.id, code="T1", name="P1", quantity=2, price_usd=50.0, subtotal_usd=100.0, cost_price_usd=20.0)
        session.add(i1)

        o2 = Order(order_no="O2", client_name="C1", operator="U", payment_method="Cash_USD", total_usd=200.0, total_bs=2000.0, bcv_rate=10.0, status="REFUNDED", payment_status="PAID", created_at=datetime.now(_VENEZUELA_TZ).replace(tzinfo=None))
        session.add(o2)

        session.commit()

    res = concurrent_client.get("/api/dashboard/stats")
    assert res.status_code == 200
    data = res.json()

    assert data["totalAssetUSD"] == 50.0
    assert data["todaySalesUSD"] == 112.0
    assert data["todayNetSalesUSD"] == 100.0
    assert data["todayCollectedUSD"] == 112.0
    assert data["todayAvgTicketUSD"] == 100.0
    assert data["todayProfitUSD"] == 60.0
    assert data["totalNetSalesUSD"] == 100.0
    assert data["totalTaxUSD"] == 10.0
    assert data["totalCollectedUSD"] == 112.0


def test_dashboard_summary_uses_net_sales(concurrent_client, concurrent_engine, monkeypatch):
    monkeypatch.setattr("app.routers.reports.get_effective_rate", lambda session=None, force_refresh=False: FakeRate())

    with Session(concurrent_engine) as session:
        order = Order(
            order_no="DS-1",
            client_name="C1",
            operator="U",
            payment_method="Cash_USD",
            total_usd=116.0,
            total_bs=1160.0,
            bcv_rate=10.0,
            base_amount_usd=100.0,
            tax_amount_usd=16.0,
            igtf_amount_usd=0.0,
            status="COMPLETED",
            payment_status="PAID",
            paid_amount_usd=116.0,
            paid_at_sale_usd=116.0,
            created_at=datetime.now(_VE_TZ).replace(tzinfo=None),
        )
        session.add(order)
        session.flush()
        session.add(OrderItem(
            order_id=order.id,
            code="DS-编码",
            name="DS item",
            quantity=2,
            price_usd=50.0,
            subtotal_usd=100.0,
            cost_price_usd=20.0,
        ))
        session.commit()

    res = concurrent_client.get("/api/reports/dashboard-summary")
    assert res.status_code == 200
    data = res.json()
    assert data["sales_usd"] == 116.0
    assert data["net_sales_usd"] == 100.0
    assert data["collected_usd"] == 116.0
    assert data["profit_usd"] == 60.0


def test_dashboard_summary_collected_excludes_unpaid_fiado(concurrent_client, concurrent_engine, monkeypatch):
    monkeypatch.setattr("app.routers.reports.get_effective_rate", lambda session=None, force_refresh=False: FakeRate())

    with Session(concurrent_engine) as session:
        order = Order(
            order_no="DS-FIADO",
            client_name="C1",
            operator="U",
            payment_method="FIADO",
            total_usd=116.0,
            total_bs=1160.0,
            bcv_rate=10.0,
            base_amount_usd=100.0,
            tax_amount_usd=16.0,
            igtf_amount_usd=0.0,
            status="COMPLETED",
            payment_status="PARTIAL",
            paid_amount_usd=30.0,
            paid_at_sale_usd=30.0,
            created_at=datetime.now(_VE_TZ).replace(tzinfo=None),
        )
        session.add(order)
        session.flush()
        session.add(OrderItem(
            order_id=order.id,
            code="DS-FIADO",
            name="Fiado item",
            quantity=1,
            price_usd=100.0,
            subtotal_usd=100.0,
            cost_price_usd=20.0,
        ))
        session.commit()

    res = concurrent_client.get("/api/reports/dashboard-summary")
    assert res.status_code == 200
    data = res.json()
    assert data["net_sales_usd"] == 100.0
    assert data["collected_usd"] == 30.0
    assert data["avg_ticket_usd"] == 100.0


def test_dashboard_legacy_paid_order_falls_back_to_total(concurrent_client, concurrent_engine, monkeypatch):
    """迁移前的老 PAID 单没有 paid_amount，不能被新口径误算成 0。"""
    monkeypatch.setattr("app.routers.reports.get_effective_rate", lambda session=None, force_refresh=False: FakeRate())

    with Session(concurrent_engine) as session:
        session.add(Order(
            order_no="DS-LEGACY-PAID",
            client_name="C1",
            operator="U",
            payment_method="Cash_USD",
            total_usd=116.0,
            total_bs=1160.0,
            bcv_rate=10.0,
            base_amount_usd=100.0,
            tax_amount_usd=16.0,
            status="COMPLETED",
            payment_status="PAID",
            created_at=datetime.now(_VE_TZ).replace(tzinfo=None),
        ))
        session.commit()

    res = concurrent_client.get("/api/reports/dashboard-summary")
    assert res.status_code == 200
    assert res.json()["collected_usd"] == 116.0


def test_financial_analytics(concurrent_client, concurrent_engine, monkeypatch):
    monkeypatch.setattr("app.routers.reports.get_effective_rate", lambda session=None, force_refresh=False: FakeRate())

    with Session(concurrent_engine) as session:
        p1 = Product(code="T1", name="P1", stock=10, cost_price=5.0, price=10.0)
        session.add(p1)

        o1 = Order(order_no="O1", client_name="C1", operator="U", payment_method="Cash_USD", total_usd=110.0, total_bs=1100.0, bcv_rate=10.0, base_amount_usd=100.0, tax_amount_usd=10.0, igtf_amount_usd=0.0, status="COMPLETED", payment_status="PAID", created_at=datetime.now(_VENEZUELA_TZ).replace(tzinfo=None))
        session.add(o1)
        session.flush()

        i1 = OrderItem(order_id=o1.id, code="T1", name="P1", quantity=2, price_usd=50.0, subtotal_usd=100.0, cost_price_usd=20.0)
        session.add(i1)

        e1 = Expense(category="Rent", amount=10.0, currency="USD", exchange_rate=1.0)
        session.add(e1)

        e2 = Expense(category="Salary", amount=100.0, currency="VES", exchange_rate=10.0)
        session.add(e2)

        c1 = Client(name="C1", debt=150.0)
        session.add(c1)

        session.commit()

    res = concurrent_client.get("/api/financial/analytics")
    assert res.status_code == 200
    data = res.json()

    assert data["total_revenue_usd"] == 100.0
    assert data["gross_profit_usd"] == 60.0
    assert data["total_expenses_usd"] == 20.0
    assert data["net_profit_usd"] == 40.0
    assert data["profit_margin"] == 150.0
    assert data["total_debt_usd"] == 150.0
    assert data["total_inventory_usd"] == 50.0
    assert data["total_inventory_bs"] == 500.0
