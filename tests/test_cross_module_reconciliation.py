"""跨模块对账审计修复回归测试。"""

from datetime import datetime, timedelta
from decimal import Decimal

from sqlmodel import Session

from app.models import (
    Client,
    Order,
    OrderItem,
    OrderRefundLine,
    OrderRefundRecord,
    _VENEZUELA_TZ,
)
from app.services.profit_summary import compute_profit_summary
from app.services.receivables import business_today, overdue_summary
from app.services.refund_math import refund_breakdown
from app.services.report_analysis import _payment_rows
from app.services.shift_summary import compute_period_summary


def test_cross_day_full_refund_preserves_yesterday_and_deducts_today(session: Session):
    today = business_today()
    yesterday = today - timedelta(days=1)

    order = Order(
        order_no="REC-CROSS-1",
        client_name="Cliente",
        operator="qa",
        payment_method="Cash_USD",
        base_amount_usd=100.0,
        tax_amount_usd=16.0,
        igtf_amount_usd=3.0,
        total_usd=119.0,
        total_bs=1190.0,
        bcv_rate=10.0,
        paid_amount_usd=119.0,
        paid_at_sale_usd=119.0,
        status="REFUNDED",
        payment_status="PAID",
        created_at=datetime.combine(yesterday, datetime.min.time()) + timedelta(hours=10),
    )
    session.add(order)
    session.flush()
    item = OrderItem(
        order_id=order.id,
        code="REC-SKU-1",
        name="Producto",
        quantity=1,
        price_usd=116.0,
        subtotal_usd=116.0,
        base_subtotal_usd=100.0,
        tax_subtotal_usd=16.0,
        cost_price_usd=50.0,
        tax_rate=0.16,
    )
    session.add(item)
    session.flush()

    refund = OrderRefundRecord(
        order_id=order.id,
        refund_amount_usd=119.0,
        returned_paid_usd=119.0,
        reversed_debt_usd=0.0,
        refund_method="Cash_USD",
        refund_bcv_rate=10.0,
        created_by="qa",
        created_at=datetime.combine(today, datetime.min.time()) + timedelta(hours=11),
    )
    session.add(refund)
    session.flush()
    session.add(
        OrderRefundLine(
            refund_id=refund.id,
            order_item_id=item.id,
            code=item.code,
            name=item.name,
            quantity=1,
            base_quantity=1,
            amount_usd=119.0,
        )
    )
    session.commit()

    # 昨日销售额保留（含 IGTF 字段对齐班次与 Z 报告）
    y_sum = compute_profit_summary(session, yesterday, yesterday)
    assert y_sum["revenue_net"] == 100.0
    assert y_sum["revenue_total"] == 116.0
    assert y_sum["revenue_total_with_igtf"] == 119.0
    assert y_sum["cost"] == 50.0

    # 今日若还有另一笔销售，退款必须正常冲减今日，不能被 Order.status == COMPLETED 吞掉
    today_order = Order(
        order_no="REC-TODAY-1",
        client_name="Cliente",
        operator="qa",
        payment_method="Cash_USD",
        base_amount_usd=200.0,
        tax_amount_usd=0.0,
        igtf_amount_usd=0.0,
        total_usd=200.0,
        total_bs=2000.0,
        bcv_rate=10.0,
        paid_amount_usd=200.0,
        paid_at_sale_usd=200.0,
        status="COMPLETED",
        payment_status="PAID",
        created_at=datetime.combine(today, datetime.min.time()) + timedelta(hours=12),
    )
    session.add(today_order)
    session.flush()
    session.add(
        OrderItem(
            order_id=today_order.id,
            code="REC-SKU-2",
            name="Producto 2",
            quantity=1,
            price_usd=200.0,
            subtotal_usd=200.0,
            base_subtotal_usd=200.0,
            tax_subtotal_usd=0.0,
            cost_price_usd=80.0,
            tax_rate=0.0,
        )
    )
    session.commit()

    t_sum = compute_profit_summary(session, today, today)
    assert t_sum["revenue_net"] == 100.0  # 200 - 100
    assert t_sum["cost"] == 30.0  # 80 - 50
    assert t_sum["collected"] == 81.0  # 200 - 119
    assert t_sum["orders"] == 1


def test_receivables_excludes_cancelled_and_opening(session: Session):
    client = Client(name="REC CLI", debt=50.0)
    session.add(client)
    session.flush()

    base_kw = dict(
        client_id=client.id,
        client_name=client.name,
        operator="qa",
        payment_method="Fiado",
        bcv_rate=10.0,
        total_usd=50.0,
        total_bs=500.0,
        paid_amount_usd=0.0,
        paid_at_sale_usd=0.0,
        payment_status="UNPAID",
        created_at=datetime(2026, 12, 1, 10, 0),
        due_date=datetime(2026, 12, 2, 0, 0),
    )
    session.add(Order(order_no="REC-OK", status="COMPLETED", **base_kw))
    session.add(Order(order_no="REC-CAN", status="CANCELLED", **base_kw))
    session.add(Order(order_no="REC-OPEN", status="OPENING", **base_kw))
    session.commit()

    data = overdue_summary(session, as_of=datetime(2026, 12, 10).date())
    assert data["total_receivable_usd"] == 50.0
    assert data["total_overdue_usd"] == 50.0
    assert data["orders_count"] == 1


