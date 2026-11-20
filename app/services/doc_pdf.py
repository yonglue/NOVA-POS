"""统一 A4 单据 PDF（订单 / 报价单 / 采购单）。

单一事实源：抬头、双方信息、明细表、合计、备注、签名、页脚页码都在这里。
不要在别处再拼 A4 排版；新增单据类型只加一个 build_* 函数。

纸张固定 A4（210×297mm）。字体 Noto Sans（见 quotation_pdf.register_fonts）。
"""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal, ROUND_HALF_UP
from typing import Optional, Sequence
from zoneinfo import ZoneInfo
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfgen import canvas as _canvas
from reportlab.platypus import (
    BaseDocTemplate,
    Frame,
    PageTemplate,
    Paragraph,
    Spacer,
    Table,
    TableStyle,
)

from app.services.quotation_pdf import FONT_FAMILY, register_fonts

register_fonts()

PAGE_W, PAGE_H = A4
MARGIN = 16 * mm
CONTENT_W = PAGE_W - 2 * MARGIN

INK = colors.HexColor("#0f172a")
INK_SOFT = colors.HexColor("#475569")
MUTED = colors.HexColor("#64748b")
LINE = colors.HexColor("#cbd5e1")
HEAD_BG = colors.HexColor("#f1f5f9")
ZEBRA = colors.HexColor("#f8fafc")

MONEY_ALIGN = TA_RIGHT
VE_TZ = ZoneInfo("America/Caracas")


# ───────────────────────── 基础工具 ─────────────────────────

def esc(value) -> str:
    """用户可填文本一律转义，避免 XML 解析报错与版式注入。"""
    text = "" if value is None else str(value)
    return escape(text).replace("\n", "<br/>")


