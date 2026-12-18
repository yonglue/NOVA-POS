"""应收 / 应付 as-of 账龄：核销明细账、历史重建、截至日查询。"""
from __future__ import annotations

from datetime import date, datetime, time, timedelta, timezone
from typing import Dict, Iterable, Optional

from sqlalchemy import func
from sqlmodel import Session, select

from app.models import (
    Client,
    ClientPaymentAllocation,
    ClientPaymentRecord,
    Order,
    OrderRefundRecord,
    PurchaseOrder,
    Supplier,
    SupplierPaymentAllocation,
    SupplierPaymentRecord,
    VENEZUELA_TZ,
)

# Venezuela 固定 UTC-4；数据库里的 UTC naive 与 VE naive 之间靠这个常量换算。
_VE_OFFSET = timedelta(hours=4)


def parse_as_of(value: Optional[str]) -> date:
    """解析前端传入的 as-of；缺省为委内瑞拉今天。"""
    if not value:
        return datetime.now(VENEZUELA_TZ).date()
    try:
        return date.fromisoformat(value)
    except ValueError as exc:
        raise ValueError("DATE_FORMAT_INVALID") from exc


def ve_day_start(d: date) -> datetime:
    return datetime.combine(d, time.min)


def ve_day_end(d: date) -> datetime:
    return ve_day_start(d) + timedelta(days=1)


def utc_to_ve_date(dt: Optional[datetime]) -> Optional[date]:
    if dt is None:
        return None
    aware = dt.replace(tzinfo=timezone.utc)
    return aware.astimezone(VENEZUELA_TZ).date()


def ve_to_utc_naive(dt: datetime) -> datetime:
    return dt + _VE_OFFSET


def _as_of_bounds(as_of: date) -> tuple[datetime, datetime, datetime, datetime]:
    """返回 (VE 起, VE 止不含, UTC 起, UTC 止不含)。"""
    start_ve = ve_day_start(as_of)
    end_ve = ve_day_end(as_of)
    return start_ve, end_ve, ve_to_utc_naive(start_ve), ve_to_utc_naive(end_ve)


def _bucket_client(due_date: Optional[datetime], as_of: date) -> tuple[str, int]:
    if not due_date or due_date.date() >= as_of:
        return "current", 0
    days = (as_of - due_date.date()).days
    if days <= 30:
        return "overdue_1_30", days
    if days <= 60:
        return "overdue_31_60", days
    return "overdue_60_plus", days


def _bucket_supplier(due_date: Optional[datetime], as_of: date) -> tuple[str, int]:
    if not due_date:
        return "current", 0
    due_day = due_date.date()
    if due_day >= as_of:
        return "current", 0
    days = (as_of - due_day).days
    if days <= 30:
        return "overdue_1_30", days
    return "overdue_31_plus", days


def _allocated_by_order(session: Session, as_of: date) -> Dict[int, float]:
    rows = session.exec(
        select(ClientPaymentAllocation.order_id, func.sum(ClientPaymentAllocation.amount_usd))
        .join(ClientPaymentRecord, ClientPaymentRecord.id == ClientPaymentAllocation.payment_id)
        .where(
            ClientPaymentAllocation.effective_date <= as_of,
            ClientPaymentRecord.voided_at.is_(None),
        )
        .group_by(ClientPaymentAllocation.order_id)
    ).all()
    return {int(order_id): float(amount or 0.0) for order_id, amount in rows}


def _allocated_by_po(session: Session, as_of: date) -> Dict[int, float]:
    rows = session.exec(
        select(SupplierPaymentAllocation.purchase_order_id, func.sum(SupplierPaymentAllocation.amount_usd))
        .where(SupplierPaymentAllocation.effective_date <= as_of)
        .group_by(SupplierPaymentAllocation.purchase_order_id)
    ).all()
    return {int(po_id): float(amount or 0.0) for po_id, amount in rows}


