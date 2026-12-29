"""调拨货物移动凭证（Guía de Traslado de Mercancía）PDF —— P5 税务分店。

A4 单页/多页简单排版：发货门店抬头（名称/RIF/地址）、收货门店、调拨单号、
发出日期、商品明细（编码/名称/数量）与双方签字栏。
"""

from __future__ import annotations

import io
import json
from datetime import datetime

from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
from reportlab.pdfbase.pdfmetrics import stringWidth
from reportlab.pdfgen import canvas

from app.services.config_service import get_system_settings
from app.services.quotation_pdf import FONT_FAMILY, register_fonts
from app.services.store_header import store_company_overrides
from app.models import Store, VENEZUELA_TZ, Warehouse


def _store_for_warehouse(session, warehouse_id: int):
    return session.exec(
        __import__("sqlmodel").select(Store).where(Store.default_warehouse_id == warehouse_id)
    ).first()


def _truncate(text: str, font: str, size: float, max_width: float) -> str:
    text = str(text or "")
    if stringWidth(text, font, size) <= max_width:
        return text
    while text and stringWidth(text + "…", font, size) > max_width:
        text = text[:-1]
    return text + "…"


def _fmt_qty(value) -> str:
    try:
        n = float(value or 0)
    except Exception:
        n = 0.0
    if n == int(n):
        return f"{int(n):,}".replace(",", ".")
    return f"{n:,.3f}".replace(",", "X").replace(".", ",").replace("X", ".")


def _date_part(value: str) -> str:
    raw = str(value or "").strip()
    if not raw:
        return datetime.now(VENEZUELA_TZ).strftime("%Y-%m-%d")
    return raw[:10]