def money(value, symbol: str = "$") -> str:
    try:
        amount = Decimal(str(value or 0)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    except Exception:
        amount = Decimal("0.00")
    return f"{symbol} {amount:,.2f}"


def ve_now() -> str:
    return datetime.now(VE_TZ).strftime("%Y/%m/%d %H:%M")


def _field(item, name: str, default=None):
    if isinstance(item, dict):
        return item.get(name, default)
    return getattr(item, name, default)


def _styles():
    base = dict(fontName=FONT_FAMILY, textColor=INK)
    return {
        "company": ParagraphStyle("Company", fontSize=15, leading=19, fontName=f"{FONT_FAMILY}-Bold", textColor=INK),
        "company_meta": ParagraphStyle("CompanyMeta", fontSize=8.5, leading=11.5, textColor=MUTED),
        "doc_title": ParagraphStyle("DocTitle", fontSize=13, leading=17, alignment=TA_RIGHT,
                                    fontName=f"{FONT_FAMILY}-Bold", textColor=INK),
        "doc_meta": ParagraphStyle("DocMeta", fontSize=8.5, leading=12, alignment=TA_RIGHT, textColor=INK_SOFT),
        "block_title": ParagraphStyle("BlockTitle", fontSize=7.5, leading=10, textColor=MUTED,
                                      fontName=f"{FONT_FAMILY}-Bold"),
        "block_line": ParagraphStyle("BlockLine", fontSize=8.5, leading=12.5, textColor=INK_SOFT),
        "th_left": ParagraphStyle("ThLeft", fontSize=8, leading=11, fontName=f"{FONT_FAMILY}-Bold", textColor=INK),
        "th_right": ParagraphStyle("ThRight", fontSize=8, leading=11, fontName=f"{FONT_FAMILY}-Bold",
                                   alignment=TA_RIGHT, textColor=INK),
        "th_center": ParagraphStyle("ThCenter", fontSize=8, leading=11, fontName=f"{FONT_FAMILY}-Bold",
                                    alignment=TA_CENTER, textColor=INK),
        "td": ParagraphStyle("Td", fontSize=8.5, leading=12, textColor=INK_SOFT),
        "td_small": ParagraphStyle("TdSmall", fontSize=7.5, leading=10, textColor=MUTED),
        "td_right": ParagraphStyle("TdRight", fontSize=8.5, leading=12, alignment=TA_RIGHT, textColor=INK_SOFT),
        "td_center": ParagraphStyle("TdCenter", fontSize=8.5, leading=12, alignment=TA_CENTER, textColor=INK_SOFT),
        "total_label": ParagraphStyle("TotalLabel", fontSize=9, leading=13, alignment=TA_RIGHT, textColor=INK_SOFT),
        "total_value": ParagraphStyle("TotalValue", fontSize=9, leading=13, alignment=TA_RIGHT, textColor=INK_SOFT),
        "total_label_em": ParagraphStyle("TotalLabelEm", fontSize=10.5, leading=15, alignment=TA_RIGHT,
                                         fontName=f"{FONT_FAMILY}-Bold", textColor=INK),
        "total_value_em": ParagraphStyle("TotalValueEm", fontSize=10.5, leading=15, alignment=TA_RIGHT,
                                         fontName=f"{FONT_FAMILY}-Bold", textColor=INK),
        "note": ParagraphStyle("Note", fontSize=8, leading=11.5, textColor=INK_SOFT),
        "sign": ParagraphStyle("Sign", fontSize=8, leading=11, textColor=MUTED),
        "foot": ParagraphStyle("Foot", fontSize=7.5, leading=10, textColor=MUTED),
    }


class _NumberedCanvas(_canvas.Canvas):
    """两遍渲染，页脚才能写出「Página x de y」。"""

    def __init__(self, *args, footer_note: str = "", **kwargs):
        super().__init__(*args, **kwargs)
        self._footer_note = footer_note
        self._pages = []

    def showPage(self):
        self._pages.append(dict(self.__dict__))
        self._startPage()

    def save(self):
        total = len(self._pages)
        for state in self._pages:
            self.__dict__.update(state)
            self._draw_footer(total)
            super().showPage()
        super().save()

    def _draw_footer(self, total: int):
        self.saveState()
        y = 9 * mm
        self.setStrokeColor(LINE)
        self.setLineWidth(0.6)
        self.line(MARGIN, y + 6, PAGE_W - MARGIN, y + 6)
        self.setFont(FONT_FAMILY, 7.5)
        self.setFillColor(MUTED)
        self.drawString(MARGIN, y, self._footer_note or "TOS ERP")
        label = f"Página {self._pageNumber} de {total}"
        self.drawRightString(PAGE_W - MARGIN, y, label)
        self.restoreState()


def _p(text, style) -> Paragraph:
    return Paragraph(text, style)


def _header_block(title, doc_no, meta_lines, company, st):
    """左公司抬头 / 右单据类型+编号，页眉之外的第二层信息。"""
    left = [_p(esc(company.get("name") or "TOS ERP"), st["company"])]
    right = [_p(esc(title), st["doc_title"]), _p(esc(doc_no), st["doc_meta"])]
    for line in meta_lines:
        right.append(_p(esc(line), st["doc_meta"]))
    table = Table([[left, right]], colWidths=[CONTENT_W * 0.55, CONTENT_W * 0.45])
    table.setStyle(TableStyle([
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 0),
        ("RIGHTPADDING", (0, 0), (-1, -1), 0),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 0),
    ]))
    return table


def _parties(left_title, left_lines, right_title, right_lines, st):
    def cell(title, lines):
        content = [_p(esc(title), st["block_title"])]
        for line in lines:
            if line:
                content.append(_p(esc(line), st["block_line"]))
        return content

    table = Table([[cell(left_title, left_lines), cell(right_title, right_lines)]],
                  colWidths=[CONTENT_W / 2, CONTENT_W / 2])
    table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), HEAD_BG),
        ("BOX", (0, 0), (0, 0), 0.6, LINE),
        ("BOX", (1, 0), (1, 0), 0.6, LINE),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("TOPPADDING", (0, 0), (-1, -1), 8),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
        ("LEFTPADDING", (0, 0), (-1, -1), 9),
        ("RIGHTPADDING", (0, 0), (-1, -1), 9),
    ]))
    return table