def get_ar_aging(session: Session, as_of: date) -> dict:
    """客户应收账龄；只返回截至日仍有未付余额的订单。"""
    _start_ve, end_ve, _start_utc, _end_utc = _as_of_bounds(as_of)
    allocated = _allocated_by_order(session, as_of)

    orders = session.exec(
        select(Order).where(Order.created_at < end_ve, Order.status != "CANCELLED")
    ).all()
    refunds: dict[int, list[OrderRefundRecord]] = {}
    for record in session.exec(select(OrderRefundRecord)).all():
        refunds.setdefault(record.order_id, []).append(record)

    entities: Dict[str, dict] = {}
    details: list[dict] = []
    totals = {"current": 0.0, "overdue_1_30": 0.0, "overdue_31_60": 0.0, "overdue_60_plus": 0.0}

    for order in orders:
        records = refunds.get(order.id, [])
        before = [record for record in records if record.created_at < end_ve]
        # 整单已退且退款发生在截至日之前：该单关闭。部分退款只冲欠款，订单仍保留。
        if order.status == "REFUNDED" and (before or not records):
            continue

        paid = float(order.paid_at_sale_usd or 0.0) + float(allocated.get(order.id, 0.0))
        refunded_debt = sum(float(record.reversed_debt_usd or 0) for record in before)
        unpaid = round(float(order.total_usd or 0.0) - paid - refunded_debt, 2)
        if unpaid <= 0.009:
            continue

        bucket, overdue_days = _bucket_client(order.due_date, as_of)
        key = f"id:{order.client_id}" if order.client_id is not None else f"name:{order.client_name}"
        entry = entities.setdefault(
            key,
            {
                "client_id": order.client_id,
                "client_name": order.client_name,
                "current": 0.0,
                "overdue_1_30": 0.0,
                "overdue_31_60": 0.0,
                "overdue_60_plus": 0.0,
                "total_debt": 0.0,
                "orders": [],
            },
        )
        entry[bucket] += unpaid
        entry["total_debt"] += unpaid
        order_row = {
            "order_no": order.order_no,
            "order_id": order.id,
            "client_id": order.client_id,
            "client_name": order.client_name,
            "total": round(float(order.total_usd), 2),
            "paid": round(paid, 2),
            "unpaid": unpaid,
            "due_date": order.due_date.strftime("%Y-%m-%d") if order.due_date else "N/A",
            "overdue_days": overdue_days,
            "created_at": order.created_at.strftime("%Y-%m-%d") if order.created_at else None,
        }
        entry["orders"].append(order_row)
        details.append(order_row)
        totals[bucket] += unpaid

    for entry in entities.values():
        for key in ("current", "overdue_1_30", "overdue_31_60", "overdue_60_plus", "total_debt"):
            entry[key] = round(entry[key], 2)
        entry["total_overdue"] = round(
            entry["overdue_1_30"] + entry["overdue_31_60"] + entry["overdue_60_plus"], 2
        )
        entry["max_overdue_days"] = max(
            (int(order.get("overdue_days") or 0) for order in entry["orders"]), default=0
        )
        entry["as_of"] = as_of.isoformat()

    total_debt = round(sum(totals.values()), 2)
    total_overdue = round(total_debt - totals["current"], 2)
    return {
        "as_of": as_of.isoformat(),
        "currency": "USD",
        "total_debt": total_debt,
        "current": round(totals["current"], 2),
        "overdue_1_30": round(totals["overdue_1_30"], 2),
        "overdue_31_60": round(totals["overdue_31_60"], 2),
        "overdue_60_plus": round(totals["overdue_60_plus"], 2),
        "total_overdue": total_overdue,
        "entities": sorted(entities.values(), key=lambda x: x["total_debt"], reverse=True),
        "details": details,
    }


