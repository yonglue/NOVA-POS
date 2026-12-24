"""审计修复组3/4的可证伪测试：F1 F2 F5 F6 F7 F10 F12 G4 G6 F11。"""
import pytest
from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import func
from sqlmodel import Session, select

from app.models import (
    Client,
    InventoryTransaction,
    Order,
    PayrollCost,
    PayrollPeriod,
    Product,
    Supplier,
)
from app.services import doc_pdf
from app.services.money import is_money_column
from app.services.profit_summary import compute_profit_summary
from app.services.receivables import business_today, overdue_summary


def _mk_part(session, code, stock=100, price=10.0, cost=5.0, tax=0.0):
    p = Product(code=code, name=code, brand="GENERAL", stock=stock,
                price=price, cost_price=cost, tax_rate=tax)
    session.add(p)
    session.commit()
    session.refresh(p)
    return p


# ─────────── F1：部分退款进入利润汇总 ───────────
def test_f1_partial_refund_reduces_profit(client, session):
    _mk_part(session, "F1-REFUND", stock=100, price=10.0, cost=5.0, tax=0.0)
    r = client.post("/api/pos/orders", json={
        "client_name": "Walk-in", "payment_method": "Cash_USD",
        "items": [{"code": "F1-REFUND", "name": "x", "brand": "GENERAL",
                   "quantity": 5, "price": "10"}],
    })
    assert r.status_code == 200, r.text
    oid = r.json()["order_id"]
    item = session.exec(select(InventoryTransaction)).first()  # noqa
    from app.models import OrderItem
    oi = session.exec(select(OrderItem).where(OrderItem.order_id == oid)).one()
    r = client.post(f"/api/pos/orders/{oid}/refund", json={
        "items": [{"order_item_id": oi.id, "quantity": 1}],
    })
    assert r.status_code == 200, r.text
    summary = compute_profit_summary(session, business_today(), business_today())
    assert abs(summary["revenue_net"] - 40.0) < 0.01, summary
    assert abs(summary["cost"] - 20.0) < 0.01, summary
    assert abs(summary["collected"] - 40.0) < 0.01, summary
    assert abs(summary["gross_profit"] - 20.0) < 0.01, summary
    assert abs(summary["net_profit"] - 20.0) < 0.01, summary

    # 趋势图同样按净销售口径，部分退款不能继续显示退款前的 50。
    trend = client.get("/api/reports/trend-7days")
    assert trend.status_code == 200, trend.text
    assert abs(float(trend.json()[-1]["amount"]) - 40.0) < 0.01, trend.json()


# ─────────── F1b：整单退款不得双重扣减 ───────────
def test_f1b_full_refund_does_not_erase_other_sales(client, session):
    """整单退款订单已置 REFUNDED 并从营收剔除，不能再拿退款记录减一次。"""
    _mk_part(session, "F1B-REFUND", stock=100, price=10.0, cost=5.0, tax=0.0)
    first = client.post("/api/pos/orders", json={
        "client_name": "Walk-in", "payment_method": "Cash_USD",
        "items": [{"code": "F1B-REFUND", "name": "x", "brand": "GENERAL",
                   "quantity": 2, "price": "10"}],
    })
    assert first.status_code == 200, first.text
    first_id = first.json()["order_id"]
    from app.models import OrderItem
    oi = session.exec(select(OrderItem).where(OrderItem.order_id == first_id)).one()
    refunded = client.post(f"/api/pos/orders/{first_id}/refund", json={
        "items": [{"order_item_id": oi.id, "quantity": 2}],
    })
    assert refunded.status_code == 200, refunded.text
    session.expire_all()
    assert session.get(Order, first_id).status == "REFUNDED"

    second = client.post("/api/pos/orders", json={
        "client_name": "Walk-in", "payment_method": "Cash_USD",
        "items": [{"code": "F1B-REFUND", "name": "x", "brand": "GENERAL",
                   "quantity": 1, "price": "10"}],
    })
    assert second.status_code == 200, second.text

    summary = compute_profit_summary(session, business_today(), business_today())
    # 第一单 20 已整单退掉；第二单 10 必须完整保留，不能被退款再冲成 -10/0。
    assert abs(summary["revenue_net"] - 10.0) < 0.01, summary
    assert abs(summary["collected"] - 10.0) < 0.01, summary
    assert abs(summary["cost"] - 5.0) < 0.01, summary

    # /api/dashboard/stats 的今日卡也必须同一口径，不能把整单退款再扣一次。
    stats = client.get("/api/dashboard/stats")
    assert stats.status_code == 200, stats.text
    body = stats.json()
    assert abs(float(body["todayNetSalesUSD"]) - 10.0) < 0.01, body
    assert abs(float(body["todayCollectedUSD"]) - 10.0) < 0.01, body
    assert body["todayOrderCount"] == 1, body

    # 趋势图也不能把整单退款再减一次。
    trend = client.get("/api/reports/trend-7days")
    assert trend.status_code == 200, trend.text
    assert abs(float(trend.json()[-1]["amount"]) - 10.0) < 0.01, trend.json()


