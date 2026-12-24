"""数据闭环审计修复回归：利润守卫、支付口径、筛选、导出、下钻与关班过滤。"""

import io
import json
from datetime import datetime

from openpyxl import load_workbook

from app.deps import Actor, get_current_actor
from app.main import app
from app.models import (
    CashRegisterSession,
    Expense,
    InventoryTransaction,
    Order,
    OrderItem,
    OrderRefundRecord,
    Product,
    Supplier,
    PurchaseOrder,
    _VENEZUELA_TZ,
)
from app.services.financial_export import collect_financial_report
from app.services.report_drill import get_product_movements

DAY = "2026-12-10"
PARAMS = f"start_date={DAY}&end_date={DAY}&lang=es"


def _act_as(actor: Actor) -> None:
    app.dependency_overrides[get_current_actor] = lambda: actor


def _make_order(
    session,
    order_no: str,
    operator: str = "u",
    status: str = "COMPLETED",
    payment_status: str = "PAID",
    payment_method: str = "Cash_USD",
    payment_splits: str | None = None,
    paid: float = 116.0,
    created_at: datetime | None = None,
) -> Order:
    order = Order(
        order_no=order_no,
        client_name="Cliente",
        operator=operator,
        base_amount_usd=100.0,
        tax_amount_usd=16.0,
        igtf_amount_usd=0.0,
        total_usd=116.0,
        total_bs=1160.0,
        bcv_rate=10.0,
        payment_method=payment_method,
        payment_splits=payment_splits,
        status=status,
        payment_status=payment_status,
        paid_amount_usd=paid,
        paid_at_sale_usd=paid,
        created_at=created_at or datetime(2026, 12, 10, 12, 0),
    )
    session.add(order)
    session.flush()
    return order


def _add_item(session, order: Order, *, cost: float = 0.0, quantity: int = 1) -> OrderItem:
    item = OrderItem(
        order_id=order.id,
        code="FIX-编码",
        name="Fix Producto",
        quantity=quantity,
        base_quantity=quantity,
        price_usd=50.0,
        subtotal_usd=100.0,
        base_subtotal_usd=100.0,
        tax_subtotal_usd=16.0,
        cost_price_usd=cost,
    )
    session.add(item)
    session.flush()
    return item


def _kpi(data: dict, key: str):
    return next(item for item in data["kpis"] if item["key"] == key)["value"]


def test_missing_cost_sales_analysis_uses_nd_guard(client, session):
    order = _make_order(session, "ND-SALES-1")
    _add_item(session, order, cost=0.0)
    session.commit()

    overview = client.get(f"/api/reports/center/sales?report=overview&{PARAMS}").json()
    assert overview["cost_incomplete"] is True
    assert _kpi(overview, "profit") is None
    assert _kpi(overview, "margin") is None

    products = client.get(
        f"/api/reports/center/sales?report=products&mode=detallado&{PARAMS}"
    ).json()
    assert products["rows"][0]["profit"] is None
    assert products["rows"][0]["margin"] is None
    assert products["totals"]["profit"] is None
    assert _kpi(products, "profit") is None

    daily = client.get(f"/api/reports/center/sales?report=daily&{PARAMS}").json()
    assert daily["rows"][0]["profit"] is None
    assert daily["totals"]["profit"] is None

    sellers = client.get(f"/api/reports/center/sales?report=sellers&{PARAMS}").json()
    assert sellers["rows"][0]["profit"] is None
    assert sellers["totals"]["profit"] is None

    items = client.get(f"/api/reports/center/sales?report=items&{PARAMS}").json()
    assert items["rows"][0]["profit"] is None
    assert items["totals"]["profit"] is None


def test_report_center_wildcard_permission_only_for_manager_or_accountant():
    from app.services.report_center import actor_allowed

    assert actor_allowed("staff", ["*"], "summary") is False
    assert actor_allowed("cashier", ["*"], "inventory") is False
    assert actor_allowed("warehouse", ["*"], "purchases") is False
    assert actor_allowed("manager", ["*"], "summary") is True
    assert actor_allowed("accountant", ["*"], "summary") is True
    assert actor_allowed("admin", [], "summary") is True


def test_center_summary_exposes_cost_incomplete_for_ui_notice(client, session):
    order = _make_order(session, "ND-SUMMARY-1")
    _add_item(session, order, cost=0.0)
    session.commit()

    data = client.get(f"/api/reports/center/summary?{PARAMS}").json()
    assert data["summary"]["cost_incomplete"] is True
    assert data["summary"]["cost_missing_count"] == 1
    assert data["summary"]["net_profit"] is None


