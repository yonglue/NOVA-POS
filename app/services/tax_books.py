"""Libro de Ventas：按营业日导出销售发票与贷项通知。

数据只读现有订单，不改结账、库存或税额。销售单的 base/tax/igtf 已是成交时
快照；退款按原单税额比例生成红字行，保证每行 base + IVA + IGTF = total。
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from sqlmodel import Session, select

from app.models import (
    Client,
    Order,
    OrderRefundRecord,
    PurchaseOrder,
    Supplier,
    VENEZUELA_TZ,
)


def _money(value: Any) -> float:
    return round(float(value or 0.0), 2)


def _doc_label(kind: str, lang: str) -> str:
    labels = {
        "invoice": {"es": "Factura", "zh": "发票", "en": "Invoice"},
        "credit_note": {"es": "Nota de crédito", "zh": "红字发票", "en": "Credit Note"},
    }
    return labels[kind].get(lang, labels[kind]["es"])


def _client_rif(session: Session, client_id: int | None) -> str:
    if not client_id:
        return ""
    client = session.get(Client, client_id)
    return (getattr(client, "rif_or_cedula", "") or "").strip() if client else ""


def _invoice_row(session: Session, order: Order, lang: str) -> dict[str, Any]:
    rate = float(order.bcv_rate or 0.0)
    base = _money(order.base_amount_usd)
    tax = _money(order.tax_amount_usd)
    igtf = _money(order.igtf_amount_usd)
    total = _money(order.total_usd)
    total_bs = _money(order.total_bs)
    return {
        "date": order.created_at.strftime("%Y-%m-%d"),
        "order_no": order.order_no,
        "client_name": (order.client_name or "Consumidor final").strip(),
        "client_rif": _client_rif(session, order.client_id),
        "doc_type": _doc_label("invoice", lang),
        "base_amount_usd": base,
        "tax_amount_usd": tax,
        "igtf_amount_usd": igtf,
        "total_usd": total,
        "bcv_rate": round(rate, 4),
        "base_amount_bs": round(base * rate, 2),
        "tax_amount_bs": round(tax * rate, 2),
        "igtf_amount_bs": round(igtf * rate, 2),
        "total_bs": total_bs,
    }


def _credit_note_row(
    session: Session, refund: OrderRefundRecord, order: Order, lang: str
) -> dict[str, Any]:
    rate = float(order.bcv_rate or 0.0)
    order_total = _money(order.total_usd)
    ratio = min(1.0, abs(float(refund.refund_amount_usd or 0.0)) / order_total) if order_total else 0.0
    neg_total = -_money(refund.refund_amount_usd)
    neg_tax = -round(_money(order.tax_amount_usd) * ratio, 2)
    neg_igtf = -round(_money(order.igtf_amount_usd) * ratio, 2)
    # 用总额反推 base，避免三处四舍五入后合计差一分钱。
    neg_base = round(neg_total - neg_tax - neg_igtf, 2)
    return {
        "date": refund.created_at.strftime("%Y-%m-%d"),
        "order_no": f"NC-{order.order_no}",
        "client_name": (order.client_name or "Consumidor final").strip(),
        "client_rif": _client_rif(session, order.client_id),
        "doc_type": _doc_label("credit_note", lang),
        "base_amount_usd": neg_base,
        "tax_amount_usd": neg_tax,
        "igtf_amount_usd": neg_igtf,
        "total_usd": neg_total,
        "bcv_rate": round(rate, 4),
        "base_amount_bs": round(neg_base * rate, 2),
        "tax_amount_bs": round(neg_tax * rate, 2),
        "igtf_amount_bs": round(neg_igtf * rate, 2),
        "total_bs": round(neg_total * rate, 2),
    }


def collect_sales_book(
    session: Session,
    *,
    start_dt: datetime,
    end_dt: datetime,
    lang: str = "es",
    q: str = "",
) -> dict[str, Any]:
    orders = session.exec(
        select(Order)
        .where(
            Order.created_at >= start_dt,
            Order.created_at < end_dt,
            Order.status.in_(("COMPLETED", "REFUNDED")),
        )
        .order_by(Order.created_at.asc(), Order.id.asc())
    ).all()
    refunds = session.exec(
        select(OrderRefundRecord)
        .where(
            OrderRefundRecord.created_at >= start_dt,
            OrderRefundRecord.created_at < end_dt,
        )
        .order_by(OrderRefundRecord.created_at.asc(), OrderRefundRecord.id.asc())
    ).all()

    rows = [_invoice_row(session, order, lang) for order in orders]
    for refund in refunds:
        order = session.get(Order, refund.order_id)
        if order is not None:
            rows.append(_credit_note_row(session, refund, order, lang))

    q = (q or "").strip().lower()
    if q:
        rows = [
            row
            for row in rows
            if q
            in " ".join(
                str(row.get(key) or "")
                for key in ("order_no", "client_name", "client_rif", "doc_type")
            ).lower()
        ]

    rows.sort(key=lambda row: (row["date"], row["order_no"]))
    money_keys = (
        "base_amount_usd",
        "tax_amount_usd",
        "igtf_amount_usd",
        "total_usd",
        "base_amount_bs",
        "tax_amount_bs",
        "igtf_amount_bs",
        "total_bs",
    )
    totals = {key: round(sum(float(row.get(key) or 0.0) for row in rows), 2) for key in money_keys}
    invoice_count = sum(1 for row in rows if row["doc_type"] == _doc_label("invoice", lang))
    credit_count = sum(1 for row in rows if row["doc_type"] == _doc_label("credit_note", lang))
    last_rate = rows[-1]["bcv_rate"] if rows else 0.0
    summary = {
        **totals,
        "invoice_count": invoice_count,
        "credit_note_count": credit_count,
        "bcv_rate": last_rate,
    }
    return {"rows": rows, "totals": totals, "summary": summary, "total": len(rows)}


def collect_purchases_book(
    session: Session,
    *,
    start_dt: datetime,
    end_dt: datetime,
    lang: str = "es",
    q: str = "",
) -> dict[str, Any]:
    """Libro de Compras：供应商发票底税、IVA、总额与 Bs 折算。

    start_dt/end_dt 是委内瑞拉营业日换算后的 UTC 边界。
    IVA 不可抵扣，但台账仍单列，便于会计核对发票。
    """
    orders = session.exec(
        select(PurchaseOrder)
        .where(
            PurchaseOrder.created_at >= start_dt,
            PurchaseOrder.created_at < end_dt,
            PurchaseOrder.status.notin_(("CANCELLED", "OPENING")),
        )
        .order_by(PurchaseOrder.created_at.asc(), PurchaseOrder.id.asc())
    ).all()
    supplier_ids = {order.supplier_id for order in orders if order.supplier_id}
    suppliers = {
        supplier.id: supplier
        for supplier in (
            session.exec(select(Supplier).where(Supplier.id.in_(supplier_ids))).all()
            if supplier_ids
            else []
        )
    }

    rows: list[dict[str, Any]] = []
    for order in orders:
        supplier = suppliers.get(order.supplier_id)
        base = _money(order.base_amount_usd)
        if base == 0:
            base = round(_money(order.total_amount_usd) - _money(order.iva_amount_usd), 2)
        iva = _money(order.iva_amount_usd)
        igtf = 0.0
        total = _money(order.total_amount_usd) or round(base + iva + igtf, 2)
        rate = round(float(order.bcv_rate or 0.0), 4)
        book_date = (
            order.created_at.replace(tzinfo=timezone.utc)
            .astimezone(VENEZUELA_TZ)
            .date()
            .isoformat()
        )
        rows.append({
            "date": book_date,
            "invoice_no": order.supplier_invoice_no or order.po_no,
            "po_no": order.po_no,
            "supplier_name": supplier.name if supplier else "",
            "supplier_rif": (supplier.rif_or_cedula or "") if supplier else "",
            "base_amount_usd": base,
            "iva_amount_usd": iva,
            "igtf_amount_usd": igtf,
            "total_amount_usd": total,
            "bcv_rate": rate,
            "base_amount_bs": round(base * rate, 2),
            "iva_amount_bs": round(iva * rate, 2),
            "igtf_amount_bs": round(igtf * rate, 2),
            "total_amount_bs": round(total * rate, 2),
        })

    q = (q or "").strip().lower()
    if q:
        rows = [
            row
            for row in rows
            if q
            in " ".join(
                str(row.get(key) or "")
                for key in ("invoice_no", "po_no", "supplier_name", "supplier_rif")
            ).lower()
        ]

    money_keys = (
        "base_amount_usd",
        "iva_amount_usd",
        "igtf_amount_usd",
        "total_amount_usd",
        "base_amount_bs",
        "iva_amount_bs",
        "igtf_amount_bs",
        "total_amount_bs",
    )
    totals = {key: round(sum(float(row.get(key) or 0.0) for row in rows), 2) for key in money_keys}
    return {
        "rows": rows,
        "totals": totals,
        "summary": {**totals, "invoice_count": len(rows), "bcv_rate": rows[-1]["bcv_rate"] if rows else 0.0},
        "total": len(rows),
    }
