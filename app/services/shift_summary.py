"""班次 / 日结资金汇总。

同一套汇总同时服务：
- 旧版 GET /api/reports/daily-close?date=：按自然日、订单状态退款口径
- 新版班次关班：按开班窗口、退款记录口径，含期初备用金与现金流动

原则：
- 销售渠道优先用订单真实 payment_splits；旧单按支付方式 + 实收金额兜底
- 回款用原币 + 当时汇率快照，不拿今天汇率回算历史
- 退款按退款发生时间入班次，只把真正退给客户的钱从钱箱扣掉
"""
from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from typing import Optional

from sqlalchemy import and_, or_
from sqlmodel import Session, select

from app.models import (
    CashMovement,
    CashRegisterSession,
    ClientPaymentRecord,
    Expense,
    PayrollPayment,
    Order,
    OrderRefundRecord,
)
from app.services.payment_channels import parse_custom_split_key
from app.services.refund_math import refund_breakdown

CHANNEL_KEYS = (
    "cashUsd",
    "cashBs",
    "cardPos",
    "biopago",
    "pagoMovil",
    "transfer",
    "zelle",
    "usdt",
    "other",
)
SPLIT_KEYS = ("cashUsd", "cashBs", "cardPos", "biopago", "pagoMovil", "transfer", "zelle", "usdt")
BS_CHANNELS = {"cashBs", "cardPos", "biopago", "pagoMovil", "transfer"}


def empty_channels() -> dict[str, float]:
    return {key: 0.0 for key in CHANNEL_KEYS}


def add_to_channel(
    channels: dict[str, float],
    method: str,
    amount_usd: float,
    amount_bs: float = 0.0,
    fallback_rate: float = 1.0,
) -> None:
    m = (method or "").upper()
    if m in ("BS", "VES"):
        channels["cashBs"] += amount_bs or (amount_usd * fallback_rate)
    elif "CASH_USD" in m:
        channels["cashUsd"] += amount_usd
    elif "CASH_BS" in m:
        channels["cashBs"] += amount_bs or (amount_usd * fallback_rate)
    elif "CARD" in m or "POS" in m:
        channels["cardPos"] += amount_bs or (amount_usd * fallback_rate)
    elif "BIOPAGO" in m:
        channels["biopago"] += amount_bs or (amount_usd * fallback_rate)
    elif "PAGO_MOVIL" in m:
        channels["pagoMovil"] += amount_bs or (amount_usd * fallback_rate)
    elif "TRANSFER" in m:
        channels["transfer"] += amount_bs or (amount_usd * fallback_rate)
    elif "ZELLE" in m:
        channels["zelle"] += amount_usd
    elif "USDT" in m:
        channels["usdt"] += amount_usd
    else:
        channels["other"] += amount_usd


def _split_amounts(order) -> dict[str, float]:
    raw = getattr(order, "payment_splits", None)
    if not raw:
        return {}
    try:
        data = json.loads(raw)
    except Exception:
        return {}
    if not isinstance(data, dict):
        return {}
    amounts = {}
    for key, raw_value in data.items():
        if key not in SPLIT_KEYS and parse_custom_split_key(key) is None:
            continue
        try:
            value = float(raw_value or 0)
        except (TypeError, ValueError):
            value = 0
        if value:
            amounts[key] = value
    return amounts