def test_missing_cost_finance_endpoints_and_export_use_nd_guard(client, session):
    now_ve = datetime.now(_VENEZUELA_TZ).replace(tzinfo=None)
    today = now_ve.strftime("%Y-%m-%d")
    order = _make_order(session, "ND-FIN-1", created_at=now_ve)
    _add_item(session, order, cost=0.0)
    session.commit()

    d = client.get(
        f"/api/reports/center/financial-daily?start_date={today}&end_date={today}"
    ).json()
    assert d["cost_incomplete"] is True
    assert d["cost_missing_count"] == 1
    day = next(x for x in d["days"] if x["date"] == today)
    assert day["gross_profit"] is None
    assert day["margin"] is None

    analytics = client.get("/api/financial/analytics").json()
    assert analytics["cost_incomplete"] is True
    assert analytics["gross_profit_usd"] is None
    assert analytics["net_profit_usd"] is None

    overview = client.get(f"/api/sales/overview?target_date={today}").json()
    assert overview["daily_cost_incomplete"] is True
    assert overview["daily_gross_profit_usd"] is None

    stats = client.get("/api/dashboard/stats").json()
    assert stats["today_cost_incomplete"] is True
    assert stats["todayProfitUSD"] is None

    report = collect_financial_report(session, today, today, "es")
    assert report["cost_incomplete"] is True
    assert report["net_profit_usd"] is None
    assert all(row["profit_usd"] is None and row["profit_ves"] is None for row in report["rows"])
    csv = client.get(
        f"/api/export/financial?start_date={today}&end_date={today}&format=csv&lang=es"
    ).content.decode("utf-8-sig")
    assert "N/D" in csv


def test_financial_daily_sanitizes_fields_for_finance_only_actor(client, session):
    order = _make_order(session, "SAN-1")
    _add_item(session, order, cost=0.0)
    session.commit()
    admin = client.get(f"/api/reports/center/financial-daily?{PARAMS}").json()
    assert "cost" in admin["days"][0]

    _act_as(Actor(username="finance", role="staff", permissions=["financial:view"]))
    data = client.get(f"/api/reports/center/financial-daily?{PARAMS}").json()
    assert data["days"]
    for day in data["days"]:
        assert "cost" not in day
        assert "gross_profit" not in day
        assert "margin" not in day
    assert "revenue_net" in data["days"][0]


def test_payment_report_only_counts_actual_collected(client, session):
    paid = _make_order(session, "PAY-PAID-1")
    _add_item(session, paid)
    unpaid = _make_order(
        session,
        "PAY-UNPAID-1",
        status="COMPLETED",
        payment_status="UNPAID",
        payment_method="Pago_Mixto",
        payment_splits=json.dumps(
            {"cashUsd": 0.0, "cardPos": 0.0, "biopago": 0.0, "pagoMovil": 0.0, "cashBs": 0.0}
        ),
        paid=0.0,
    )
    _add_item(session, unpaid)
    session.commit()

    data = client.get(f"/api/reports/center/sales?report=payments&{PARAMS}").json()
    assert data["totals"]["amount"] == 116.0
    assert [row["method"] for row in data["rows"]] == ["CASH_USD"]
    assert data["rows"][0]["amount"] == 116.0
    assert _kpi(data, "collected") == 116.0
    assert all("PAGO_MIXTO" != row["method"] for row in data["rows"])


def test_payment_report_deducts_partial_refund_returned_paid(client, session):
    order = _make_order(session, "PAY-PARTIAL-REFUND-1")
    _add_item(session, order)
    session.add(OrderRefundRecord(
        order_id=order.id,
        refund_amount_usd=20.0,
        returned_paid_usd=20.0,
        reversed_debt_usd=0.0,
        created_by="tester",
        created_at=datetime(2026, 12, 10, 13, 0),
    ))
    session.commit()

    data = client.get(f"/api/reports/center/sales?report=payments&{PARAMS}").json()
    assert data["totals"]["amount"] == 96.0
    assert data["rows"][0]["amount"] == 96.0
    assert _kpi(data, "collected") == 96.0


def test_report_analysis_cost_uses_sale_quantity_not_base_quantity(client, session):
    order = _make_order(session, "COST-BOX-1")
    item = _add_item(session, order, cost=100.0)
    # 一行箱装：cost_price_usd 是“每销售单位”成本；base_quantity=288 不能乘上去。
    item.quantity = 1
    item.base_quantity = 288
    item.subtotal_usd = 100.0
    item.base_subtotal_usd = 100.0
    item.tax_subtotal_usd = 16.0
    session.add(item)
    session.commit()

    data = client.get(f"/api/reports/center/sales?report=products&mode=detallado&{PARAMS}").json()
    assert data["rows"][0]["cost"] == 100.0
    assert data["rows"][0]["profit"] == 0.0
    assert data["totals"]["cost"] == 100.0


def test_low_stock_filter_matches_summary_definition(client, session):
    session.add_all(
        [
            Product(code="LOW-1", name="Low", stock=2, min_stock=5, price=10, cost_price=5),
            Product(code="OUT-1", name="Out", stock=0, min_stock=5, price=10, cost_price=5),
            Product(code="NORM-1", name="Normal", stock=20, min_stock=5, price=10, cost_price=5),
        ]
    )
    session.commit()
    inv = client.get(f"/api/reports/center/inventory?stock_status=low&{PARAMS}").json()
    assert inv["total"] == 1
    assert inv["rows"][0]["code"] == "LOW-1"
    summary = client.get(f"/api/reports/center/summary?{PARAMS}").json()["summary"]
    assert summary["low_stock"] == 1


