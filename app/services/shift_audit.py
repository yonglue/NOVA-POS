"""班次审计：签账时落库的数字 vs 按库里单据重算的数字。

只读，不修任何数据。目的不是再算一遍账，而是回答「差出来的这一块钱，从哪张单来」：

1. 渠道对照：签账（system_* 落库值）、重算（compute_period_summary 现在算出来的值）、
   实盘（actual_*）三方并排，差额拆成「签账 vs 重算」和「重算 vs 实盘」两段。
2. 归属分布：每类单据（销售 / 退款 / 回款 / 开支 / 工资付款）在这张班次里
   有多少是「挂在本班」，多少是「没挂班次、只靠时间窗兜底」，多少是「落在关账时刻之后
   却挂在本班」——最后一种会被重算的上边界排除，等于签完字后从账里消失。
3. 异常清单：把上面两类问题翻译成可读的检查项，前端直接列出来。
"""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Callable, Iterable, Optional

from sqlmodel import Session, select

from ..models import (
    CashRegisterSession,
    ClientPaymentRecord,
    Expense,
    Order,
    OrderRefundRecord,
    PayrollPayment,
)
from . import shifts

# 渠道定义：(channels 键, 币种, CashRegisterSession 上的 system_/actual_ 后缀)
CHANNELS = (
    ("cashUsd", "USD", "cash_usd"),
    ("cashBs", "Bs", "cash_bs"),
    ("cardPos", "Bs", "card_pos"),
    ("biopago", "Bs", "biopago"),
    ("pagoMovil", "Bs", "pago_movil"),
    ("transfer", "Bs", "transfer_bs"),
    ("zelle", "USD", "zelle"),
    ("usdt", "USD", "usdt"),
)

# 时间字段口径不同：Order/退款是委内瑞拉本地 naive，回款/开支/工资付款是 UTC naive。
_LOCAL = 0
_UTC = 4


def _window(shift: CashRegisterSession) -> tuple[datetime, datetime]:
    """与 build_shift_summary 完全同一套边界算法，审计不能有第二套口径。"""
    start = shifts.parse_ve(shift.opened_at) or shifts.parse_ve(shift.closed_at) or shifts.now_ve()
    if shift.status == "OPEN":
        end = shifts.now_ve()
    else:
        end = shifts.parse_ve(shift.closed_at) or shifts.now_ve()
    if end <= start:
        end = start + timedelta(minutes=1)
    return start, end


def _bucket(
    rows: Iterable,
    shift_id: int,
    ts: Callable[[object], Optional[datetime]],
    start: datetime,
    end: datetime,
    offset_hours: int,
) -> dict:
    """把一批单据分成：本班、关账后仍挂本班、无归属但落在窗口、别的班次落在窗口。"""
    lower = start + timedelta(hours=offset_hours)
    upper = end + timedelta(hours=offset_hours)
    out = {"owned": [], "owned_after_end": [], "window_only": [], "other_shift": []}
    for row in rows:
        stamp = ts(row)
        rid = getattr(row, "shift_id", None)
        if rid == shift_id:
            # 下边界不看（归属优先），但上边界重算仍会卡：过了关账时刻就等于从账上消失。
            if stamp is not None and stamp >= upper:
                out["owned_after_end"].append(row)
            else:
                out["owned"].append(row)
        elif rid is None:
            if stamp is not None and lower <= stamp < upper:
                out["window_only"].append(row)
        elif stamp is not None and lower <= stamp < upper:
            out["other_shift"].append(row)
    return out


def _amount(rows: Iterable, getter: Callable[[object], float]) -> tuple[int, float]:
    total = 0.0
    count = 0
    for row in rows:
        total += float(getter(row) or 0)
        count += 1
    return count, round(total, 2)


def _expense_usd(expense: Expense, fallback_rate: float) -> float:
    rate = float(expense.exchange_rate or 0) or fallback_rate
    amount = float(expense.amount or 0)
    if (expense.currency or "USD").upper() not in ("USD", "USDT") and rate:
        return amount / rate
    return amount


def _payroll_usd(payment: PayrollPayment, fallback_rate: float) -> float:
    amount_usd = float(payment.amount_usd or 0)
    if amount_usd > 0:
        return amount_usd
    rate = float(payment.bcv_rate or 0) or fallback_rate
    amount = float(payment.amount or 0)
    if (payment.currency or "USD").upper() == "VES" and rate:
        return amount / rate
    return amount


def _doc_no(order: Order) -> str:
    return (
        getattr(order, "fiscal_invoice_no", None)
        or getattr(order, "order_no", None)
        or f"#{order.id}"
    )


def _sample(kind: str, rows: list, amount: Callable[[object], float], stamp: Callable) -> list[dict]:
    out = []
    for row in rows[:5]:
        out.append(
            {
                "kind": kind,
                "id": row.id,
                "doc_no": _doc_no(row) if isinstance(row, Order) else (getattr(row, "reference_no", None) or f"#{row.id}"),
                "at": str(stamp(row) or ""),
                "amount_usd": round(float(amount(row) or 0), 2),
            }
        )
    return out