def _items_table(columns, rows, st):
    """columns: [(label, width_ratio, align)]；表头跨页重复。"""
    head = []
    for label, ratio, align in columns:
        style = st["th_left"] if align == "left" else st["th_right"] if align == "right" else st["th_center"]
        head.append(_p(esc(label), style))
    body = [head]
    for row in rows:
        cells = []
        for (_, _, align), value in zip(columns, row):
            style = st["td"] if align == "left" else st["td_right"] if align == "right" else st["td_center"]
            cells.append(_p(esc(value), style))
        body.append(cells)

    widths = [CONTENT_W * ratio for _, ratio, _ in columns]
    table = Table(body, colWidths=widths, repeatRows=1)
    table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), HEAD_BG),
        ("TEXTCOLOR", (0, 0), (-1, 0), INK),
        ("LINEBELOW", (0, 0), (-1, 0), 0.8, INK),
        ("GRID", (0, 0), (-1, -1), 0.35, LINE),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("TOPPADDING", (0, 0), (-1, -1), 6),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
        ("LEFTPADDING", (0, 0), (-1, -1), 6),
        ("RIGHTPADDING", (0, 0), (-1, -1), 6),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, ZEBRA]),
    ]))
    return table


def _totals_table(totals, st):
    """totals: [(label, value, emphasize)]，右对齐 45% 宽。"""
    body = []
    for label, value, emph in totals:
        body.append([
            _p(esc(label), st["total_label_em"] if emph else st["total_label"]),
            _p(esc(value), st["total_value_em"] if emph else st["total_value"]),
        ])
    width = CONTENT_W * 0.45
    table = Table(body, colWidths=[width * 0.55, width * 0.45])
    emphasis_rows = [i for i, (_, _, emph) in enumerate(totals) if emph]
    first_emph = emphasis_rows[0] if emphasis_rows else 0
    table.setStyle(TableStyle([
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
        ("LEFTPADDING", (0, 0), (-1, -1), 0),
        ("RIGHTPADDING", (0, 0), (-1, -1), 0),
        ("LINEABOVE", (0, first_emph), (-1, first_emph), 0.9, INK),
        ("LINEBELOW", (0, len(body) - 1), (-1, len(body) - 1), 0.6, LINE),
    ]))
    # 右对齐摆放：外层 1×1 表格占位
    outer = Table([["", table]], colWidths=[CONTENT_W * 0.55, width])
    outer.setStyle(TableStyle([
        ("LEFTPADDING", (0, 0), (-1, -1), 0),
        ("RIGHTPADDING", (0, 0), (-1, -1), 0),
        ("TOPPADDING", (0, 0), (-1, -1), 0),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 0),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
    ]))
    return outer


def _notes_block(title, lines, st):
    content = [_p(esc(title), st["block_title"])]
    for line in lines:
        if line:
            content.append(_p(esc(line), st["note"]))
    table = Table([[content]], colWidths=[CONTENT_W])
    table.setStyle(TableStyle([
        ("BOX", (0, 0), (-1, -1), 0.6, LINE),
        ("BACKGROUND", (0, 0), (-1, -1), ZEBRA),
        ("TOPPADDING", (0, 0), (-1, -1), 7),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 7),
        ("LEFTPADDING", (0, 0), (-1, -1), 9),
        ("RIGHTPADDING", (0, 0), (-1, -1), 9),
    ]))
    return table


def _signatures(pairs, st):
    cells = []
    for label in pairs:
        cells.append([
            _p(esc(label), st["sign"]),
            Spacer(1, 26),
            _p("__________________________", st["sign"]),
            _p("Fecha: ____ / ____ / ______", st["sign"]),
        ])
    table = Table([cells], colWidths=[CONTENT_W / len(pairs)] * len(pairs))
    table.setStyle(TableStyle([
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("TOPPADDING", (0, 0), (-1, -1), 6),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
        ("LEFTPADDING", (0, 0), (-1, -1), 6),
        ("RIGHTPADDING", (0, 0), (-1, -1), 6),
    ]))
    return table