# ─────────── F2：还款按到期日 FIFO ───────────
def test_f2_fifo_by_due_date(client, session):
    p = _mk_part(session, "F2-FIFO", stock=100)
    c = Client(name="F2 CLIENTE", debt=0, credit_limit=10000, payment_terms=30)
    session.add(c)
    session.commit()
    session.refresh(c)
    r1 = client.post("/api/pos/orders", json={
        "client_name": c.name, "client_id": c.id, "payment_method": "Fiado",
        "sale_mode": "mayor", "payment_terms_days": 60,
        "items": [{"code": "F2-FIFO", "name": "x", "brand": "GENERAL",
                   "quantity": 10, "price": "10"}],
    })
    r2 = client.post("/api/pos/orders", json={
        "client_name": c.name, "client_id": c.id, "payment_method": "Fiado",
        "sale_mode": "mayor", "payment_terms_days": 5,
        "items": [{"code": "F2-FIFO", "name": "x", "brand": "GENERAL",
                   "quantity": 10, "price": "10"}],
    })
    assert r1.status_code == 200 and r2.status_code == 200
    early, late = r1.json()["order_id"], r2.json()["order_id"]
    r = client.post("/api/clients/repay", json={
        "client_name": c.name, "client_id": c.id,
        "amount_paid": 100, "currency": "USD", "payment_method": "CASH_USD",
    })
    assert r.status_code == 200, r.text
    session.expire_all()
    # 后开的 5 天账期单先到期，必须先被冲
    assert session.get(Order, late).paid_amount_usd == 100.0
    assert session.get(Order, early).paid_amount_usd == 0.0


# ─────────── F5：成本缺失时不产出利润数字 ───────────
def test_f5_incomplete_cost_suppresses_profit(client, session):
    _mk_part(session, "F5-NOCOST", stock=10, price=10.0, cost=0.0, tax=0.0)
    r = client.post("/api/pos/orders", json={
        "client_name": "Walk-in", "payment_method": "Cash_USD",
        "items": [{"code": "F5-NOCOST", "name": "x", "brand": "GENERAL",
                   "quantity": 2, "price": "10"}],
    })
    assert r.status_code == 200, r.text
    summary = compute_profit_summary(session, business_today(), business_today())
    assert summary["cost_incomplete"] is True
    assert summary["gross_profit"] is None
    assert summary["net_profit"] is None
    assert summary["margin"] is None


# ─────────── F6：A4 行合计使用落库 subtotal ───────────
def test_f6_pdf_line_total_uses_stored_subtotal():
    rows = doc_pdf._item_rows([{
        "code": "X", "name": "X", "quantity": 3, "price": 9.9433, "subtotal_usd": 29.83,
    }])
    assert rows[0][4] == "29.83", rows


# ─────────── F7：NULL 状态/无到期日欠单不再隐身 ───────────
def test_f7_lowercase_status_no_due_date_visible_in_receivables(session):
    c = Client(name="F7 CLIENTE", debt=50.0)
    session.add(c)
    session.commit()
    session.refresh(c)
    # 生产 DDL 里 payment_status 是 NOT NULL，NULL 不可能出现；
    # F7 真实防御的是小写历史值（'unpaid'）与无到期日欠单被应收口径吞掉。
    session.add(Order(
        order_no="F7-ORDER", client_name=c.name, client_id=c.id, operator="qa",
        payment_method="Fiado", bcv_rate=900.0, total_usd=50.0, total_bs=45000.0,
        due_date=None, status="COMPLETED", payment_status="unpaid",
        paid_amount_usd=0.0, paid_at_sale_usd=0.0,
        created_at=datetime(2020, 1, 1),
    ))
    session.commit()
    data = overdue_summary(session)
    assert abs(data["total_receivable_usd"] - 50.0) < 0.01