def test_refund_breakdown_respects_zero_base_subtotal(session: Session):
    order = Order(
        order_no="REC-ZERO-BASE",
        client_name="Cliente",
        operator="qa",
        payment_method="Cash_USD",
        base_amount_usd=0.0,
        tax_amount_usd=16.0,
        igtf_amount_usd=0.0,
        total_usd=16.0,
        total_bs=160.0,
        bcv_rate=10.0,
        status="COMPLETED",
        payment_status="PAID",
        created_at=datetime(2026, 12, 10, 10, 0),
    )
    session.add(order)
    session.flush()
    item = OrderItem(
        order_id=order.id,
        code="REC-ZB-1",
        name="Zero Base Item",
        quantity=1,
        price_usd=16.0,
        subtotal_usd=16.0,
        base_subtotal_usd=0.0,
        tax_subtotal_usd=16.0,
        cost_price_usd=0.0,
        tax_rate=0.16,
    )
    session.add(item)
    session.flush()
    refund = OrderRefundRecord(
        order_id=order.id,
        refund_amount_usd=16.0,
        returned_paid_usd=16.0,
        reversed_debt_usd=0.0,
        created_by="qa",
        created_at=datetime(2026, 12, 10, 11, 0),
    )
    session.add(refund)
    session.flush()
    session.add(
        OrderRefundLine(
            refund_id=refund.id,
            order_item_id=item.id,
            code=item.code,
            name=item.name,
            quantity=1,
            base_quantity=1,
            amount_usd=16.0,
        )
    )
    session.commit()

    parts = refund_breakdown(session, [refund])
    assert parts["base"] == Decimal("0.00")
    assert parts["tax"] == Decimal("16.00")


def test_daily_close_order_status_mode_deducts_partial_refund(session: Session):
    now_ve = datetime(2026, 12, 10, 12, 0)
    order = Order(
        order_no="REC-DC-PART",
        client_name="C",
        operator="U",
        payment_method="Cash_USD",
        total_usd=100.0,
        total_bs=1000.0,
        bcv_rate=10.0,
        base_amount_usd=100.0,
        tax_amount_usd=0.0,
        igtf_amount_usd=0.0,
        paid_at_sale_usd=100.0,
        paid_amount_usd=100.0,
        status="COMPLETED",
        payment_status="PAID",
        created_at=now_ve,
    )
    session.add(order)
    session.flush()
    session.add(
        OrderRefundRecord(
            order_id=order.id,
            refund_amount_usd=25.0,
            returned_paid_usd=25.0,
            reversed_debt_usd=0.0,
            refund_method="Cash_USD",
            refund_bcv_rate=10.0,
            created_by="U",
            created_at=now_ve + timedelta(hours=1),
        )
    )
    session.commit()

    summary = compute_period_summary(
        session,
        start_ve=datetime(2026, 12, 10, 0, 0),
        end_ve=datetime(2026, 12, 11, 0, 0),
        fallback_rate=10.0,
        refund_mode="order_status",
    )
    assert summary["summary"]["total_sales_usd"] == 100.0
    assert summary["summary"]["total_refund_usd"] == 25.0
    assert summary["summary"]["total_refund_base_usd"] == 25.0
    assert summary["expected_cash_drawer"]["cashUsd"] == 75.0


def test_payment_rows_deducts_cross_day_partial_refund(session: Session):
    yesterday_order = Order(
        order_no="REC-PAY-YEST",
        client_name="C",
        operator="U",
        payment_method="Cash_USD",
        total_usd=100.0,
        total_bs=1000.0,
        bcv_rate=10.0,
        base_amount_usd=100.0,
        paid_amount_usd=100.0,
        paid_at_sale_usd=100.0,
        status="COMPLETED",
        payment_status="PAID",
        created_at=datetime(2026, 12, 9, 12, 0),
    )
    today_order = Order(
        order_no="REC-PAY-TODAY",
        client_name="C",
        operator="U",
        payment_method="Cash_USD",
        total_usd=80.0,
        total_bs=800.0,
        bcv_rate=10.0,
        base_amount_usd=80.0,
        paid_amount_usd=80.0,
        paid_at_sale_usd=80.0,
        status="COMPLETED",
        payment_status="PAID",
        created_at=datetime(2026, 12, 10, 12, 0),
    )
    session.add_all([yesterday_order, today_order])
    session.flush()
    refund = OrderRefundRecord(
        order_id=yesterday_order.id,
        refund_amount_usd=20.0,
        returned_paid_usd=20.0,
        reversed_debt_usd=0.0,
        refund_method="Cash_USD",
        refund_bcv_rate=10.0,
        created_by="U",
        created_at=datetime(2026, 12, 10, 14, 0),
    )
    session.add(refund)
    session.commit()

    rows = _payment_rows([today_order], [refund], session=session)
    cash_row = next(r for r in rows if r["method"] == "CASH_USD")
    assert cash_row["amount"] == 60.0