def build_a4_document(
    *,
    pdf_path: str,
    title: str,
    doc_no: str,
    meta_lines: Sequence[str],
    company: dict,
    left_title: str,
    left_lines: Sequence[str],
    right_title: str,
    right_lines: Sequence[str],
    columns: Sequence[tuple],
    rows: Sequence[Sequence],
    totals: Sequence[tuple],
    notes: Optional[tuple] = None,
    signatures: Optional[Sequence[str]] = None,
    footer_note: str = "",
) -> None:
    st = _styles()
    story = [
        _header_block(title, doc_no, meta_lines, company, st),
        Spacer(1, 8),
        _parties(left_title, left_lines, right_title, right_lines, st),
        Spacer(1, 8),
        _items_table(columns, rows, st),
        Spacer(1, 6),
        _totals_table(totals, st),
    ]
    if notes:
        story += [Spacer(1, 10), _notes_block(notes[0], notes[1], st)]
    if signatures:
        story += [Spacer(1, 14), _signatures(signatures, st)]
    story.append(Spacer(1, 10))

    doc = BaseDocTemplate(
        pdf_path,
        pagesize=A4,
        leftMargin=MARGIN,
        rightMargin=MARGIN,
        topMargin=MARGIN,
        bottomMargin=18 * mm,
        title=f"{title} {doc_no}",
        author=company.get("name") or "TOS ERP",
    )
    frame = Frame(MARGIN, 18 * mm, CONTENT_W, PAGE_H - MARGIN - 18 * mm, id="body")
    doc.addPageTemplates([PageTemplate(id="a4", frames=[frame])])
    doc.build(story, canvasmaker=lambda *a, **kw: _NumberedCanvas(*a, footer_note=footer_note or "Documento generado por TOS ERP", **kw))


# ───────────────────────── 单据构建器 ─────────────────────────

def company_from_settings(settings) -> dict:
    name = (getattr(settings, "company_name", "") or "TOS ERP").strip()
    rif = (getattr(settings, "rif", "") or "").strip()
    address = (getattr(settings, "address", "") or "").strip()
    phone = (getattr(settings, "phone", "") or "").strip()
    email = (getattr(settings, "email", "") or "").strip()
    meta = " · ".join(x for x in (f"RIF: {rif}" if rif else "", address, phone, email) if x)
    return {"name": name, "rif": rif, "address": address, "phone": phone, "email": email, "meta": meta}


ITEM_COLUMNS = (
    ("SKU / OEM", 0.16, "left"),
    ("Descripción", 0.40, "left"),
    ("P. Unit", 0.16, "right"),
    ("Cant.", 0.10, "center"),
    ("Importe", 0.18, "right"),
)


def _item_rows(items, use_tax_col: bool = False):
    rows = []
    for item in items:
        oem = _field(item, "oem", "") or ""
        name = (_field(item, "name", "") or "").strip() or f"Producto {oem}".strip()
        qty = Decimal(str(_field(item, "quantity", 0) or 0))
        price = Decimal(str(_field(item, "price", _field(item, "unit_price", _field(item, "price_usd", 0))) or 0)).quantize(
            Decimal("0.01"), rounding=ROUND_HALF_UP
        )
        amount = (price * qty).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        rows.append([oem, name, money(price), f"{qty:g}", money(amount)])
    return rows