def get_client_aging(session: Session, client_id: int, as_of: date) -> dict:
    data = get_ar_aging(session, as_of)
    row = next((e for e in data["entities"] if e.get("client_id") == client_id), None)
    if row is None:
        return {
            "as_of": as_of.isoformat(),
            "current": 0.0,
            "overdue_1_30": 0.0,
            "overdue_31_60": 0.0,
            "overdue_60_plus": 0.0,
            "total_overdue": 0.0,
            "total_unpaid": 0.0,
            "orders": [],
            "unpaid_order_count": 0,
            "nearest_due_date": None,
            "max_overdue_days": 0,
        }
    orders = [row_detail for row_detail in data["details"] if row_detail.get("client_id") == client_id]
    dated = [order for order in orders if order.get("due_date") not in (None, "N/A")]
    nearest_due_date = min((order["due_date"] for order in dated), default=None)
    nearest_due_amount = round(
        sum(order["unpaid"] for order in dated if order["due_date"] == nearest_due_date),
        2,
    ) if nearest_due_date else 0.0
    return {
        "as_of": as_of.isoformat(),
        "current": row["current"],
        "overdue_1_30": row["overdue_1_30"],
        "overdue_31_60": row["overdue_31_60"],
        "overdue_60_plus": row["overdue_60_plus"],
        "total_overdue": row["total_overdue"],
        "total_unpaid": row["total_debt"],
        "orders": sorted(
            orders,
            key=lambda order: (order.get("due_date") not in (None, "N/A"), order.get("due_date") or ""),
        ),
        "unpaid_order_count": len(orders),
        "nearest_due_date": nearest_due_date,
        "nearest_due_amount": nearest_due_amount,
        "max_overdue_days": row["max_overdue_days"],
    }


def get_ap_aging(session: Session, as_of: date) -> dict:
    """供应商应付账龄；采购单按截至日已收货状态计算。"""
    _start_ve, _end_ve, start_utc, end_utc = _as_of_bounds(as_of)
    allocated = _allocated_by_po(session, as_of)

    suppliers = {
        s.id: s for s in session.exec(select(Supplier)).all()
    }
    pos = session.exec(
        select(PurchaseOrder).where(PurchaseOrder.status.in_(["RECEIVED", "PARTIALLY_RECEIVED", "OPENING"]))
    ).all()

    entities: Dict[int, dict] = {}
    details: list[dict] = []
    totals = {"current": 0.0, "overdue_1_30": 0.0, "overdue_31_plus": 0.0}

    for po in pos:
        received = po.received_at or po.created_at
        if not received or received >= end_utc:
            continue
        paid = float(allocated.get(po.id, 0.0))
        payable = round(float(po.payable_amount_usd or 0.0), 2)
        unpaid = round(payable - paid, 2)
        if unpaid <= 0.009:
            continue

        bucket, overdue_days = _bucket_supplier(po.due_date, as_of)
        supplier = suppliers.get(po.supplier_id)
        entry = entities.setdefault(
            po.supplier_id,
            {
                "supplier_id": po.supplier_id,
                "supplier_name": supplier.name if supplier else f"Proveedor #{po.supplier_id}",
                "payment_terms": supplier.payment_terms if supplier else 0,
                "current_due": 0.0,
                "overdue_1_30": 0.0,
                "overdue_31_plus": 0.0,
                "total_debt": 0.0,
                "total_overdue": 0.0,
                "details": [],
            },
        )
        if bucket == "current":
            entry["current_due"] += unpaid
        elif bucket == "overdue_1_30":
            entry["overdue_1_30"] += unpaid
            entry["total_overdue"] += unpaid
        else:
            entry["overdue_31_plus"] += unpaid
            entry["total_overdue"] += unpaid
        entry["total_debt"] += unpaid
        row = {
            "po_no": po.po_no,
            "po_id": po.id,
            "total": round(float(po.total_amount_usd), 2),
            "received": payable,
            "paid": round(paid, 2),
            "unpaid": unpaid,
            "due_date": po.due_date.strftime("%Y-%m-%d") if po.due_date else "N/A",
            "overdue_days": overdue_days,
        }
        entry["details"].append(row)
        details.append(row)
        totals[bucket] += unpaid

    for entry in entities.values():
        for key in ("current_due", "overdue_1_30", "overdue_31_plus", "total_debt", "total_overdue"):
            entry[key] = round(entry[key], 2)
        entry["as_of"] = as_of.isoformat()

    total_debt = round(sum(totals.values()), 2)
    return {
        "as_of": as_of.isoformat(),
        "currency": "USD",
        "total_debt": total_debt,
        "current": round(totals["current"], 2),
        "overdue_1_30": round(totals["overdue_1_30"], 2),
        "overdue_31_plus": round(totals["overdue_31_plus"], 2),
        "total_overdue": round(total_debt - totals["current"], 2),
        "entities": sorted(entities.values(), key=lambda x: x["total_debt"], reverse=True),
        "details": details,
    }


