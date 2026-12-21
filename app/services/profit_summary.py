"""统一利润口径：销售净额、销货成本、日常支出、工资与净利润。

所有对外展示（Resumen / Finanzas / Reportes / 导出）都从这里取数，避免
“含税总额 / 净额”和“是否扣工资”各自为政。
"""

from __future__ import annotations

from datetime import date, datetime, timedelta
from decimal import Decimal

from sqlalchemy import case, func
from sqlmodel import Session, select

from app.models import (
    Expense,
    Order,
    OrderItem,
    OrderRefundLine,
    OrderRefundRecord,
    PayrollCost,
    PayrollPeriod,
)
from app.services.margin import markup_pct
from app.services.order_money import order_collected_expr
from app.services.payroll_dedupe import legacy_expense_covered, posted_cost_ranges
from app.services.refund_math import refund_breakdown


def compute_profit_summary(session: Session, start: date, end: date) -> dict:
    """按委内瑞拉业务日区间计算唯一口径的利润汇总。

    - revenue_net：订单 base_amount_usd（不含 IVA / IGTF）
    - collected：订单实际已收（paid_amount_usd，老单按实收/PAID 回退）
    - avg_ticket：revenue_net / 订单数，不把未收到的赊账算作客单实收
    - gross_profit：revenue_net - 销货成本
    - operating_expenses：非工资类日常支出
    - payroll：已入账工资成本 + 未被工资期间覆盖的历史工资支出
    - expenses：operating_expenses + payroll（兼容旧页面“总支出”）
    - net_profit：gross_profit - expenses
    """
    start_dt = datetime.combine(start, datetime.min.time())
    end_dt = datetime.combine(end + timedelta(days=1), datetime.min.time())

    # 只计入 COMPLETED，以及存在退款记录的 REFUNDED 订单（历史无退款记录的
    # REFUNDED 单保持排除）。退款统一按发生日全额冲减，这样：
    # - 同日整单退款：+销售额 -退款 = 0，不会重复扣减；
    # - 跨日整单退款：昨日销售不被悄悄抹掉，今日按退款发生日冲减（与班次对齐）。
    has_refund_record = select(OrderRefundRecord.id).where(
        OrderRefundRecord.order_id == Order.id
    ).exists()
    active_sales_filter = (
        (Order.status == "COMPLETED")
        | ((Order.status == "REFUNDED") & has_refund_record)
    )

    order_agg = session.exec(
        select(
            func.coalesce(
                func.sum(case((Order.status == "COMPLETED", 1), else_=0)), 0
            ),
            func.coalesce(func.sum(Order.base_amount_usd), 0.0),
            func.coalesce(func.sum(Order.tax_amount_usd), 0.0),
            func.coalesce(func.sum(Order.igtf_amount_usd), 0.0),
            func.coalesce(func.sum(order_collected_expr()), 0.0),
        )
        .where(active_sales_filter)
        .where(Order.created_at >= start_dt, Order.created_at < end_dt)
    ).one()
    order_count = int(order_agg[0] or 0)
    revenue_net = float(order_agg[1] or 0.0)
    tax = float(order_agg[2] or 0.0)
    igtf = float(order_agg[3] or 0.0)
    collected = float(order_agg[4] or 0.0)

    item_agg = session.exec(
        select(
            func.count(OrderItem.id),
            func.coalesce(
                func.sum(
                    case(
                        (func.coalesce(OrderItem.cost_price_usd, 0.0) <= 0, 1),
                        else_=0,
                    )
                ),
                0,
            ),
            func.coalesce(
                func.sum(
                    func.coalesce(OrderItem.cost_price_usd, 0.0)
                    * func.coalesce(OrderItem.quantity, 0)
                ),
                0.0,
            ),
        )
        .join(Order, Order.id == OrderItem.order_id)
        .where(active_sales_filter)
        .where(Order.created_at >= start_dt, Order.created_at < end_dt)
    ).one()
    item_count = int(item_agg[0] or 0)
    cost_missing_count = int(item_agg[1] or 0)
    cost = float(item_agg[2] or 0.0)
    cost_coverage_pct = (
        round((item_count - cost_missing_count) / item_count * 100, 2)
        if item_count
        else 100.0
    )

    refund_records = session.exec(
        select(OrderRefundRecord)
        .where(
            OrderRefundRecord.created_at >= start_dt,
            OrderRefundRecord.created_at < end_dt,
        )
    ).all()
    refund_revenue = Decimal("0.00")
    refund_tax = Decimal("0.00")
    refund_igtf = Decimal("0.00")
    refund_collected = Decimal("0.00")
    refund_cost = Decimal("0.00")
    if refund_records:
        # 税拆统一交给 refund_math：按退款数量摊销 IGTF，再按 base/IVA 比例拆分。
        breakdown = refund_breakdown(session, refund_records)
        refund_revenue = breakdown["base"]
        refund_tax = breakdown["tax"]
        refund_igtf = breakdown["igtf"]
        refund_ids = [record.id for record in refund_records]
        refund_lines = session.exec(
            select(OrderRefundLine, OrderItem)
            .join(OrderItem, OrderItem.id == OrderRefundLine.order_item_id)
            .where(OrderRefundLine.refund_id.in_(refund_ids))
        ).all()
        for line, item in refund_lines:
            refund_cost += Decimal(str(item.cost_price_usd or 0)) * Decimal(
                str(line.quantity or 0)
            )
        refund_collected = sum(
            (Decimal(str(record.returned_paid_usd or 0)) for record in refund_records),
            Decimal("0.00"),
        )
    # 不再用 max(0) 截断：跨日退款归到退款发生日，当天可能没有销售，
    # 截断会把整笔退款从利润表里吞掉（班次汇总/7 日趋势允许负数）。
    revenue_net = round(float(revenue_net) - float(refund_revenue), 2)
    tax = round(float(tax) - float(refund_tax), 2)
    igtf = round(float(igtf) - float(refund_igtf), 2)
    collected = round(float(collected) - float(refund_collected), 2)
    cost = round(float(cost) - float(refund_cost), 2)

    operating_expenses = 0.0
    for expense in session.exec(
        select(Expense)
        .where(Expense.expense_date >= start.isoformat())
        .where(Expense.expense_date <= end.isoformat())
        .where(Expense.voided_at.is_(None))
        .where(Expense.is_payroll_legacy == False)  # noqa: E712
    ).all():
        amount = float(expense.amount or 0.0)
        if (expense.currency or "USD").upper() == "USD":
            operating_expenses += amount
        else:
            operating_expenses += amount / (float(expense.exchange_rate or 1.0) or 1.0)

    legacy_payroll = 0.0
    covered_ranges = posted_cost_ranges(session)
    for expense in session.exec(
        select(Expense)
        .where(Expense.expense_date >= start.isoformat())
        .where(Expense.expense_date <= end.isoformat())
        .where(Expense.voided_at.is_(None))
        .where(Expense.is_payroll_legacy == True)  # noqa: E712
    ).all():
        if legacy_expense_covered(expense.expense_date, covered_ranges):
            continue
        amount = float(expense.amount or 0.0)
        if (expense.currency or "USD").upper() == "USD":
            legacy_payroll += amount
        else:
            legacy_payroll += amount / (float(expense.exchange_rate or 1.0) or 1.0)

    # 工资期间与报表区间按重叠天数分摊（审计批次1 F12）：
    # 查「本周/本月前10天」不再把整个月工资整期计入。
    posted_payroll = 0.0
    post_rows = session.exec(
        select(PayrollCost, PayrollPeriod)
        .join(PayrollPeriod, PayrollPeriod.id == PayrollCost.period_id)
        .where(PayrollCost.status == "POSTED")
        .where(PayrollPeriod.period_end >= start.isoformat())
        .where(PayrollPeriod.period_start <= end.isoformat())
    ).all()
    for cost_row, period in post_rows:
        try:
            p_start = date.fromisoformat(period.period_start)
            p_end = date.fromisoformat(period.period_end)
        except (TypeError, ValueError):
            continue
        total_days = (p_end - p_start).days + 1
        if total_days <= 0:
            continue
        overlap_start = max(p_start, start)
        overlap_end = min(p_end, end)
        overlap_days = max(0, (overlap_end - overlap_start).days + 1)
        posted_payroll += float(cost_row.total_cost_usd or 0.0) * overlap_days / total_days

    payroll = posted_payroll + legacy_payroll
    expenses = operating_expenses + payroll

    # 成本未录全时利润数字是误导性的：直接不产出毛利/净利（审计批次1 F5）。
    # 有销售（revenue_net > 0）却没有任何成本才算缺成本；净额为负的
    # 纯退款日不能再被误判为“缺成本”而隐藏亏损。
    cost_incomplete = cost_missing_count > 0 or (revenue_net > 0 and cost <= 0)
    if cost_incomplete:
        gross_profit = None
        net_profit = None
    else:
        gross_profit = revenue_net - cost
        net_profit = gross_profit - expenses
    margin = (
        0.0
        if revenue_net <= 0
        else None
        if cost_incomplete
        else markup_pct(revenue_net, cost)
    )

    return {
        "revenue_net": round(revenue_net, 2),
        "revenue_total": round(revenue_net + tax, 2),
        "revenue_total_with_igtf": round(revenue_net + tax + igtf, 2),
        "tax": round(tax, 2),
        "igtf": round(igtf, 2),
        "collected": round(collected, 2),
        "cost": round(cost, 2),
        "gross_profit": round(gross_profit, 2) if gross_profit is not None else None,
        "operating_expenses": round(operating_expenses, 2),
        "payroll": round(payroll, 2),
        "posted_payroll": round(posted_payroll, 2),
        "legacy_payroll": round(legacy_payroll, 2),
        "expenses": round(expenses, 2),
        "net_profit": round(net_profit, 2) if net_profit is not None else None,
        "margin": round(margin, 2) if margin is not None else None,
        "cost_missing_count": cost_missing_count,
        "cost_coverage_pct": cost_coverage_pct,
        "cost_incomplete": cost_incomplete,
        "orders": order_count,
        "avg_ticket": round(revenue_net / order_count, 2) if order_count else 0.0,
    }