def build_order_pdf(
    *,
    pdf_path: str,
    order,
    items: Sequence,
    client_obj=None,
    settings=None,
    vendor_name: Optional[str] = None,
) -> None:
    """销售订单 / 收据的 A4 正式单据。"""
    import json

    company_dict = company_from_settings(settings)
    rate = float(getattr(order, "bcv_rate", 0) or 0)
    total_usd = float(getattr(order, "total_usd", 0) or 0)
    total_bs = float(getattr(order, "total_bs", 0) or 0)
    paid = float(getattr(order, "paid_amount_usd", 0) or 0)
    debt = max(0.0, round(total_usd - paid, 2))
    status_label = {
        "COMPLETED": "Completado",
        "REFUNDED": "Reembolsado",
        "PARTIAL_REFUND": "Reembolso parcial",
    }.get(str(getattr(order, "status", "") or ""), str(getattr(order, "status", "") or "-"))
    pay_status = {"PAID": "Pagado", "PARTIAL": "Abono parcial", "UNPAID": "Pendiente"}.get(
        str(getattr(order, "payment_status", "") or ""), str(getattr(order, "payment_status", "") or "-")
    )

    due = getattr(order, "due_date", None)
    due_text = due.strftime("%Y/%m/%d") if hasattr(due, "strftime") else "-"

    created = getattr(order, "created_at", None)
    terms_days = None
    if debt > 0 and due is not None and created is not None and hasattr(due, "date") and hasattr(created, "date"):
        terms_days = (due.date() - created.date()).days

    client_lines = [
        f"{getattr(order, 'client_name', '') or 'Cliente General'}",
        f"RIF: {getattr(client_obj, 'rif', '') or '-'}" if client_obj else "",
        f"Teléfono: {getattr(client_obj, 'phone', '') or '-'}" if client_obj else "",
        f"Dirección: {getattr(client_obj, 'address', '') or '-'}" if client_obj else "",
        f"Plazo: {terms_days} días" if terms_days is not None and terms_days > 0 else "",
        f"Vence: {due_text}" if debt > 0 else "",
        f"Deuda actual: {money(getattr(client_obj, 'debt', 0) or 0)}"
        if debt > 0 and client_obj and float(getattr(client_obj, "debt", 0) or 0) > 0
        else "",
    ]
    company_lines = [
        f"RIF: {company_dict['rif'] or '-'}",
        f"Dirección: {company_dict['address'] or '-'}",
        f"Teléfono: {company_dict['phone'] or '-'}",
        f"Email: {company_dict['email']}" if company_dict.get("email") else "",
        f"Vendedor: {vendor_name}" if vendor_name else "",
    ]

    totals = [
        ("Subtotal USD", money(getattr(order, "base_amount_usd", 0) or 0), False),
        ("IVA", money(getattr(order, "tax_amount_usd", 0) or 0), False),
    ]
    if float(getattr(order, "igtf_amount_usd", 0) or 0) > 0:
        totals.append(("IGTF", money(getattr(order, "igtf_amount_usd", 0) or 0), False))
    totals.append(("TOTAL USD", money(total_usd), True))
    totals.append(("Total Bs", money(total_bs, "Bs."), False))
    totals.append(("Tasa BCV", f"{rate:,.2f} Bs/$" if rate else "-", False))
    if debt > 0:
        totals.append(("Abonado", money(paid), False))
        totals.append(("Saldo", money(debt), True))

    payments = []
    raw_splits = getattr(order, "payment_splits", None)
    if raw_splits:
        try:
            splits = json.loads(raw_splits) or {}
        except Exception:
            splits = {}
        labels = {
            "cashUsd": ("Efectivo USD", "$"),
            "cashBs": ("Efectivo Bs", "Bs."),
            "cardPos": ("Punto de Venta", "Bs."),
            "pagoMovil": ("Pago Móvil", "Bs."),
            "transferBs": ("Transferencia Bs", "Bs."),
            "zelle": ("Zelle", "$"),
            "usdt": ("USDT", "$"),
        }
        for key, value in splits.items():
            if not value:
                continue
            label, sym = labels.get(key, (key, "$"))
            payments.append(f"{label}: {money(value, sym)}")
    if getattr(order, "payment_reference", None):
        payments.append(f"Referencia: {order.payment_reference}")
    if float(getattr(order, "change_usd", 0) or 0) > 0:
        payments.append(f"Vuelto: {money(order.change_usd)}")

    build_a4_document(
        pdf_path=pdf_path,
        title="COMPROBANTE DE VENTA",
        doc_no=f"Nro: {getattr(order, 'order_no', '-')}",
        meta_lines=[
            f"Fecha: {getattr(order, 'created_at', None).strftime('%Y/%m/%d %H:%M') if hasattr(getattr(order, 'created_at', None), 'strftime') else ve_now()}",
            f"Estado: {status_label} · {pay_status}",
        ],
        company=company_dict,
        left_title="EMPRESA",
        left_lines=company_lines,
        right_title="CLIENTE",
        right_lines=client_lines,
        columns=ITEM_COLUMNS,
        rows=_item_rows(items),
        totals=totals,
        notes=("PAGOS", payments) if payments else None,
        footer_note="Documento de control interno — generado por TOS ERP",
    )