def _apply_order_channels(channels: dict[str, float], order, sign: int, fallback_rate: float) -> None:
    splits = _split_amounts(order)
    if splits:
        rate = float(order.bcv_rate or 0) or fallback_rate or 1.0
        for key, value in splits.items():
            if key in CHANNEL_KEYS:
                channels[key] += sign * value
            else:
                # 自定义渠道（Cashea 等）全部是 Bs 非现金渠道：折算 USD 入 other，
                # 不进入点钞现金抽屉，销售额/支付合计仍能对上。
                channels["other"] += sign * (value / rate if rate else 0.0)
        return

    method = (order.payment_method or "").upper()
    if "FIADO" in method or "CREDIT" in method or "ABONO" in method:
        return

    # 不能因为 status == REFUNDED 就当整单已付款：赊销单退款只是冲欠款
    # (returned_paid_usd=0)，从来没有钱进过渠道。这里只看真实收过的钱。
    paid_usd = float(getattr(order, "paid_at_sale_usd", 0) or 0)
    if abs(paid_usd) < 0.005 and (order.payment_status or "").upper() == "PAID":
        paid_usd = float(getattr(order, "paid_amount_usd", 0) or order.total_usd or 0)
    if abs(paid_usd) < 0.005:
        return
    rate = float(order.bcv_rate or 0) or fallback_rate
    add_to_channel(channels, order.payment_method, sign * paid_usd, sign * paid_usd * rate, fallback_rate)


def _apply_refund_channels(
    channels: dict[str, float],
    order,
    refund_paid_usd: float,
    fallback_rate: float,
    refund_method: str | None = None,
    refund_bcv_rate: float | None = None,
) -> None:
    """只按真正退给客户的金额扣渠道，未付欠款部分不掏现金箱。

    新版退款记录携带实际出款渠道；旧记录没有该字段时才回退到原订单渠道。
    """
    if refund_paid_usd <= 0:
        return
    if refund_method:
        rate = float(refund_bcv_rate or order.bcv_rate or 0) or fallback_rate
        add_to_channel(
            channels,
            refund_method,
            -refund_paid_usd,
            -refund_paid_usd * rate,
            fallback_rate,
        )
        return
    splits = _split_amounts(order)
    if splits:
        rate = float(order.bcv_rate or 0) or fallback_rate
        split_usd = 0.0
        for key, value in splits.items():
            split_usd += (value / rate if rate else 0.0) if key in BS_CHANNELS else value
        if split_usd > 0:
            ratio = min(1.0, refund_paid_usd / split_usd)
            for key, value in splits.items():
                if key in CHANNEL_KEYS:
                    channels[key] -= ratio * value
                else:
                    channels["other"] -= (ratio * value / rate) if rate else 0.0
            return

    method = (order.payment_method or "").upper()
    if "FIADO" in method or "CREDIT" in method or "ABONO" in method:
        # 赊账单原渠道不是现金；退款只能默认按现金退还，至少不会漏扣钱箱。
        channels["cashUsd"] -= refund_paid_usd
        return

    rate = float(order.bcv_rate or 0) or fallback_rate
    add_to_channel(
        channels,
        order.payment_method,
        -refund_paid_usd,
        -refund_paid_usd * rate,
        fallback_rate,
    )


def _apply_repayment_channels(
    channels: dict[str, float],
    record: ClientPaymentRecord,
    fallback_rate: float,
) -> None:
    rate = float(record.bcv_rate or 0) or fallback_rate

    raw_splits = getattr(record, "payment_splits", None)
    if raw_splits:
        try:
            splits = json.loads(raw_splits)
        except Exception:
            splits = None
        if isinstance(splits, list) and splits:
            for item in splits:
                if not isinstance(item, dict):
                    continue
                method = str(item.get("method") or "")
                try:
                    amount = float(item.get("amount") or 0)
                except (TypeError, ValueError):
                    continue
                if amount <= 0:
                    continue
                m = method.upper()
                declared = str(item.get("currency") or "").upper()
                if declared in ("BS", "VES"):
                    is_bs = True
                elif declared in ("USD", "USDT"):
                    is_bs = False
                else:
                    is_bs = (
                        "BS" in m
                        or "VES" in m
                        or "PAGO_MOVIL" in m
                        or "TRANSFER" in m
                    ) and "USD" not in m and "USDT" not in m
                add_to_channel(
                    channels,
                    method,
                    (amount / rate if rate else 0.0) if is_bs else amount,
                    amount if is_bs else amount * rate,
                    fallback_rate,
                )
            return

    method = record.payment_method or ""
    currency = (getattr(record, "original_currency", "USD") or "USD").upper()
    original = float(getattr(record, "original_amount", 0) or 0)
    if original > 0 and currency in ("BS", "VES"):
        add_to_channel(channels, method, (original / rate if rate else 0.0), original, fallback_rate)
        return
    if original > 0 and currency in ("USD", "USDT"):
        add_to_channel(channels, method, original, original * rate, fallback_rate)
        return
    add_to_channel(channels, method, float(record.amount_usd or 0), 0.0, fallback_rate)


