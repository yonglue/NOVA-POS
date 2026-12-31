"""班次流水：把销售、退款、回款、开支、现金流动汇总成可打印的明细行。"""

from datetime import datetime, timedelta
from typing import Optional

from sqlmodel import Session, select

from app.models import (
    CashMovement,
    CashRegisterSession,
    ClientPaymentRecord,
    Expense,
    Order,
    OrderRefundRecord,
)
from app.services import fx
from app.services.shifts import movement_category_label


def _display(dt: Optional[datetime], *, utc: bool = False) -> tuple[str, str]:
    if not dt:
        return "—", ""
    if utc:
        dt = dt + timedelta(hours=4)
    return dt.strftime("%d/%m %H:%M"), dt.strftime("%Y%m%d%H%M")


def _num(value) -> float:
    return float(value or 0)


def build_shift_flow(session: Session, shift: CashRegisterSession) -> dict:
    """返回 {rows, totals, rate}。金额同时给出 USD 与 Bs，退款/开支为负数。"""
    rate = float(getattr(shift, "bcv_rate_snapshot", 0) or 0)
    # 营业中的班次必须跟当前有效汇率走，避免开班时旧快照把当日流水按错误汇率折算。
    if rate <= 0 or getattr(shift, "status", "") == "OPEN":
        rate = float(fx.get_effective_rate(session=session).rate)

    rows = []
    if shift.opening_float_usd or shift.opening_float_bs:
        time_text, sort_key = _display(
            datetime.strptime(shift.opened_at, "%Y-%m-%d %H:%M:%S")
            if shift.opened_at
            else None
        )
        rows.append(
            {
                "time": time_text,
                "sort": sort_key,
                "type": "APERTURA",
                "reference": f"Turno #{shift.id}",
                "detail": "Fondo inicial",
                "operator": shift.operator,
                "usd": _num(shift.opening_float_usd),
                "bs": _num(shift.opening_float_bs),
            }
        )

    orders = session.exec(
        select(Order)
        .where(Order.shift_id == shift.id)
        .where(Order.status.notin_(["CANCELLED", "OPENING"]))
    ).all()
    for order in orders:
        time_text, sort_key = _display(order.created_at)
        client_name = (order.client_name or "").strip()
        if client_name.casefold() in {"consumidor final", "cliente general"}:
            client_name = "Cliente general"
        rows.append(
            {
                "time": time_text,
                "sort": sort_key,
                "type": "VENTA",
                "reference": order.order_no,
                "detail": f"{client_name or 'Cliente general'} · {order.payment_method or '-'}",
                "operator": order.operator or shift.operator,
                "usd": _num(order.total_usd),
                "bs": _num(order.total_bs),
            }
        )

    refunds = session.exec(
        select(OrderRefundRecord).where(OrderRefundRecord.shift_id == shift.id)
    ).all()
    for refund in refunds:
        order = session.get(Order, refund.order_id)
        time_text, sort_key = _display(refund.created_at)
        order_rate = _num(getattr(order, "bcv_rate", 0)) or rate
        rows.append(
            {
                "time": time_text,
                "sort": sort_key,
                "type": "DEVOLUCION",
                "reference": getattr(order, "order_no", f"#{refund.order_id}"),
                "detail": "Reembolso al cliente",
                "operator": getattr(order, "operator", "") or shift.operator,
                # 流水/退款合计按退货金额（refund_amount_usd）展示，与
                # compute_period_summary.total_refund_usd 同口径；不能只看
                # returned_paid_usd——赊销冲欠款的退款它恒为 0。
                "usd": -_num(refund.refund_amount_usd),
                "bs": -_num(refund.refund_amount_usd) * order_rate,
            }
        )

    payments = session.exec(
        select(ClientPaymentRecord).where(
            ClientPaymentRecord.shift_id == shift.id,
            ClientPaymentRecord.voided_at.is_(None),
        )
    ).all()
    for payment in payments:
        time_text, sort_key = _display(payment.timestamp, utc=True)
        original_currency = (payment.original_currency or "USD").upper()
        original_amount = _num(payment.original_amount) or _num(payment.amount_usd)
        rows.append(
            {
                "time": time_text,
                "sort": sort_key,
                "type": "COBRO",
                "reference": payment.client_name or "",
                "detail": f"{payment.payment_method or '-'} · {original_amount:,.2f} {original_currency}",
                "operator": shift.operator,
                "usd": _num(payment.amount_usd),
                "bs": original_amount if original_currency in ("BS", "VES") else 0,
            }
        )

    expenses = session.exec(
        select(Expense).where(
            Expense.shift_id == shift.id,
            Expense.voided_at.is_(None),
        )
    ).all()
    for expense in expenses:
        time_text, sort_key = _display(expense.created_at, utc=True)
        expense_rate = _num(expense.exchange_rate) or rate
        is_usd = (expense.currency or "USD").upper() == "USD"
        amount = _num(expense.amount)
        rows.append(
            {
                "time": time_text,
                "sort": sort_key,
                "type": "GASTO",
                "reference": expense.category or "",
                "detail": expense.description or expense.category or "",
                "operator": expense.created_by or shift.operator,
                "usd": -amount if is_usd else -amount / expense_rate,
                "bs": 0 if is_usd else -amount,
            }
        )

    movements = session.exec(
        select(CashMovement).where(CashMovement.shift_id == shift.id)
    ).all()
    for movement in movements:
        time_text, sort_key = _display(movement.created_at, utc=True)
        sign = 1 if (movement.movement_type or "CASH_IN").upper() == "CASH_IN" else -1
        amount = _num(movement.amount)
        is_bs = (movement.currency or "USD").upper() in ("BS", "VES")
        category_code = (movement.category or "").strip().upper()
        category_label = movement_category_label(category_code) if category_code else ""
        detail = " · ".join(part for part in (category_label, movement.notes) if part)
        rows.append(
            {
                "time": time_text,
                "sort": sort_key,
                "type": "ENTRADA" if sign > 0 else "SALIDA",
                "reference": movement.reference or movement.created_by or "",
                "category": category_code,
                "detail": detail or "Movimiento de efectivo",
                "operator": movement.created_by or shift.operator,
                "usd": 0 if is_bs else sign * amount,
                "bs": sign * amount if is_bs else 0,
            }
        )

    rows.sort(key=lambda row: (row["sort"] or "", row["type"]))

    totals = {
        "sales_usd": sum(r["usd"] for r in rows if r["type"] == "VENTA"),
        "refunds_usd": -sum(r["usd"] for r in rows if r["type"] == "DEVOLUCION"),
        "payments_usd": sum(r["usd"] for r in rows if r["type"] == "COBRO"),
        "expenses_usd": -sum(r["usd"] for r in rows if r["type"] == "GASTO"),
    }
    # Entradas/salidas pueden venir en Bs: convertir a USD para el resumen del pie.
    totals["cash_in_usd"] = sum(
        (r["usd"] if r["usd"] else r["bs"] / rate)
        for r in rows
        if r["type"] == "ENTRADA"
    )
    totals["cash_out_usd"] = sum(
        (abs(r["usd"]) if r["usd"] else abs(r["bs"]) / rate)
        for r in rows
        if r["type"] == "SALIDA"
    )
    return {"rows": rows, "totals": totals, "rate": rate}