DELIVERY_COLUMNS = (
    ("SKU / OEM", 0.20, "left"),
    ("Descripción", 0.50, "left"),
    ("Cant.", 0.14, "center"),
    ("Unidad", 0.16, "center"),
)


def _delivery_rows(items) -> list:
    """送货单只出数量，不出价格（避免把成本/售价带到客户手上）。"""
    rows = []
    for item in items:
        oem = str(_field(item, "oem", "") or "")
        name = str(_field(item, "name", "") or "")
        qty = float(_field(item, "quantity", 0) or 0)
        unit_code = str(_field(item, "unit_code", "") or "").strip().casefold()
        if unit_code in {"box", "caja", "packaging"}:
            unit = "Caja"
        elif unit_code:
            unit = unit_code[:1].upper() + unit_code[1:]
        else:
            unit = "Und."
        rows.append([oem, name, f"{qty:g}", unit])
    return rows


def build_delivery_note_pdf(
    *,
    pdf_path: str,
    order,
    items: Sequence,
    client_obj=None,
    settings=None,
    vendor_name: Optional[str] = None,
) -> None:
    """送货单 / 签收单（A4）：赊销出货时客户签收用，不含金额与价格。"""
    company_dict = company_from_settings(settings)
    created = getattr(order, "created_at", None)
    date_text = created.strftime("%Y/%m/%d %H:%M") if hasattr(created, "strftime") else ve_now()

    # 批发单可以指定与客户档案不同的送货地址
    delivery_address = getattr(order, "delivery_address", None) or (
        getattr(client_obj, "address", "") if client_obj else ""
    )
    client_lines = [
        f"{getattr(order, 'client_name', '') or 'Cliente General'}",
        f"RIF: {getattr(client_obj, 'rif', '') or '-'}" if client_obj else "",
        f"Teléfono: {getattr(client_obj, 'phone', '') or '-'}" if client_obj else "",
        f"Dirección: {delivery_address or '-'}",
    ]

    delivery_day = getattr(order, "delivery_date", None)
    client_ref = getattr(order, "client_ref", None)
    extra_meta = []
    if delivery_day:
        # date 或 datetime 都兼容
        extra_meta.append(
            f"Entrega: {delivery_day.strftime('%Y/%m/%d') if hasattr(delivery_day, 'strftime') else delivery_day}"
        )
    if client_ref:
        extra_meta.append(f"Ref. cliente: {client_ref}")
    company_lines = [
        f"RIF: {company_dict['rif'] or '-'}",
        f"Dirección: {company_dict['address'] or '-'}",
        f"Teléfono: {company_dict['phone'] or '-'}",
        f"Email: {company_dict['email']}" if company_dict.get("email") else "",
        f"Despachado por: {vendor_name}" if vendor_name else "",
    ]

    rows = _delivery_rows(items)
    total_units = sum(float(row[2].replace(",", "")) for row in rows) if rows else 0.0
    totals = [
        ("Líneas", str(len(rows)), False),
        ("Unidades totales", f"{total_units:g}", True),
    ]

    build_a4_document(
        pdf_path=pdf_path,
        title="NOTA DE ENTREGA",
        doc_no=f"Nro: {getattr(order, 'order_no', '-')}",
        meta_lines=[
            f"Fecha: {date_text}",
            "Documento de entrega — no sustituye factura",
            *extra_meta,
        ],
        company=company_dict,
        left_title="EMPRESA",
        left_lines=company_lines,
        right_title="CLIENTE",
        right_lines=client_lines,
        columns=DELIVERY_COLUMNS,
        rows=rows,
        totals=totals,
        notes=(
            "CONDICIONES",
            [
                "Recibido conforme: se verificó cantidad y estado de la mercancía.",
                "Este documento no es una factura fiscal ni genera cobro por sí mismo.",
            ],
        ),
        signatures=["Entregado por", "Recibido por (Nombre / Firma)", "Fecha de recepción"],
        footer_note="Documento de control interno — generado por TOS ERP",
    )