def _window_utc(start_ve: datetime, end_ve: datetime) -> tuple[datetime, datetime]:
    # Order/Refund/Expense.created_at 是 VE naive；ClientPaymentRecord 是 UTC naive。
    return start_ve + timedelta(hours=4), end_ve + timedelta(hours=4)


def compute_period_summary(
    session: Session,
    *,
    start_ve: datetime,
    end_ve: datetime,
    fallback_rate: float,
    expense_window: str = "date",  # date | created_at
    refund_mode: str = "order_status",  # order_status | refund_records
    shift_id: Optional[int] = None,
    opening_float_usd: float = 0.0,
    opening_float_bs: float = 0.0,
) -> dict:
    channels = empty_channels()
    start_utc, end_utc = _window_utc(start_ve, end_ve)

    # 1. 销售（毛额，含后来退款的单；CANCELLED / OPENING 除外）
    # 归属优先：挂在班次上的单看 shift_id，不看下边界——关账时间只精确到秒，
    # 同秒成交的单若也走时间窗，重算时会被漏掉（差异恰好等于那张票）。
    # 时间窗只兜底 shift_id 为空的历史单。
    sales_stmt = select(Order).where(
        Order.status.notin_(["CANCELLED", "OPENING"]),
        Order.created_at < end_ve,
    )
    if shift_id is not None:
        sales_stmt = sales_stmt.where(
            or_(
                Order.shift_id == shift_id,
                and_(Order.shift_id.is_(None), Order.created_at >= start_ve),
            )
        )
    else:
        sales_stmt = sales_stmt.where(Order.created_at >= start_ve)
    sales_orders = session.exec(sales_stmt).all()

    total_sales_usd = 0.0
    total_retail_sales_usd = 0.0
    total_wholesale_sales_usd = 0.0
    # 批发信用销售：先按每单挂账额累计，再按本班退款里的 reversed_debt 冲回。
    wholesale_credit_by_order: dict[int, float] = {}
    total_iva_usd = 0.0
    total_igtf_usd = 0.0
    ticket_count = 0
    for order in sales_orders:
        sale_total = float(order.total_usd or 0)
        total_sales_usd += sale_total
        is_wholesale = (order.sale_mode or "detal").strip().lower() == "mayor"
        if is_wholesale:
            total_wholesale_sales_usd += sale_total
            if order.status != "REFUNDED":
                paid_at_sale = float(getattr(order, "paid_at_sale_usd", 0) or 0)
                credit = max(0.0, sale_total - paid_at_sale)
                if credit > 0.005:
                    wholesale_credit_by_order[order.id] = credit
        else:
            total_retail_sales_usd += sale_total
        total_iva_usd += float(order.tax_amount_usd or 0)
        total_igtf_usd += float(order.igtf_amount_usd or 0)
        if order.status != "REFUNDED":
            ticket_count += 1
        _apply_order_channels(channels, order, +1, fallback_rate)

    # 2. 退款：旧版按订单状态；新版按退款发生时间，只扣真正退出去的钱
    total_refund_usd = 0.0
    total_refund_base_usd = 0.0
    refund_records: list[OrderRefundRecord] = []
    if refund_mode == "refund_records":
        refund_stmt = select(OrderRefundRecord).where(
            OrderRefundRecord.created_at < end_ve,
        )
        if shift_id is not None:
            # 只认本班次的退款。未绑定班次的退款不允许再被任一开班窗口
            # “兜底”计入，否则多收银员/跨日时会重复扣现金或漏计。
            # 归属明确就不再卡下边界，同秒关账退款不会掉。
            refund_stmt = refund_stmt.where(OrderRefundRecord.shift_id == shift_id)
        else:
            refund_stmt = refund_stmt.where(OrderRefundRecord.created_at >= start_ve)
        refund_records = session.exec(refund_stmt).all()
        for refund in refund_records:
            total_refund_usd += float(refund.refund_amount_usd or 0)
            order = session.get(Order, refund.order_id)
            if order is not None:
                if (order.sale_mode or "detal").strip().lower() == "mayor":
                    reversed_debt = float(getattr(refund, "reversed_debt_usd", 0) or 0)
                    if reversed_debt > 0:
                        wholesale_credit_by_order[order.id] = max(
                            0.0,
                            wholesale_credit_by_order.get(order.id, 0.0) - reversed_debt,
                        )
                _apply_refund_channels(
                    channels,
                    order,
                    float(refund.returned_paid_usd or 0),
                    fallback_rate,
                    refund_method=getattr(refund, "refund_method", None),
                    refund_bcv_rate=getattr(refund, "refund_bcv_rate", None),
                )
    else:
        refund_stmt = select(Order).where(
            Order.created_at >= start_ve,
            Order.created_at < end_ve,
            Order.status == "REFUNDED",
        )
        for order in session.exec(refund_stmt).all():
            total_refund_usd += float(order.total_usd or 0)
            total_refund_base_usd += float(order.base_amount_usd or 0)
            _apply_order_channels(channels, order, -1, fallback_rate)
        # 兼容旧版日结：同时扣减当日发生的部分退款（原单仍为 COMPLETED）
        partial_refunds = session.exec(
            select(OrderRefundRecord)
            .join(Order, Order.id == OrderRefundRecord.order_id)
            .where(
                Order.status == "COMPLETED",
                OrderRefundRecord.created_at >= start_ve,
                OrderRefundRecord.created_at < end_ve,
            )
        ).all()
        if partial_refunds:
            for refund in partial_refunds:
                total_refund_usd += float(refund.refund_amount_usd or 0)
                order = session.get(Order, refund.order_id)
                if order is not None:
                    if (order.sale_mode or "detal").strip().lower() == "mayor":
                        reversed_debt = float(getattr(refund, "reversed_debt_usd", 0) or 0)
                        if reversed_debt > 0:
                            wholesale_credit_by_order[order.id] = max(
                                0.0,
                                wholesale_credit_by_order.get(order.id, 0.0) - reversed_debt,
                            )
                    _apply_refund_channels(
                        channels,
                        order,
                        float(refund.returned_paid_usd or 0),
                        fallback_rate,
                        refund_method=getattr(refund, "refund_method", None),
                        refund_bcv_rate=getattr(refund, "refund_bcv_rate", None),
                    )
            total_refund_base_usd += float(refund_breakdown(session, partial_refunds)["base"])

    if refund_records:
        total_refund_base_usd = float(refund_breakdown(session, refund_records)["base"])
    total_wholesale_credit_usd = round(sum(wholesale_credit_by_order.values()), 2)
    total_net_sales_usd = round(
        total_sales_usd - total_iva_usd - total_igtf_usd - total_refund_base_usd,
        2,
    )

    # 3. 客户回款
    repayment_stmt = select(ClientPaymentRecord).where(
        ClientPaymentRecord.timestamp < end_utc,
        ClientPaymentRecord.voided_at.is_(None),
    )
    if shift_id is not None:
        shift_row = session.get(CashRegisterSession, shift_id)
        shift_operator = (getattr(shift_row, "operator", "") or "").strip()
        # 历史无班次的回款只算给本人：两个收银员同时开班时，同一笔不能再双算。
        # operator 为空的老数据无法判断归属，宁可不计入，也不重复进两个班次。
        # 归到本班的回款不看下边界，避免关账那一秒收的钱在重算里消失。
        if shift_operator:
            repayment_stmt = repayment_stmt.where(
                or_(
                    ClientPaymentRecord.shift_id == shift_id,
                    and_(
                        ClientPaymentRecord.shift_id.is_(None),
                        ClientPaymentRecord.operator == shift_operator,
                        ClientPaymentRecord.timestamp >= start_utc,
                    ),
                )
            )
        else:
            repayment_stmt = repayment_stmt.where(
                ClientPaymentRecord.shift_id == shift_id
            )
    else:
        repayment_stmt = repayment_stmt.where(
            ClientPaymentRecord.timestamp >= start_utc
        )
    repayments = session.exec(repayment_stmt).all()
    total_repaid_usd = 0.0
    for record in repayments:
        total_repaid_usd += float(record.amount_usd or 0)
        _apply_repayment_channels(channels, record, fallback_rate)

    # 4. 日常开支
    if expense_window == "created_at":
        expense_stmt = select(Expense).where(
            Expense.created_at < end_utc,
            Expense.voided_at.is_(None),
        )
        if shift_id is not None:
            # 只认挂在本班次的支出。shift_id IS NULL 的公司账户支出
            # （Gastos 默认 pay_from_shift=False）绝不能按时间窗落进每个班次，
            # 否则同时在班的两个收银员会把同一笔开支各扣一次。
            expense_stmt = expense_stmt.where(Expense.shift_id == shift_id)
        else:
            expense_stmt = expense_stmt.where(Expense.created_at >= start_utc)
    else:
        start_date = start_ve.strftime("%Y-%m-%d")
        end_date = end_ve.strftime("%Y-%m-%d")
        expense_stmt = select(Expense).where(
            Expense.expense_date >= start_date,
            Expense.expense_date < end_date,
            Expense.voided_at.is_(None),
        )
    expenses = session.exec(expense_stmt).all()

    total_expenses_usd = 0.0
    legacy_payroll_usd = 0.0
    for expense in expenses:
        rate = float(expense.exchange_rate or 0) or fallback_rate
        expense_usd = float(expense.amount or 0)
        if (expense.currency or "USD").upper() not in ("USD", "USDT"):
            expense_usd = expense_usd / rate if rate else 0.0
        if expense.is_payroll_legacy:
            legacy_payroll_usd += expense_usd
        else:
            total_expenses_usd += expense_usd
        expense_bs = (
            -float(expense.amount or 0)
            if (expense.currency or "USD").upper() not in ("USD", "USDT")
            else -expense_usd * rate
        )
        add_to_channel(channels, expense.payment_method, -expense_usd, expense_bs, fallback_rate)

    # 4b. 工资实际付款：只统计已发生的 PayrollPayment，不读工资成本过账。
    # 成本过账只影响 Finanzas 利润表；现金/银行只在这里影响钱箱和渠道。
    start_date = start_ve.strftime("%Y-%m-%d")
    end_date = end_ve.strftime("%Y-%m-%d")
    if expense_window == "created_at":
        payroll_stmt = select(PayrollPayment).where(
            PayrollPayment.created_at < end_utc,
            PayrollPayment.status == "ACTIVE",
        )
    else:
        payroll_stmt = select(PayrollPayment).where(
            PayrollPayment.paid_at < end_date,
            PayrollPayment.status == "ACTIVE",
        )
    if shift_id is not None:
        # 工资付款按班次归属，不看时间窗下边界（同秒关账不能漏）。
        payroll_stmt = payroll_stmt.where(
            PayrollPayment.affects_cash == True,
            PayrollPayment.shift_id == shift_id,
        )
    elif expense_window == "created_at":
        payroll_stmt = payroll_stmt.where(PayrollPayment.created_at >= start_utc)
    else:
        payroll_stmt = payroll_stmt.where(PayrollPayment.paid_at >= start_date)
    payroll_payments = session.exec(payroll_stmt).all()

    total_payroll_usd = legacy_payroll_usd
    for payment in payroll_payments:
        amount = float(payment.amount or 0)
        rate = float(payment.bcv_rate or 0) or fallback_rate
        amount_usd = float(payment.amount_usd or 0)
        if amount_usd <= 0 and rate:
            amount_usd = amount / rate if (payment.currency or "USD").upper() == "VES" else amount
        total_payroll_usd += amount_usd
        amount_bs = amount if (payment.currency or "USD").upper() == "VES" else amount_usd * rate
        add_to_channel(channels, payment.payment_method, -amount_usd, -amount_bs, fallback_rate)

    # total_expenses 只保留日常开支；工资付款单独统计，避免和财务成本混淆。

    # 5. 期初备用金 + 班次现金流动
    channels["cashUsd"] += float(opening_float_usd or 0)
    channels["cashBs"] += float(opening_float_bs or 0)

    movement_summary = {
        "cash_in_usd": 0.0,
        "cash_out_usd": 0.0,
        "cash_in_bs": 0.0,
        "cash_out_bs": 0.0,
        "count": 0,
    }
    if shift_id is not None:
        movements = session.exec(
            select(CashMovement).where(CashMovement.shift_id == shift_id)
        ).all()
        for movement in movements:
            amount = float(movement.amount or 0)
            sign = 1.0 if (movement.movement_type or "").upper() == "CASH_IN" else -1.0
            currency = (movement.currency or "USD").upper()
            movement_summary["count"] += 1
            if currency in ("BS", "VES"):
                channels["cashBs"] += sign * amount
                movement_summary["cash_in_bs" if sign > 0 else "cash_out_bs"] += amount
            else:
                channels["cashUsd"] += sign * amount
                movement_summary["cash_in_usd" if sign > 0 else "cash_out_usd"] += amount

    for key in channels:
        channels[key] = round(channels[key], 2)

    net_revenue = (
        total_sales_usd
        - total_refund_usd
        + total_repaid_usd
        - total_expenses_usd
        - total_payroll_usd
    )
    drawer_usd = round(
        channels["cashUsd"] + (channels["cashBs"] / fallback_rate if fallback_rate else 0),
        2,
    )
    expected_total_usd = round(
        sum(
            (value / fallback_rate if fallback_rate else 0.0) if key in BS_CHANNELS else value
            for key, value in channels.items()
        ),
        2,
    )

    return {
        "date": start_ve.strftime("%Y-%m-%d"),
        "bcv_rate": round(fallback_rate, 4),
        "shift_id": shift_id,
        "summary": {
            "total_sales_usd": round(total_sales_usd, 2),
            "total_retail_sales_usd": round(total_retail_sales_usd, 2),
            "total_wholesale_sales_usd": round(total_wholesale_sales_usd, 2),
            "total_wholesale_credit_usd": round(total_wholesale_credit_usd, 2),
            "total_refund_usd": round(total_refund_usd, 2),
            "total_refund_base_usd": round(total_refund_base_usd, 2),
            "total_net_sales_usd": total_net_sales_usd,
            "total_repaid_usd": round(total_repaid_usd, 2),
            "total_expenses_usd": round(total_expenses_usd, 2),
            "total_payroll_usd": round(total_payroll_usd, 2),
            "net_cash_flow_usd": round(net_revenue, 2),
            "total_iva_usd": round(total_iva_usd, 2),
            "total_igtf_usd": round(total_igtf_usd, 2),
            "ticket_count": ticket_count,
            "opening_float_usd": round(float(opening_float_usd or 0), 2),
            "opening_float_bs": round(float(opening_float_bs or 0), 2),
            "cash_movements": movement_summary,
            "expected_total_usd": expected_total_usd,
            "expected_drawer_usd": drawer_usd,
        },
        "expected_cash_drawer": {
            **channels,
            # 兼容旧前端字段名
            "transferBs": channels["transfer"],
        },
    }
