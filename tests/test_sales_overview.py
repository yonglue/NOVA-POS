from datetime import datetime, timedelta
from sqlmodel import Session
from app.models import Order, OrderItem


def test_sales_overview(concurrent_client, concurrent_engine, monkeypatch):
    class FakeRate:
        rate = 100.0
    monkeypatch.setattr("app.routers.reports.get_effective_rate", lambda session=None, force_refresh=False: FakeRate())

    now = datetime.now()
    yesterday = now - timedelta(days=1)

    with Session(concurrent_engine) as session:
        # 今日订单：Cash_USD 110（base 100 + tax 10），明细 P1 数量 2 成本 20/件
        o1 = Order(order_no="SO1", client_name="A", operator="U",
                   payment_method="Cash_USD",
                   total_usd=110.0, total_bs=11000.0, bcv_rate=100.0,
                   base_amount_usd=100.0, tax_amount_usd=10.0, igtf_amount_usd=0.0,
                   status="COMPLETED", payment_status="PAID",
                   paid_amount_usd=110.0, created_at=now)
        session.add(o1)
        session.flush()
        session.add(OrderItem(order_id=o1.id, code="P1", name="N1",
                              quantity=2, price_usd=50.0, subtotal_usd=100.0,
                              cost_price_usd=20.0, base_quantity=2))

        # 昨日订单：Zelle 55（base 50 + tax 5），明细 P2 数量 1
        o2 = Order(order_no="SO2", client_name="B", operator="U",
                   payment_method="Zelle",
                   total_usd=55.0, total_bs=5500.0, bcv_rate=100.0,
                   base_amount_usd=50.0, tax_amount_usd=5.0, igtf_amount_usd=0.0,
                   status="COMPLETED", payment_status="PAID",
                   paid_amount_usd=55.0, created_at=yesterday)
        session.add(o2)
        session.flush()
        session.add(OrderItem(order_id=o2.id, code="P2", name="N2",
                              quantity=1, price_usd=50.0, subtotal_usd=50.0,
                              cost_price_usd=10.0, base_quantity=1))

        session.commit()

    # ============ 全量（无 target_date）============
    res = concurrent_client.get("/api/sales/overview")
    assert res.status_code == 200
    data = res.json()

    assert data["history_total_usd"] == 165.0
    assert data["history_net_usd"] == 150.0
    assert data["history_total_transactions"] == 2
    assert data["history_total_skus_sold"] == 3

    # 支付方式分布
    assert data["payment_breakdown"]["Cash_USD"] == 110.0
    assert data["payment_breakdown"]["Zelle"] == 55.0
    assert data["payment_breakdown"]["Pago_Movil"] == 0.0

    # 商品排行（按金额降序）
    assert len(data["product_sales_items"]) == 2
    assert data["product_sales_items"][0]["code"] == "P1"
    assert data["product_sales_items"][0]["total_amount"] == 100.0
    assert data["product_sales_items"][1]["code"] == "P2"
    assert data["product_sales_items"][1]["total_amount"] == 50.0

    # ============ 单日（今天）============
    today_str = now.strftime("%Y-%m-%d")
    res = concurrent_client.get(f"/api/sales/overview?target_date={today_str}")
    assert res.status_code == 200
    data = res.json()

    assert data["daily_total_usd"] == 110.0
    assert data["daily_net_usd"] == 100.0
    assert data["daily_tax_usd"] == 10.0
    assert data["daily_cost_usd"] == 40.0       # 20 * 2
    assert data["daily_gross_profit_usd"] == 60.0  # 100 - 40

    # 今日只有 Cash_USD，Zelle 应为 0
    assert data["payment_breakdown"]["Cash_USD"] == 110.0
    assert data["payment_breakdown"]["Zelle"] == 0.0


def test_sales_overview_invalid_date(concurrent_client):
    res = concurrent_client.get("/api/sales/overview?target_date=NOT-A-DATE")
    assert res.status_code == 400