def build_purchase_order_pdf(
    *,
    pdf_path: str,
    po,
    supplier_obj=None,
    items: Sequence,
    settings=None,
    vendor_name: Optional[str] = None,
    rate: Optional[float] = None,
) -> None:
    """采购订单 A4。rate 优先用下单快照，缺失时用调用方传入的当前汇率。"""
    company_dict = company_from_settings(settings)
    total_usd = float(getattr(po, "total_amount_usd", 0) or 0)
    snap_rate = float(getattr(po, "bcv_rate", 0) or 0)
    use_rate = snap_rate or float(rate or 0)
    total_bs = round(total_usd * use_rate, 2) if use_rate else 0.0

    status_label = {
        "PENDING": "Pendiente",
        "RECEIVED": "Cargado al inventario",
        "PARTIAL": "Recepción parcial",
        "CANCELLED": "Anulado",
        "OPENING": "Saldo inicial",
    }.get(str(getattr(po, "status", "") or ""), str(getattr(po, "status", "") or "-"))

    expected = getattr(po, "expected_date", None)
    due = getattr(po, "due_date", None)
    terms = int(getattr(po, "payment_terms_days", 0) or 0)

    supplier_lines = [
        f"{getattr(po, 'supplier_name', None) or getattr(supplier_obj, 'name', '-')}",
        f"Contacto: {getattr(supplier_obj, 'contact_person', '') or '-'}" if supplier_obj else "",
        f"Teléfono: {getattr(supplier_obj, 'phone', '') or '-'}" if supplier_obj else "",
        f"Dirección: {getattr(supplier_obj, 'address', '') or '-'}" if supplier_obj else "",
        f"Factura proveedor: {getattr(po, 'supplier_invoice_no', '') or '-'}",
    ]
    company_lines = [
        f"RIF: {company_dict['rif'] or '-'}",
        f"Dirección: {company_dict['address'] or '-'}",
        f"Teléfono: {company_dict['phone'] or '-'}",
        f"Email: {company_dict['email']}" if company_dict.get("email") else "",
        f"Comprador: {vendor_name}" if vendor_name else "",
    ]

    totals = [
        ("TOTAL USD", money(total_usd), True),
        ("Total Bs", money(total_bs, "Bs.") if use_rate else "-", False),
        ("Tasa aplicada", f"{use_rate:,.2f} Bs/$" if use_rate else "No registrada", False),
    ]
    if terms <= 0:
        totals.append(("Condición", "Contado", False))
    else:
        totals.append(("Condición", f"Crédito {terms} días", False))
    if due is not None and hasattr(due, "strftime"):
        totals.append(("Vence", due.strftime("%Y/%m/%d"), False))

    meta = [
        f"Fecha: {getattr(po, 'created_at', None).strftime('%Y/%m/%d %H:%M') if hasattr(getattr(po, 'created_at', None), 'strftime') else ve_now()}",
        f"Estado: {status_label}",
        f"Entrega estimada: {expected.strftime('%Y/%m/%d') if hasattr(expected, 'strftime') else '-'}",
    ]
    notes = None
    if getattr(po, "notes", None):
        notes = ("OBSERVACIONES", [po.notes])

    build_a4_document(
        pdf_path=pdf_path,
        title="ORDEN DE COMPRA",
        doc_no=f"Nro: {getattr(po, 'po_no', '-')}",
        meta_lines=meta,
        company=company_dict,
        left_title="EMPRESA",
        left_lines=company_lines,
        right_title="PROVEEDOR",
        right_lines=supplier_lines,
        columns=(
            ("#", 0.05, "center"),
            ("Descripción", 0.38, "left"),
            ("SKU / Ref", 0.17, "left"),
            ("Cant.", 0.10, "center"),
            ("P. Unit", 0.15, "right"),
            ("Importe", 0.15, "right"),
        ),
        rows=[
            [
                str(index + 1),
                (_field(item, "name", "") or "").strip() or f"Producto {_field(item, 'oem', '') or ''}".strip(),
                _field(item, "oem", "") or "",
                f"{float(_field(item, 'quantity', 0) or 0):g}",
                money(_field(item, "price", _field(item, "unit_price", 0)) or 0),
                money(
                    float(_field(item, "price", _field(item, "unit_price", 0)) or 0)
                    * float(_field(item, "quantity", 0) or 0)
                ),
            ]
            for index, item in enumerate(items)
        ],
        totals=totals,
        notes=notes,
        signatures=("Firma quien entrega", "Firma / Sello receptor"),
        footer_note="Documento generado por TOS ERP",
    )