def test_payment_rows_cross_day_full_refund_deducts_refund_day(session):
    yesterday_order = Order(
        order_no="REC-PAY-FULL", client_name="C", operator="U", payment_method="Cash_USD",
        total_usd=100.0, total_bs=1000.0, bcv_rate=10.0, base_amount_usd=100.0,
        paid_amount_usd=100.0, paid_at_sale_usd=100.0, status="REFUNDED",
        payment_status="PAID", created_at=datetime(2026, 12, 9, 12, 0),
    )
    session.add(yesterday_order)
    session.flush()
    refund = OrderRefundRecord(
        order_id=yesterday_order.id, refund_amount_usd=100.0,
        returned_paid_usd=100.0, reversed_debt_usd=0.0,
        refund_method="Cash_USD", refund_bcv_rate=10.0, created_by="U",
        created_at=datetime(2026, 12, 10, 14, 0),
    )
    session.add(refund)
    session.commit()
    # 今天没有新销售，只有昨天订单的跨日整单退款：付款渠道应为 -100。
    rows = _payment_rows([], [refund], session=session)
    cash_row = next(r for r in rows if r["method"] == "CASH_USD")
    assert cash_row["amount"] == -100.0


def test_profit_summary_cross_day_refund_only_day_is_negative(session):
    yesterday_order = Order(
        order_no="REC-PROFIT-FULL", client_name="C", operator="U", payment_method="Cash_USD",
        total_usd=100.0, total_bs=1000.0, bcv_rate=10.0, base_amount_usd=100.0,
        paid_amount_usd=100.0, paid_at_sale_usd=100.0, status="REFUNDED",
        payment_status="PAID", created_at=datetime(2026, 12, 9, 12, 0),
    )
    session.add(yesterday_order)
    session.flush()
    item = OrderItem(
        order_id=yesterday_order.id, code="REC-PF-1", name="Producto",
        quantity=1, price_usd=100.0, subtotal_usd=100.0, base_subtotal_usd=100.0,
        tax_subtotal_usd=0.0, cost_price_usd=40.0, tax_rate=0.0,
    )
    session.add(item)
    session.flush()
    refund = OrderRefundRecord(
        order_id=yesterday_order.id, refund_amount_usd=100.0,
        returned_paid_usd=100.0, reversed_debt_usd=0.0,
        refund_method="Cash_USD", refund_bcv_rate=10.0, created_by="U",
        created_at=datetime(2026, 12, 10, 14, 0),
    )
    session.add(refund)
    session.flush()
    session.add(OrderRefundLine(
        refund_id=refund.id, order_item_id=item.id, code=item.code, name=item.name,
        quantity=1, base_quantity=1, amount_usd=100.0,
    ))
    session.commit()

    day = compute_profit_summary(session, datetime(2026, 12, 10).date(), datetime(2026, 12, 10).date())
    assert day["revenue_net"] == -100.0
    assert day["cost"] == -40.0
    assert day["collected"] == -100.0
    assert day["gross_profit"] == -60.0
    assert day["cost_incomplete"] is False


def test_dashboard_same_day_full_refund_does_not_leave_fake_loss(session, client):
    now_ve = datetime.now(_VENEZUELA_TZ).replace(tzinfo=None)
    order = Order(
        order_no="REC-DASH-FULL", client_name="C", operator="U", payment_method="Cash_USD",
        total_usd=116.0, total_bs=1160.0, bcv_rate=10.0, base_amount_usd=100.0,
        tax_amount_usd=16.0, igtf_amount_usd=0.0, paid_amount_usd=116.0,
        paid_at_sale_usd=116.0, status="REFUNDED", payment_status="PAID",
        created_at=now_ve,
    )
    session.add(order)
    session.flush()
    item = OrderItem(
        order_id=order.id, code="REC-DASH-1", name="Producto", quantity=1,
        price_usd=116.0, subtotal_usd=116.0, base_subtotal_usd=100.0,
        tax_subtotal_usd=16.0, cost_price_usd=40.0, tax_rate=0.16,
    )
    session.add(item)
    session.flush()
    refund = OrderRefundRecord(
        order_id=order.id, refund_amount_usd=116.0, returned_paid_usd=116.0,
        reversed_debt_usd=0.0, refund_method="Cash_USD", refund_bcv_rate=10.0,
        created_by="U", created_at=now_ve,
    )
    session.add(refund)
    session.flush()
    session.add(OrderRefundLine(
        refund_id=refund.id, order_item_id=item.id, code=item.code, name=item.name,
        quantity=1, base_quantity=1, amount_usd=116.0,
    ))
    session.commit()

    res = client.get("/api/dashboard/stats")
    assert res.status_code == 200, res.text
    data = res.json()
    assert data["todayNetSalesUSD"] == 0.0
    assert data["todayProfitUSD"] in (0.0, 0)  # 不该残留 -100 的虚假亏损