def build_shift_audit(session: Session, shift: CashRegisterSession) -> dict:
    start, end = _window(shift)
    end_ve = end if shift.status != "OPEN" else None
    summary = shifts.build_shift_summary(session, shift, end_ve=end_ve)
    rate = float(summary.get("bcv_rate") or 0) or 1.0
    channels = summary.get("expected_cash_drawer") or {}
    totals = summary.get("summary") or {}
    closed = shift.status == "CLOSED"

    # ── 1. 渠道三方对照 ────────────────────────────────────────────────
    channel_rows = []
    checks: list[dict] = []
    for key, currency, suffix in CHANNELS:
        booked = round(float(getattr(shift, f"system_{suffix}", 0) or 0), 2)
        recomputed = round(float(channels.get(key, 0) or 0), 2)
        actual = round(float(getattr(shift, f"actual_{suffix}", 0) or 0), 2) if closed else None
        delta_booked = round(recomputed - booked, 2)
        channel_rows.append(
            {
                "key": key,
                "currency": currency,
                "booked": booked,
                "recomputed": recomputed,
                "actual": actual,
                "delta_booked_recomputed": delta_booked,
                "delta_recomputed_actual": round(actual - recomputed, 2) if actual is not None else None,
                "delta_booked_actual": round(actual - booked, 2) if actual is not None else None,
            }
        )
        # system_* 只在关班时写入；OPEN 时 booked=0 不是差异，不能报假告警。
        if closed and abs(delta_booked) > 0.01:
            checks.append(
                {
                    "code": "channel_mismatch",
                    "severity": "danger",
                    "params": {"channel": key, "booked": booked, "recomputed": recomputed},
                }
            )

    # ── 2. 归属分布 ────────────────────────────────────────────────────
    # 取一个够宽的范围：本班的全部 + 窗口内的全部（含别的班次和未挂班次）。
    lower_local, upper_local = start, end
    lower_utc, upper_utc = start + timedelta(hours=_UTC), end + timedelta(hours=_UTC)

    orders = session.exec(
        select(Order).where(
            Order.status.notin_(["CANCELLED", "OPENING"]),
            (Order.shift_id == shift.id) | (Order.created_at.between(lower_local, upper_local)),
        )
    ).all()
    order_b = _bucket(orders, shift.id, lambda r: r.created_at, start, end, _LOCAL)

    refunds = session.exec(
        select(OrderRefundRecord).where(
            (OrderRefundRecord.shift_id == shift.id)
            | (OrderRefundRecord.created_at.between(lower_local, upper_local))
        )
    ).all()
    refund_b = _bucket(refunds, shift.id, lambda r: r.created_at, start, end, _LOCAL)

    payments = session.exec(
        select(ClientPaymentRecord).where(
            ClientPaymentRecord.voided_at.is_(None),
            (ClientPaymentRecord.shift_id == shift.id)
            | (ClientPaymentRecord.timestamp.between(lower_utc, upper_utc)),
        )
    ).all()
    payment_b = _bucket(payments, shift.id, lambda r: r.timestamp, start, end, _UTC)

    expenses = session.exec(
        select(Expense).where(
            Expense.voided_at.is_(None),
            (Expense.shift_id == shift.id)
            | (Expense.created_at.between(lower_utc, upper_utc))
        )
    ).all()
    expense_b = _bucket(expenses, shift.id, lambda r: r.created_at, start, end, _UTC)

    payroll = session.exec(
        select(PayrollPayment).where(
            PayrollPayment.status == "ACTIVE",
            PayrollPayment.affects_cash == True,  # noqa: E712 — SQLModel 需要显式比较
            (PayrollPayment.shift_id == shift.id)
            | (PayrollPayment.created_at.between(lower_utc, upper_utc)),
        )
    ).all()
    payroll_b = _bucket(payroll, shift.id, lambda r: r.created_at, start, end, _UTC)

    def bucket_payload(name: str, bucket: dict, amount: Callable) -> dict:
        return {
            "type": name,
            **{
                key: {
                    "count": _amount(bucket[key], amount)[0],
                    "amount_usd": _amount(bucket[key], amount)[1],
                }
                for key in ("owned", "owned_after_end", "window_only", "other_shift")
            },
        }

    attribution = [
        bucket_payload("sales", order_b, lambda r: r.total_usd),
        bucket_payload("refunds", refund_b, lambda r: r.refund_amount_usd),
        bucket_payload("payments", payment_b, lambda r: r.amount_usd),
        bucket_payload("expenses", expense_b, lambda r: _expense_usd(r, rate)),
        bucket_payload("payroll", payroll_b, lambda r: _payroll_usd(r, rate)),
    ]

    # ── 3. 检查项 ──────────────────────────────────────────────────────
    for bucket_name, bucket, amount, stamp, severity in (
        ("sales", order_b, lambda r: r.total_usd, lambda r: r.created_at, "danger"),
        ("refunds", refund_b, lambda r: r.refund_amount_usd, lambda r: r.created_at, "danger"),
        ("payments", payment_b, lambda r: r.amount_usd, lambda r: r.timestamp, "danger"),
        ("expenses", expense_b, lambda r: _expense_usd(r, rate), lambda r: r.created_at, "warning"),
        ("payroll", payroll_b, lambda r: _payroll_usd(r, rate), lambda r: r.created_at, "warning"),
    ):
        if bucket["owned_after_end"]:
            count, amount_usd = _amount(bucket["owned_after_end"], amount)
            checks.append(
                {
                    "code": "owned_after_boundary",
                    "severity": severity,
                    "params": {"kind": bucket_name, "count": count, "amount_usd": amount_usd},
                }
            )
        if bucket["window_only"]:
            count, amount_usd = _amount(bucket["window_only"], amount)
            checks.append(
                {
                    "code": "no_shift_attribution",
                    "severity": "warning",
                    "params": {"kind": bucket_name, "count": count, "amount_usd": amount_usd},
                }
            )

    booked_revenue = round(float(shift.total_revenue_usd or 0), 2)
    # total_revenue_usd 是毛销售额（total_sales_usd），不是扣掉退款/开支/
    # 回款/工资后的净现金流；两者是不同指标，只能同口径比较。
    recomputed_sales = round(float(totals.get("total_sales_usd") or 0), 2)
    recomputed_net = round(float(totals.get("net_cash_flow_usd") or 0), 2)
    if closed and abs(booked_revenue - recomputed_sales) > 0.01:
        checks.append(
            {
                "code": "revenue_mismatch",
                "severity": "danger",
                "params": {"booked": booked_revenue, "recomputed": recomputed_sales},
            }
        )

    if shift.status == "CLOSING":
        checks.append({"code": "closing_in_progress", "severity": "warning", "params": {}})

    float_usd = round(float(shift.opening_float_usd or 0), 2)
    float_bs = round(float(shift.opening_float_bs or 0), 2)
    if shift.status != "OPEN" and shift.opening_float_pending:
        checks.append({"code": "opening_float_pending", "severity": "warning", "params": {}})

    samples = {
        "owned_after_end": (
            _sample("sales", order_b["owned_after_end"], lambda r: r.total_usd, lambda r: r.created_at)
            + _sample("refunds", refund_b["owned_after_end"], lambda r: r.refund_amount_usd, lambda r: r.created_at)
            + _sample("payments", payment_b["owned_after_end"], lambda r: r.amount_usd, lambda r: r.timestamp)
        ),
        "window_only": (
            _sample("sales", order_b["window_only"], lambda r: r.total_usd, lambda r: r.created_at)
            + _sample("refunds", refund_b["window_only"], lambda r: r.refund_amount_usd, lambda r: r.created_at)
            + _sample("payments", payment_b["window_only"], lambda r: r.amount_usd, lambda r: r.timestamp)
        ),
    }

    return {
        "shift": {
            "id": shift.id,
            "status": shift.status,
            "operator": shift.operator,
            "opened_by": shift.opened_by,
            "closed_by": shift.closed_by,
            "opened_at": shift.opened_at,
            "closed_at": shift.closed_at,
            "opening_float_usd": float_usd,
            "opening_float_bs": float_bs,
            "opening_float_pending": bool(shift.opening_float_pending),
            "difference_reason": shift.difference_reason,
            "notes": shift.notes,
        },
        "window": {
            "start": start.strftime("%Y-%m-%d %H:%M:%S"),
            "end": end.strftime("%Y-%m-%d %H:%M:%S"),
            "rate": round(rate, 4),
        },
        "booked": {
            "total_revenue_usd": booked_revenue,
            "bcv_rate": round(float(shift.bcv_rate_snapshot or 0), 4),
            "base_usd": round(float(shift.total_base_amount_usd or 0), 2),
            "iva_usd": round(float(shift.total_iva_amount_usd or 0), 2),
            "igtf_usd": round(float(shift.total_igtf_amount_usd or 0), 2),
        },
        "recomputed": {
            "net_cash_flow_usd": recomputed_net,
            "total_sales_usd": round(float(totals.get("total_sales_usd") or 0), 2),
            "total_refund_usd": round(float(totals.get("total_refund_usd") or 0), 2),
            "total_repaid_usd": round(float(totals.get("total_repaid_usd") or 0), 2),
            "total_expenses_usd": round(float(totals.get("total_expenses_usd") or 0), 2),
            "total_payroll_usd": round(float(totals.get("total_payroll_usd") or 0), 2),
            "expected_drawer_usd": round(float(totals.get("expected_drawer_usd") or 0), 2),
            "ticket_count": int(totals.get("ticket_count") or 0),
        },
        "channels": channel_rows,
        "attribution": attribution,
        "samples": samples,
        "checks": checks,
    }