SHIFT_CLOSE_COLUMNS = (
    ("Canal", 0.34, "left"),
    ("Sistema", 0.22, "right"),
    ("Real", 0.22, "right"),
    ("Diferencia", 0.22, "right"),
)


def build_shift_close_pdf(
    *,
    pdf_path: str,
    record,
    settings=None,
    company_name: Optional[str] = None,
    operator_label: str = "Operador",
) -> None:
    """Cierre de caja (Acta Z) A4：各渠道系统 vs 实盘、差额、备注与签字。"""
    company_dict = company_from_settings(settings)
    rate = float(getattr(record, "bcv_rate_snapshot", 0) or 0)

    channels = [
        ("Efectivo USD", "$", record.system_cash_usd, record.actual_cash_usd),
        ("Efectivo Bs", "Bs ", record.system_cash_bs, record.actual_cash_bs),
        ("Pago Móvil", "Bs ", record.system_pago_movil, record.actual_pago_movil),
        ("Card POS", "Bs ", record.system_card_pos, record.actual_card_pos),
        ("Transferencia", "Bs ", record.system_transfer_bs, record.actual_transfer_bs),
        ("Zelle", "$", record.system_zelle, record.actual_zelle),
        ("USDT", "$", record.system_usdt, record.actual_usdt),
    ]

    rows = []
    total_diff_usd = 0.0
    for label, unit, system, actual in channels:
        system = float(system or 0)
        actual = float(actual or 0)
        diff = round(actual - system, 2)
        if unit == "Bs ":
            total_diff_usd += diff / rate if rate else 0
        else:
            total_diff_usd += diff
        rows.append(
            [
                label,
                f"{unit}{system:,.2f}",
                f"{unit}{actual:,.2f}",
                f"{unit}{diff:+,.2f}" if abs(diff) >= 0.005 else f"{unit}0.00",
            ]
        )

    totals = [
        ("Tasa BCV", f"{rate:,.2f}", False),
        ("Ventas del día (USD)", f"${float(getattr(record, 'total_revenue_usd', 0) or 0):,.2f}", True),
        ("Diferencia total (USD equiv.)", f"${total_diff_usd:+,.2f}", True),
    ]

    build_a4_document(
        pdf_path=pdf_path,
        title="ACTA DE CIERRE DE CAJA",
        doc_no=f"Nro: Z-{getattr(record, 'id', '-')}",
        meta_lines=[
            f"Fecha de cierre: {getattr(record, 'closed_at', '-')}",
            f"Operador: {getattr(record, 'operator', '-')}",
            "Documento interno — arqueo de caja (Cierre Z)",
        ],
        company=company_dict,
        left_title="EMPRESA",
        left_lines=[
            f"RIF: {company_dict['rif'] or '-'}",
            f"Dirección: {company_dict['address'] or '-'}",
            f"Teléfono: {company_dict['phone'] or '-'}",
            f"Despachado por: {operator_label}",
        ],
        right_title="RESUMEN FISCAL",
        right_lines=[
            f"Base imponible: ${float(getattr(record, 'total_base_amount_usd', 0) or 0):,.2f}",
            f"IVA: ${float(getattr(record, 'total_iva_amount_usd', 0) or 0):,.2f}",
            f"IGTF: ${float(getattr(record, 'total_igtf_amount_usd', 0) or 0):,.2f}",
        ],
        columns=SHIFT_CLOSE_COLUMNS,
        rows=rows,
        totals=totals,
        notes=(
            "OBSERVACIONES",
            [
                f"Notas / autorizado: {getattr(record, 'notes', '') or 'Sin notas'}",
                "Los montos en Bs se comparan contra el sistema a la tasa de cierre indicada.",
            ],
        ),
        signatures=["Contado por", "Revisado por", "Aprobado por"],
        footer_note="Documento de control interno — generado por TOS ERP",
    )