# ─────────── F10：差 1 分不豁免 ───────────
def test_f10_one_cent_short_stays_partial(client, session):
    c = Client(name="F10 CLIENTE", debt=100.0, credit_limit=1000)
    session.add(c)
    session.commit()
    session.refresh(c)
    order = Order(order_no="F10-1", client_name=c.name, client_id=c.id,
                  operator="qa", payment_method="Fiado", bcv_rate=900.0,
                  total_usd=100.0, total_bs=90000.0, paid_amount_usd=0.0,
                  paid_at_sale_usd=0.0, payment_status="UNPAID", status="COMPLETED",
                  created_at=datetime(2026, 11, 1), due_date=datetime(2026, 11, 30))
    session.add(order)
    session.commit()
    r = client.post("/api/clients/repay", json={
        "client_name": c.name, "client_id": c.id,
        "amount_paid": 99.99, "currency": "USD", "payment_method": "CASH_USD",
    })
    assert r.status_code == 200, r.text
    session.expire_all()
    order = session.get(Order, order.id)
    assert order.payment_status == "PARTIAL"
    assert abs(order.paid_amount_usd - 99.99) < 0.001


# ─────────── F12：工资期间按重叠天数分摊 ───────────
def test_f12_payroll_prorated_by_overlap(session):
    period = PayrollPeriod(period_start="2026-12-01", period_end="2026-12-31",
                           period_type="monthly")
    session.add(period)
    session.commit()
    session.refresh(period)
    session.add(PayrollCost(period_id=period.id, status="POSTED", total_cost_usd=3100.0))
    session.commit()
    summary = compute_profit_summary(session, date(2026, 12, 5), date(2026, 12, 6))
    # 31 天期间与 2 天窗口重叠 → 3100 * 2/31 = 200.00
    assert abs(summary["posted_payroll"] - 200.0) < 0.01, summary


# ─────────── G4：流水撤销改为反向行 ───────────
def test_g4_reversal_keeps_ledger(client, session):
    p = _mk_part(session, "G4-REV", stock=0)
    r = client.post("/api/transactions", json={
        "type": "IN", "part_code": "G4-REV", "part_name": "x",
        "quantity": 5, "unit_price": 10.0,
    })
    assert r.status_code == 200, r.text
    tx_id = r.json()["id"]
    r = client.delete(f"/api/transactions/{tx_id}")
    assert r.status_code == 200, r.text
    session.expire_all()
    assert session.get(Product, p.id).stock == 0
    rows = session.exec(select(InventoryTransaction).where(
        InventoryTransaction.part_id == p.id).order_by(InventoryTransaction.id)).all()
    assert len(rows) == 2
    assert rows[0].type == "IN" and rows[1].type == "OUT"
    assert f"#{tx_id}" in rows[1].reason


# ─────────── G6：供应商应付 == 收货流水合计 ───────────
def test_g6_supplier_debt_equals_ledger_sum(client, session):
    _mk_part(session, "G6-A", stock=0, cost=0.0)
    _mk_part(session, "G6-B", stock=0, cost=0.0)
    r = client.post("/api/purchase-orders", json={
        "supplier_name": "G6 PROVEEDOR",
        "iva_amount_usd": 10,
        "items": [
            {"code": "G6-A", "name": "x", "brand": "GENERAL", "quantity": 7, "unit_price": "3.33"},
            {"code": "G6-B", "name": "x", "brand": "GENERAL", "quantity": 13, "unit_price": "5.57"},
        ],
    })
    assert r.status_code == 200, r.text
    po_id = r.json()["po_id"]
    r = client.post(f"/api/purchase-orders/{po_id}/receive", json={})
    assert r.status_code == 200, r.text
    session.expire_all()
    supplier = session.exec(select(Supplier).where(Supplier.name == "G6 PROVEEDOR")).one()
    tx_sum = session.exec(select(func.coalesce(func.sum(InventoryTransaction.total_amount), 0.0)).where(
        InventoryTransaction.type == "PURCHASE_RECEIVE",
        InventoryTransaction.customer_or_supplier == "G6 PROVEEDOR",
    )).one()
    assert abs(float(supplier.debt_usd) - float(tx_sum)) < 0.001


# ─────────── F11：金额列判定 ───────────
def test_f11_money_column_classification():
    assert is_money_column("adjustment_value") is True
    assert is_money_column("tax_rate") is False
    assert is_money_column("quantity") is False
    assert is_money_column("total_usd") is True
    assert is_money_column("discount_percent") is False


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