def test_sellers_total_avg_ticket_is_weighted_not_sum_of_averages(client, session):
    first = _make_order(session, "SELL-A-1", operator="A")
    second = _make_order(session, "SELL-A-2", operator="A")
    third = _make_order(session, "SELL-B-1", operator="B")
    for order in (first, second, third):
        _add_item(session, order, cost=20.0)
    session.commit()
    data = client.get(f"/api/reports/center/sales?report=sellers&{PARAMS}").json()
    assert len(data["rows"]) == 2
    assert data["totals"]["avg_ticket"] == 116.0
    assert _kpi(data, "avg_ticket") == 116.0


def test_cash_reports_skip_open_and_include_last_minute(client, session):
    closed = CashRegisterSession(
        closed_at="2026-12-10 23:59:30",
        operator="cashier",
        bcv_rate_snapshot=10.0,
        total_revenue_usd=50.0,
        status="CLOSED",
    )
    open_session = CashRegisterSession(
        closed_at="2026-12-10 12:00:00",
        operator="cashier",
        bcv_rate_snapshot=10.0,
        total_revenue_usd=0.0,
        status="OPEN",
    )
    session.add_all([closed, open_session])
    session.commit()
    session.refresh(closed)

    cash = client.get(f"/api/reports/center/cash?{PARAMS}").json()
    assert cash["total"] == 1
    assert cash["rows"][0]["id"] == closed.id
    summary = client.get(f"/api/reports/center/summary?{PARAMS}").json()["summary"]
    assert summary["cash_sessions"] == 1
    daily = client.get(f"/api/reports/center/cash?report=daily&{PARAMS}").json()
    assert daily["total"] == 1
    assert daily["rows"][0]["sessions"] == 1


def test_multi_report_export_orders_and_sessions_does_not_raise(client, session):
    order = _make_order(session, "MULTI-ORD-1")
    _add_item(session, order, cost=20.0)
    session.add(
        CashRegisterSession(
            closed_at="2026-12-10 18:00:00",
            operator="cashier",
            bcv_rate_snapshot=10.0,
            total_revenue_usd=116.0,
        )
    )
    session.commit()
    res = client.get(
        f"/api/export/reportes?reports=sales:orders,cash:sessions&format=xlsx&{PARAMS}"
    )
    assert res.status_code == 200, res.text
    wb = load_workbook(io.BytesIO(res.content))
    assert wb.sheetnames


def test_inventory_drill_totals_reconcile_without_cost_permission(session):
    product = Product(code="DRL-1", name="Drill", stock=9, price=10, cost_price=5)
    session.add(product)
    session.flush()
    for tx_type, qty in (("IN", 10), ("OUT", 3), ("REFUND", 2)):
        session.add(
            InventoryTransaction(
                part_id=product.id,
                part_code=product.code,
                part_name=product.name,
                type=tx_type,
                quantity=qty,
                unit_price=10.0,
                total_amount=10.0 * qty,
                customer_or_supplier="test",
            )
        )
    session.commit()
    data = get_product_movements(session, product.id)
    assert data["total_in"] == 12
    assert data["total_out"] == 3
    assert data["total_in"] - data["total_out"] == 9

    no_cost = get_product_movements(session, product.id, include_costs=False)
    assert no_cost["total_in"] == 12
    assert no_cost["total_out"] == 3
    assert "unit_price" not in no_cost["rows"][0]


def test_financial_analytics_excludes_voided_expenses(client, session):
    session.add_all(
        [
            Expense(
                category="X", description="live", amount=20.0, currency="USD",
                exchange_rate=1.0, payment_method="Cash_USD", expense_date=DAY,
            ),
            Expense(
                category="X", description="void", amount=50.0, currency="USD",
                exchange_rate=1.0, payment_method="Cash_USD", expense_date=DAY,
                voided_at=datetime(2026, 12, 10, 15, 0),
            ),
        ]
    )
    session.commit()
    data = client.get("/api/financial/analytics").json()
    assert data["total_expenses_usd"] == 20.0


def test_purchase_report_displays_venezuela_local_date(client, session):
    supplier = Supplier(name="FIX Supplier")
    session.add(supplier)
    session.flush()
    session.add(
        PurchaseOrder(
            po_no="FIX-PO-LATE",
            supplier_id=supplier.id,
            status="PARTIALLY_RECEIVED",
            total_amount_usd=50.0,
            received_amount_usd=0.0,
            paid_amount_usd=0.0,
            payment_status="UNPAID",
            payment_terms_days=15,
            items_json="[]",
            created_at=datetime(2026, 11, 19, 2, 0),
        )
    )
    session.commit()
    data = client.get(
        "/api/reports/center/purchases?start_date=2026-11-18&end_date=2026-11-18"
    ).json()
    assert data["total"] == 1
    assert data["rows"][0]["created_at"].startswith("2026-11-18")