def get_aging_summary(session: Session, as_of: date, side: str) -> dict:
    side = (side or "ar").lower()
    if side == "ap":
        return get_ap_aging(session, as_of)
    return get_ar_aging(session, as_of)


# ──────────────────────────── 历史核销重建 ────────────────────────────

def _client_payment_rows(session: Session) -> list[ClientPaymentRecord]:
    return session.exec(
        select(ClientPaymentRecord)
        .where(ClientPaymentRecord.voided_at.is_(None))
        .order_by(ClientPaymentRecord.timestamp.asc(), ClientPaymentRecord.id.asc())
    ).all()


def _supplier_payment_rows(session: Session) -> list[SupplierPaymentRecord]:
    return session.exec(
        select(SupplierPaymentRecord).order_by(SupplierPaymentRecord.created_at.asc(), SupplierPaymentRecord.id.asc())
    ).all()


def backfill_allocations(session: Session) -> dict:
    """幂等重建历史核销明细。

    老库没有 allocation 表时，用当前 paid_amount 反推会丢历史；这里按付款时间
    重放 FIFO，并对无法完全还原的差额生成 RECONSTRUCTED 行，便于审计。
    """
    created = 0

    # 全量库的启动保护：如果所有历史付款都已经有核销明细，就没有任何东西
    # 需要重建。此时直接返回，避免 6 万客户 × 4 万付款的 O(N²) 启动卡死。
    client_payment_ids = set(
        session.exec(
            select(ClientPaymentRecord.id).where(ClientPaymentRecord.voided_at.is_(None))
        ).all()
    )
    client_allocated_ids = set(
        session.exec(select(ClientPaymentAllocation.payment_id)).all()
    )
    supplier_payment_ids = set(session.exec(select(SupplierPaymentRecord.id)).all())
    supplier_allocated_ids = set(
        session.exec(select(SupplierPaymentAllocation.payment_id)).all()
    )
    client_done = not client_payment_ids or client_allocated_ids >= client_payment_ids
    supplier_done = (not supplier_payment_ids) or supplier_allocated_ids >= supplier_payment_ids
    if client_done and supplier_done:
        return {"created": 0, "skipped": "all_payments_allocated"}

    # 客户：按客户逐笔重放付款
    for client in session.exec(select(Client)).all():
        payment_ids = {
            int(a.payment_id)
            for a in session.exec(
                select(ClientPaymentAllocation).where(ClientPaymentAllocation.payment_id.in_(
                    select(ClientPaymentRecord.id).where(ClientPaymentRecord.client_id == client.id)
                ))
            ).all()
        }
        orders = session.exec(
            select(Order)
            .where(Order.client_id == client.id, Order.status.notin_(["CANCELLED", "REFUNDED"]))
            .order_by(Order.due_date.asc(), Order.id.asc())
        ).all()
        if not orders:
            continue
        # 重建与实时核销同口径：已退款冲减的欠款不能再被核销。
        refunds_by_order: dict[int, list[OrderRefundRecord]] = {}
        for refund in session.exec(
            select(OrderRefundRecord).where(
                OrderRefundRecord.order_id.in_([o.id for o in orders])
            )
        ).all():
            refunds_by_order.setdefault(refund.order_id, []).append(refund)
        for payment in _client_payment_rows(session):
            if payment.client_id != client.id or payment.id in payment_ids:
                continue
            pay_date = utc_to_ve_date(payment.timestamp)
            if not pay_date:
                continue
            # 多收找零不是核销款：只重放实际冲掉的净额。
            remaining = round(
                max(0.0, float(payment.amount_usd or 0.0) - float(payment.change_usd or 0.0)),
                2,
            )
            for order in orders:
                if remaining <= 0.009:
                    break
                if order.created_at and order.created_at.date() > pay_date:
                    continue
                existing = float(session.exec(
                    select(func.coalesce(func.sum(ClientPaymentAllocation.amount_usd), 0.0))
                    .where(
                        ClientPaymentAllocation.order_id == order.id,
                        ClientPaymentAllocation.effective_date <= pay_date,
                    )
                ).one() or 0.0)
                refunded_before = 0.0
                for refund in refunds_by_order.get(order.id, []):
                    if refund.created_at is not None and refund.created_at.date() > pay_date:
                        continue
                    refunded_before += float(refund.reversed_debt_usd or 0.0)
                paid = float(order.paid_at_sale_usd or 0.0) + existing
                unpaid = round(float(order.total_usd or 0.0) - paid - refunded_before, 2)
                if unpaid <= 0.009:
                    continue
                amount = round(min(remaining, unpaid), 2)
                session.add(ClientPaymentAllocation(
                    payment_id=payment.id,
                    order_id=order.id,
                    amount_usd=amount,
                    effective_date=pay_date,
                    allocation_type="RECONSTRUCTED",
                    reconstructed=True,
                ))
                remaining = round(remaining - amount, 2)
                created += 1
            payment_ids.add(payment.id)

    # 供应商：按采购单逐笔重放付款
    for supplier in session.exec(select(Supplier)).all():
        payment_ids = {
            int(a.payment_id)
            for a in session.exec(
                select(SupplierPaymentAllocation).where(SupplierPaymentAllocation.payment_id.in_(
                    select(SupplierPaymentRecord.id).where(SupplierPaymentRecord.supplier_id == supplier.id)
                ))
            ).all()
        }
        pos = session.exec(
            select(PurchaseOrder)
            .where(PurchaseOrder.supplier_id == supplier.id, PurchaseOrder.status.in_(["RECEIVED", "PARTIALLY_RECEIVED", "OPENING"]))
            .order_by(PurchaseOrder.created_at.asc(), PurchaseOrder.id.asc())
        ).all()
        if not pos:
            continue
        for payment in _supplier_payment_rows(session):
            if payment.supplier_id != supplier.id or payment.id in payment_ids:
                continue
            pay_date = utc_to_ve_date(payment.created_at)
            if not pay_date:
                continue
            remaining = float(payment.amount_usd or 0.0)
            for po in pos:
                if remaining <= 0.009:
                    break
                received = utc_to_ve_date(po.received_at or po.created_at)
                if not received or received > pay_date:
                    continue
                existing = float(session.exec(
                    select(func.coalesce(func.sum(SupplierPaymentAllocation.amount_usd), 0.0))
                    .where(
                        SupplierPaymentAllocation.purchase_order_id == po.id,
                        SupplierPaymentAllocation.effective_date <= pay_date,
                    )
                ).one() or 0.0)
                unpaid = round(float(po.payable_amount_usd or 0.0) - existing, 2)
                if unpaid <= 0.009:
                    continue
                amount = round(min(remaining, unpaid), 2)
                session.add(SupplierPaymentAllocation(
                    payment_id=payment.id,
                    purchase_order_id=po.id,
                    amount_usd=amount,
                    effective_date=pay_date,
                    allocation_type="RECONSTRUCTED",
                    reconstructed=True,
                ))
                remaining = round(remaining - amount, 2)
                created += 1
            payment_ids.add(payment.id)

    if created:
        session.commit()
    return {"created": created}
