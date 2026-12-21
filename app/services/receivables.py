"""应收逾期看板：按客户汇总未结销售单，供收银/老板"今天该收谁的钱"。

口径（与 POS 结账一致，见 docs/ARCHITECTURE.md「赊账」）：
- 未结：`payment_status != PAID` 且 `total_usd > paid_amount_usd`
- 逾期：`due_date` 早于业务日（委内瑞拉）
- 金额一律 USD；`days_overdue` 按业务日差计算，跨时区不会差一天
"""

from __future__ import annotations

from datetime import date, datetime, time, timedelta
from typing import Optional

from sqlalchemy import func
from sqlmodel import Session, select

from app.models import Client, Order, OrderRefundRecord

_VE_TZ_HINT = "America/Caracas"


def business_today() -> date:
    """业务日：委内瑞拉时区的今天（与 Order.created_at 同口径）。"""
    from zoneinfo import ZoneInfo

    return datetime.now(ZoneInfo(_VE_TZ_HINT)).date()


def _open_orders(session: Session, as_of: date, include_not_due: bool = False) -> list[Order]:
    # 审计批次1 F7：NULL/小写 payment_status 不得被 SQL 三值逻辑吞掉；
    # 无到期日的未结单也必须出现在应收总额里（逾期判断单独按 due_date 做）。
    stmt = select(Order).where(
        func.coalesce(func.upper(Order.payment_status), "") != "PAID",
        Order.status.notin_(["REFUNDED", "CANCELLED", "OPENING"]),
    )
    if not include_not_due:
        stmt = stmt.where(Order.due_date.is_not(None))
        stmt = stmt.where(Order.due_date < datetime.combine(as_of, time.min))
    stmt = stmt.order_by(Order.due_date)
    return list(session.exec(stmt).all())


def overdue_summary(
    session: Session,
    as_of: Optional[date] = None,
) -> dict:
    """按客户聚合逾期单，返回可直接喂给前端看板的结构。"""
    today = as_of or business_today()
    orders = _open_orders(session, today)
    all_open = _open_orders(session, today, include_not_due=True)

    order_ids = [o.id for o in all_open]
    refund_debt = {}
    if order_ids:
        for record in session.exec(
            select(OrderRefundRecord).where(OrderRefundRecord.order_id.in_(order_ids))
        ).all():
            refund_debt[record.order_id] = refund_debt.get(record.order_id, 0.0) + float(
                record.reversed_debt_usd or 0
            )

    client_ids = {o.client_id for o in orders if o.client_id}
    clients = {
        c.id: c for c in session.exec(select(Client).where(Client.id.in_(client_ids))).all()
    } if client_ids else {}

    groups: dict = {}
    for order in orders:
        outstanding = round(
            float(order.total_usd)
            - float(order.paid_amount_usd or 0)
            - float(refund_debt.get(order.id, 0.0)),
            2,
        )
        if outstanding <= 0.009:
            continue
        key = order.client_id or f"name:{order.client_name}"
        bucket = groups.setdefault(
            key,
            {
                "client_id": order.client_id,
                "client_name": order.client_name,
                "phone": "",
                "credit_limit": 0.0,
                "debt": 0.0,
                "overdue_amount": 0.0,
                "oldest_due": None,
                "max_days_overdue": 0,
                "orders": [],
            },
        )
        due = order.due_date.date() if hasattr(order.due_date, "date") else today
        days = max(0, (today - due).days)
        bucket["overdue_amount"] = round(bucket["overdue_amount"] + outstanding, 2)
        bucket["max_days_overdue"] = max(bucket["max_days_overdue"], days)
        if bucket["oldest_due"] is None or due.isoformat() < bucket["oldest_due"]:
            bucket["oldest_due"] = due.isoformat()
        bucket["orders"].append(
            {
                "order_id": order.id,
                "order_no": order.order_no,
                "created_at": order.created_at.strftime("%Y-%m-%d") if order.created_at else "",
                "due_date": due.isoformat(),
                "days_overdue": days,
                "total_usd": round(float(order.total_usd), 2),
                "paid_usd": round(float(order.paid_amount_usd or 0), 2),
                "outstanding_usd": outstanding,
                "payment_status": order.payment_status,
            }
        )

    for key, bucket in groups.items():
        client = clients.get(bucket["client_id"]) if bucket["client_id"] else None
        if client:
            bucket["phone"] = (client.phone or "").strip()
            bucket["credit_limit"] = float(client.credit_limit or 0)
            bucket["debt"] = float(client.debt or 0)
        bucket["orders"].sort(key=lambda row: row["due_date"])

    rows = sorted(
        groups.values(),
        key=lambda b: (-b["max_days_overdue"], -b["overdue_amount"], b["client_name"] or ""),
    )

    total_receivable = 0.0
    for order in all_open:
        total_receivable += (
            float(order.total_usd)
            - float(order.paid_amount_usd or 0)
            - float(refund_debt.get(order.id, 0.0))
        )

    return {
        "as_of": today.isoformat(),
        "total_receivable_usd": round(max(total_receivable, 0.0), 2),
        "total_overdue_usd": round(sum(b["overdue_amount"] for b in rows), 2),
        "clients_count": len(rows),
        "orders_count": sum(len(b["orders"]) for b in rows),
        "clients": rows,
    }