def build_transfer_voucher_pdf(session, tr) -> bytes:
    """生成调拨凭证 PDF 字节；调用方负责权限与状态校验。"""
    register_fonts()
    fw = session.get(Warehouse, tr.from_warehouse_id)
    tw = session.get(Warehouse, tr.to_warehouse_id)
    settings = get_system_settings(session)
    from_store = _store_for_warehouse(session, tr.from_warehouse_id) if fw else None
    to_store = _store_for_warehouse(session, tr.to_warehouse_id) if tw else None
    issuer = store_company_overrides(settings=settings, store=from_store)
    receiver = store_company_overrides(settings=settings, store=to_store)

    items = []
    try:
        parsed = json.loads(tr.items_json or "[]")
        items = parsed if isinstance(parsed, list) else []
    except Exception:
        items = []

    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=A4)
    width, height = A4
    left, right = 18 * mm, width - 18 * mm
    regular = FONT_FAMILY
    bold = f"{FONT_FAMILY}-Bold"

    def draw_header():
        c.setFont(bold, 11)
        c.drawString(left, height - 20 * mm, _truncate(issuer.get("name") or "NOVA POS", bold, 11, 110 * mm))
        c.setFont(regular, 8.5)
        meta = " · ".join(
            x for x in (
                f"RIF: {issuer.get('rif')}" if issuer.get("rif") else "",
                issuer.get("address") or "",
                issuer.get("phone") or "",
            ) if x
        )
        c.drawString(left, height - 26 * mm, _truncate(meta, regular, 8.5, 120 * mm))
        c.setFont(bold, 14)
        c.drawRightString(right, height - 22 * mm, "GUÍA DE TRASLADO DE MERCANCÍA")
        c.setFont(regular, 8.5)
        c.drawRightString(right, height - 27 * mm, f"N°: {tr.transfer_no}")
        c.setLineWidth(0.6)
        c.line(left, height - 31 * mm, right, height - 31 * mm)

    def draw_page_number(page_no: int):
        c.setFont(regular, 7.5)
        c.setFillGray(0.4)
        c.drawCentredString(width / 2, 10 * mm, f"Documento de control de movilización de mercancía · Página {page_no}")
        c.setFillGray(0)

    draw_header()
    y = height - 38 * mm

    c.setFont(regular, 9)
    c.drawString(left, y, f"Fecha de emisión: {_date_part(tr.dispatched_at or tr.created_at)}")
    c.drawRightString(right, y, f"Estado: {tr.status}")
    y -= 8 * mm

    col_gap = 6 * mm
    col_w = (right - left - col_gap) / 2

    def block(x, title, store, warehouse):
        c.setFont(bold, 9)
        c.drawString(x, y, title)
        c.setFont(regular, 8.5)
        yy = y - 4.5 * mm
        lines = []
        if warehouse is not None:
            lines.append(f"{warehouse.code} · {warehouse.name}")
        if store is not None:
            lines.append(store.name or "")
            if store.rif:
                lines.append(f"RIF: {store.rif}")
            if store.address:
                lines.append(store.address)
        else:
            if store_company_overrides(settings=settings, store=None).get("name") and not warehouse:
                lines.append("")
        if not lines:
            lines.append("—")
        for line in lines[:4]:
            c.drawString(x, yy, _truncate(line, regular, 8.5, col_w))
            yy -= 4 * mm

    block(left, "ORIGEN", from_store, fw)
    block(left + col_w + col_gap, "DESTINO", to_store, tw)
    y -= 24 * mm

    if tr.notes:
        c.setFont(bold, 8.5)
        c.drawString(left, y, "MOTIVO / OBSERVACIONES:")
        c.setFont(regular, 8.5)
        c.drawString(left + 46 * mm, y, _truncate(str(tr.notes), regular, 8.5, right - left - 46 * mm))
        y -= 6 * mm

    # 明细表头
    table_top = y
    col_code = left
    col_desc = left + 34 * mm
    col_qty = right - 28 * mm
    c.setFillGray(0.93)
    c.rect(left, y - 6 * mm, right - left, 7 * mm, stroke=0, fill=1)
    c.setFillGray(0)
    c.setFont(bold, 8.5)
    c.drawString(col_code + 2 * mm, y - 4 * mm, "CÓDIGO")
    c.drawString(col_desc + 2 * mm, y - 4 * mm, "DESCRIPCIÓN")
    c.drawRightString(right - 2 * mm, y - 4 * mm, "CANTIDAD")
    y -= 7 * mm
    c.setLineWidth(0.4)
    c.line(left, y, right, y)

    row_h = 6.2 * mm
    page_no = 1
    for idx, item in enumerate(items):
        if y - row_h < 58 * mm:
            draw_page_number(page_no)
            c.showPage()
            page_no += 1
            draw_header()
            y = height - 40 * mm
            c.setFont(bold, 8.5)
            c.drawString(col_code + 2 * mm, y, "CÓDIGO")
            c.drawString(col_desc + 2 * mm, y, "DESCRIPCIÓN")
            c.drawRightString(right - 2 * mm, y, "CANTIDAD")
            y -= 7 * mm
            c.line(left, y, right, y)
        if idx % 2 == 1:
            c.setFillGray(0.975)
            c.rect(left, y - row_h, right - left, row_h, stroke=0, fill=1)
            c.setFillGray(0)
        c.setFont(regular, 8.5)
        baseline = y - 4.3 * mm
        c.drawString(col_code + 2 * mm, baseline, _truncate(item.get("code") or "", regular, 8.5, 30 * mm))
        c.drawString(col_desc + 2 * mm, baseline, _truncate(item.get("name") or "", regular, 8.5, col_qty - col_desc - 6 * mm))
        c.drawRightString(right - 2 * mm, baseline, _fmt_qty(item.get("quantity")))
        y -= row_h
        c.setLineWidth(0.25)
        c.line(left, y, right, y)

    # 签字栏
    sign_y = max(y - 22 * mm, 26 * mm)
    c.setFont(regular, 8.5)
    c.line(left, sign_y, left + 65 * mm, sign_y)
    c.line(right - 65 * mm, sign_y, right, sign_y)
    c.setFont(bold, 8)
    c.drawCentredString(left + 32.5 * mm, sign_y - 5 * mm, "DESPACHADO POR")
    c.drawCentredString(right - 32.5 * mm, sign_y - 5 * mm, "RECIBIDO POR")
    c.setFont(regular, 7.5)
    c.drawCentredString(left + 32.5 * mm, sign_y - 9 * mm, tr.dispatched_by or tr.requested_by or "")
    c.drawCentredString(right - 32.5 * mm, sign_y - 9 * mm, tr.received_by or "")

    draw_page_number(page_no)
    c.save()
    return buf.getvalue()
