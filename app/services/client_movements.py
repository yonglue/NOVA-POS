"""全局应收流水聚合成查询。

口径：开票赊账 / 下单已付 / 客户还款 / 退货冲欠，跨客户。
页面列表与导出共用同一份筛选逻辑，避免两边口径漂移。
"""

from datetime import date, datetime, timezone
from typing import Optional

from fastapi import HTTPException
from sqlalchemy import and_, false, func, or_
from sqlmodel import Session, select

from app.i18n import t
from app.models import (
    Client,
    ClientPaymentAllocation,
    ClientPaymentRecord,
    Order,
    OrderRefundRecord,
    _VENEZUELA_TZ,
)
from app.services.search import search_clauses


def collect_client_movements(
    session: Session,
    *,
    q: str = "",
    client_id: Optional[int] = None,
    date_from: Optional[str] = None,
    date_to: Optional[str] = None,
    method: Optional[str] = None,
    operator: Optional[str] = None,
    movement_type: Optional[str] = None,
) -> dict:
    """返回筛选后的全部流水、合计与可用筛选项。"""
    needle = (q or "").strip()
    like = f"%{needle}%" if needle else None

    client_ids: set[int] = set()
    matched_order_ids: set[int] = set()
    matched_payment_ids: set[int] = set()

    if needle:
        clauses = search_clauses(Client, needle)
        if clauses:
            client_ids = set(
                session.exec(select(Client.id).where(and_(*clauses))).all()
            )
        matched_order_ids = set(
            session.exec(select(Order.id).where(Order.order_no.ilike(like))).all()
        )
        matched_payment_ids = set(
            session.exec(
                select(ClientPaymentRecord.id).where(
                    ClientPaymentRecord.reference_no.ilike(like)
                )
            ).all()
        )
        # 搜单号时，冲过这张单的还款也要出现，否则「还过这张单」对不上。
        # 注意只按订单 id 收窄，不能把该客户整体带进来：搜 FAC-0002 时
        # 不该把同一客户的其他订单都列出来。
        if matched_order_ids:
            matched_payment_ids |= set(
                session.exec(
                    select(ClientPaymentAllocation.payment_id).where(
                        ClientPaymentAllocation.order_id.in_(matched_order_ids)
                    )
                ).all()
            )

    order_stmt = select(Order).where(Order.status != "CANCELLED")
    pay_stmt = select(ClientPaymentRecord)
    refund_stmt = select(OrderRefundRecord)

    if client_id:
        order_stmt = order_stmt.where(Order.client_id == client_id)
        pay_stmt = pay_stmt.where(ClientPaymentRecord.client_id == client_id)
        refund_stmt = refund_stmt.where(OrderRefundRecord.client_id == client_id)

    if needle:
        order_conds = [Order.client_name.ilike(like)]
        if client_ids:
            order_conds.append(Order.client_id.in_(client_ids))
        if matched_order_ids:
            order_conds.append(Order.id.in_(matched_order_ids))
        order_stmt = order_stmt.where(or_(*order_conds))

        pay_conds = [ClientPaymentRecord.client_name.ilike(like)]
        if client_ids:
            pay_conds.append(ClientPaymentRecord.client_id.in_(client_ids))
        if matched_payment_ids:
            pay_conds.append(ClientPaymentRecord.id.in_(matched_payment_ids))
        pay_stmt = pay_stmt.where(or_(*pay_conds))

        refund_conds = []
        if client_ids:
            refund_conds.append(OrderRefundRecord.client_id.in_(client_ids))
        if matched_order_ids:
            refund_conds.append(OrderRefundRecord.order_id.in_(matched_order_ids))
        refund_stmt = refund_stmt.where(
            or_(*refund_conds) if refund_conds else false()
        )

    orders = session.exec(order_stmt).all()
    payments = session.exec(pay_stmt).all()
    refunds = session.exec(refund_stmt).all()

    # 一次性取涉及到的客户名与单号，避免逐条回查。
    needed_client_ids = (
        {o.client_id for o in orders if o.client_id}
        | {p.client_id for p in payments if p.client_id}
        | {r.client_id for r in refunds if r.client_id}
    )
    client_names = (
        {
            c.id: c.name
            for c in session.exec(
                select(Client).where(Client.id.in_(needed_client_ids))
            ).all()
        }
        if needed_client_ids
        else {}
    )

    needed_order_ids = {o.id for o in orders} | {r.order_id for r in refunds}

    reversed_debt_by_order: dict[int, float] = {}
    for refund in refunds:
        reversed_debt_by_order[refund.order_id] = reversed_debt_by_order.get(
            refund.order_id, 0.0
        ) + float(refund.reversed_debt_usd or 0)
    missing_refund_order_ids = {o.id for o in orders} - {
        r.order_id for r in refunds
    }
    if missing_refund_order_ids:
        for oid, rev_total in session.exec(
            select(
                OrderRefundRecord.order_id,
                func.sum(OrderRefundRecord.reversed_debt_usd),
            )
            .where(OrderRefundRecord.order_id.in_(missing_refund_order_ids))
            .group_by(OrderRefundRecord.order_id)
        ).all():
            reversed_debt_by_order[oid] = float(rev_total or 0)

    def to_utc(value, source_timezone):
        if value.tzinfo is None:
            value = value.replace(tzinfo=source_timezone)
        return value.astimezone(timezone.utc)

    items = []

    def push(entry):
        items.append(entry)

    for order in orders:
        ts = to_utc(order.created_at, _VENEZUELA_TZ)
        unpaid = round(
            max(
                float(order.total_usd or 0)
                - float(order.paid_amount_usd or 0)
                - reversed_debt_by_order.get(order.id, 0.0),
                0.0,
            ),
            2,
        )
        push(
            {
                "id": f"order-{order.id}",
                "type": "ORDER_CHARGE",
                "timestamp": ts.isoformat(),
                "client_id": order.client_id,
                "client_name": order.client_name
                or client_names.get(order.client_id, ""),
                "reference": order.order_no,
                "order_id": order.id,
                "amount_usd": round(order.total_usd or 0, 2),
                "balance_change_usd": round(order.total_usd or 0, 2),
                "bcv_rate": order.bcv_rate,
                "unpaid_usd": unpaid,
                "payment_status": order.payment_status,
            }
        )
        paid_at_sale = round(order.paid_at_sale_usd or 0.0, 2)
        if paid_at_sale > 0:
            push(
                {
                    "id": f"order-paid-{order.id}",
                    "type": "POS_PAYMENT",
                    "timestamp": ts.isoformat(),
                    "client_id": order.client_id,
                    "client_name": order.client_name
                    or client_names.get(order.client_id, ""),
                    "reference": order.order_no,
                    "order_id": order.id,
                    "amount_usd": paid_at_sale,
                    "balance_change_usd": -paid_at_sale,
                    "bcv_rate": order.bcv_rate,
                }
            )

    allocations_by_payment: dict[int, list[dict]] = {}
    alloc_rows = []
    if payments:
        alloc_rows = session.exec(
            select(ClientPaymentAllocation).where(
                ClientPaymentAllocation.payment_id.in_(
                    [p.id for p in payments]
                )
            )
        ).all()
    alloc_order_ids = {row.order_id for row in alloc_rows}
    needed_order_ids |= alloc_order_ids
    order_nos = (
        {
            o.id: o.order_no
            for o in session.exec(
                select(Order).where(Order.id.in_(needed_order_ids))
            ).all()
        }
        if needed_order_ids
        else {}
    )
    for row in alloc_rows:
        allocations_by_payment.setdefault(row.payment_id, []).append(
            {
                "order_id": row.order_id,
                "order_no": order_nos.get(row.order_id, f"ORDER-{row.order_id}"),
                "amount_usd": round(float(row.amount_usd or 0), 2),
            }
        )

    for payment in payments:
        ts = to_utc(payment.timestamp, timezone.utc)
        is_voided = payment.voided_at is not None
        push(
            {
                "id": f"payment-{payment.id}",
                "type": "CLIENT_REPAYMENT",
                "timestamp": ts.isoformat(),
                "client_id": payment.client_id,
                "client_name": payment.client_name
                or client_names.get(payment.client_id, ""),
                "reference": payment.reference_no or f"PAY-{payment.id}",
                "payment_id": payment.id,
                "amount_usd": round(payment.amount_usd, 2),
                "change_usd": round(float(payment.change_usd or 0), 2),
                "change_method": payment.change_method or "",
                # 作废回款不再影响余额/合计，但保留原行供审计查看。
                "balance_change_usd": 0.0
                if is_voided
                else -round(
                    payment.amount_usd - float(payment.change_usd or 0), 2
                ),
                "bcv_rate": payment.bcv_rate,
                "original_currency": payment.original_currency,
                "original_amount": payment.original_amount,
                "method": payment.payment_method,
                "operator": payment.operator,
                "notes": payment.notes,
                "voided": is_voided,
                "status": "VOIDED" if is_voided else "ACTIVE",
                "voided_at": payment.voided_at.isoformat()
                if payment.voided_at
                else None,
                "voided_by": payment.voided_by,
                "void_reason": payment.void_reason,
                "allocations": allocations_by_payment.get(payment.id, []),
            }
        )

    for refund in refunds:
        ts = to_utc(refund.created_at, _VENEZUELA_TZ)
        push(
            {
                "id": f"refund-{refund.id}",
                "type": "ORDER_REFUND",
                "timestamp": ts.isoformat(),
                "client_id": refund.client_id,
                "client_name": client_names.get(refund.client_id, ""),
                "reference": order_nos.get(
                    refund.order_id, f"ORDER-{refund.order_id}"
                ),
                "order_id": refund.order_id,
                "amount_usd": round(refund.refund_amount_usd or 0, 2),
                "balance_change_usd": -round(
                    refund.reversed_debt_usd or 0, 2
                ),
                "returned_paid_usd": round(
                    refund.returned_paid_usd or 0, 2
                ),
                "reversed_debt_usd": round(
                    refund.reversed_debt_usd or 0, 2
                ),
            }
        )

    def ve_day(entry) -> date:
        return datetime.fromisoformat(entry["timestamp"]).astimezone(
            _VENEZUELA_TZ
        ).date()

    try:
        start_day = date.fromisoformat(date_from) if date_from else None
        end_day = date.fromisoformat(date_to) if date_to else None
    except ValueError:
        raise HTTPException(status_code=400, detail=t("DATE_FORMAT_INVALID"))

    filtered = []
    for entry in items:
        day = ve_day(entry)
        entry["date"] = day.isoformat()
        if start_day and day < start_day:
            continue
        if end_day and day > end_day:
            continue
        if movement_type and entry["type"] != movement_type:
            continue
        if method and entry.get("method") != method:
            continue
        if operator and entry.get("operator") != operator:
            continue
        filtered.append(entry)

    filtered.sort(key=lambda item: (item["timestamp"], item["id"]), reverse=True)

    totals = {
        "charges_usd": round(
            sum(
                i["balance_change_usd"]
                for i in filtered
                if i["balance_change_usd"] > 0
            ),
            2,
        ),
        "payments_usd": round(
            -sum(
                i["balance_change_usd"]
                for i in filtered
                if i["type"] == "CLIENT_REPAYMENT"
            ),
            2,
        ),
        "refunds_usd": round(
            -sum(
                i["balance_change_usd"]
                for i in filtered
                if i["type"] == "ORDER_REFUND"
            ),
            2,
        ),
    }

    if client_id:
        balance = 0.0
        for entry in sorted(
            filtered, key=lambda item: (item["timestamp"], item["id"])
        ):
            balance = round(balance + entry["balance_change_usd"], 2)
            entry["balance_after_usd"] = balance

    return {
        "items": filtered,
        "total": len(filtered),
        "totals": totals,
        "filters": {
            "methods": sorted(
                {i["method"] for i in filtered if i.get("method")}
            ),
            "operators": sorted(
                {i["operator"] for i in filtered if i.get("operator")}
            ),
        },
    }


def list_client_movements(
    session: Session,
    *,
    q: str = "",
    client_id: Optional[int] = None,
    date_from: Optional[str] = None,
    date_to: Optional[str] = None,
    method: Optional[str] = None,
    operator: Optional[str] = None,
    movement_type: Optional[str] = None,
    limit: int = 50,
    offset: int = 0,
) -> dict:
    data = collect_client_movements(
        session,
        q=q,
        client_id=client_id,
        date_from=date_from,
        date_to=date_to,
        method=method,
        operator=operator,
        movement_type=movement_type,
    )
    safe_limit = max(1, min(int(limit or 50), 200))
    safe_offset = max(0, int(offset or 0))
    return {
        "items": data["items"][safe_offset : safe_offset + safe_limit],
        "total": data["total"],
        "totals": data["totals"],
        "filters": data["filters"],
    }