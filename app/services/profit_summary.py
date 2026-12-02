"""统一利润口径：销售净额、销货成本、日常支出、工资与净利润。

所有对外展示（Resumen / Finanzas / Reportes / 导出）都从这里取数，避免
“含税总额 / 净额”和“是否扣工资”各自为政。
"""

from __future__ import annotations

from datetime import date, datetime, timedelta

from sqlalchemy import case, func
from sqlmodel import Session, select

from app.models import (
    Expense,
    Order,
    OrderItem,
    PayrollCost,
    PayrollPeriod,
)
from app.services.margin import markup_pct
from app.services.order_money import order_collected_expr
from app.services.payroll_dedupe import legacy_expense_covered, posted_cost_ranges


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

    order_agg = session.exec(
        select(
            func.count(Order.id),
            func.coalesce(func.sum(Order.base_amount_usd), 0.0),
            func.coalesce(func.sum(Order.tax_amount_usd), 0.0),
            func.coalesce(func.sum(Order.igtf_amount_usd), 0.0),
            func.coalesce(func.sum(order_collected_expr()), 0.0),
        )
        .where(Order.status == "COMPLETED")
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
        .where(Order.status == "COMPLETED")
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

    operating_expenses = 0.0
    for expense in session.exec(
        select(Expense)
        .where(Expense.expense_date >= start.isoformat())
        .where(Expense.expense_date <= end.isoformat())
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
        .where(Expense.is_payroll_legacy == True)  # noqa: E712
    ).all():
        if legacy_expense_covered(expense.expense_date, covered_ranges):
            continue
        amount = float(expense.amount or 0.0)
        if (expense.currency or "USD").upper() == "USD":
            legacy_payroll += amount
        else:
            legacy_payroll += amount / (float(expense.exchange_rate or 1.0) or 1.0)

    posted_payroll = float(
        session.exec(
            select(func.coalesce(func.sum(PayrollCost.total_cost_usd), 0.0))
            .join(PayrollPeriod, PayrollPeriod.id == PayrollCost.period_id)
            .where(PayrollCost.status == "POSTED")
            .where(PayrollPeriod.period_end >= start.isoformat())
            .where(PayrollPeriod.period_start <= end.isoformat())
        ).one()
        or 0.0
    )
    payroll = posted_payroll + legacy_payroll
    expenses = operating_expenses + payroll

    gross_profit = revenue_net - cost
    net_profit = gross_profit - expenses
    margin = (
        0.0
        if revenue_net <= 0
        else None
        if cost_missing_count > 0 or cost <= 0
        else markup_pct(revenue_net, cost)
    )

    return {
        "revenue_net": round(revenue_net, 2),
        "revenue_total": round(revenue_net + tax, 2),
        "tax": round(tax, 2),
        "igtf": round(igtf, 2),
        "collected": round(collected, 2),
        "cost": round(cost, 2),
        "gross_profit": round(gross_profit, 2),
        "operating_expenses": round(operating_expenses, 2),
        "payroll": round(payroll, 2),
        "posted_payroll": round(posted_payroll, 2),
        "legacy_payroll": round(legacy_payroll, 2),
        "expenses": round(expenses, 2),
        "net_profit": round(net_profit, 2),
        "margin": round(margin, 2) if margin is not None else None,
        "cost_missing_count": cost_missing_count,
        "cost_coverage_pct": cost_coverage_pct,
        "orders": order_count,
        "avg_ticket": round(revenue_net / order_count, 2) if order_count else 0.0,
    }
