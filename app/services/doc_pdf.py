"""统一 A4 单据 PDF（订单 / 报价单 / 采购单）。

单一事实源：抬头、双方信息、明细表、合计、备注、签名、页脚页码都在这里。
不要在别处再拼 A4 排版；新增单据类型只加一个 build_* 函数。

纸张固定 A4（210×297mm）。字体 Noto Sans（见 quotation_pdf.register_fonts）。
"""

from __future__ import annotations

import json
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
    NextPageTemplate,
    PageBreak,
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
        "company": ParagraphStyle("Company", fontSize=17, leading=21, fontName=f"{FONT_FAMILY}-Bold", textColor=INK),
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
        "td_desc": ParagraphStyle("TdDesc", fontSize=8, leading=10, textColor=INK_SOFT, splitLongWords=1),
        "td_code": ParagraphStyle("TdCode", fontSize=7, leading=9, textColor=INK_SOFT, splitLongWords=1),
        "td_small": ParagraphStyle("TdSmall", fontSize=7.5, leading=10, textColor=MUTED),
        "td_right": ParagraphStyle("TdRight", fontSize=8.5, leading=12, alignment=TA_RIGHT, textColor=INK_SOFT),
        "td_center": ParagraphStyle("TdCenter", fontSize=8.5, leading=12, alignment=TA_CENTER, textColor=INK_SOFT),
        "total_label": ParagraphStyle("TotalLabel", fontSize=9, leading=13, alignment=TA_RIGHT, textColor=INK_SOFT),
        "total_value": ParagraphStyle("TotalValue", fontSize=9, leading=13, alignment=TA_RIGHT, textColor=INK_SOFT),
        "total_label_em": ParagraphStyle("TotalLabelEm", fontSize=10.5, leading=15, alignment=TA_RIGHT,
                                         fontName=f"{FONT_FAMILY}-Bold", textColor=INK),
        "total_value_em": ParagraphStyle("TotalValueEm", fontSize=10.5, leading=15, alignment=TA_RIGHT,
                                         fontName=f"{FONT_FAMILY}-Bold", textColor=INK),
        "grand_total_label": ParagraphStyle("GrandTotalLabel", fontSize=9, leading=12,
                                            fontName=f"{FONT_FAMILY}-Bold", textColor=MUTED),
        "grand_total_value": ParagraphStyle("GrandTotalValue", fontSize=15, leading=19,
                                            fontName=f"{FONT_FAMILY}-Bold", textColor=INK),
        "grand_total_label_right": ParagraphStyle("GrandTotalLabelRight", fontSize=9, leading=12, alignment=TA_RIGHT,
                                                  fontName=f"{FONT_FAMILY}-Bold", textColor=MUTED),
        "grand_total_value_right": ParagraphStyle("GrandTotalValueRight", fontSize=15, leading=19, alignment=TA_RIGHT,
                                                  fontName=f"{FONT_FAMILY}-Bold", textColor=INK),
        "note": ParagraphStyle("Note", fontSize=8, leading=11.5, textColor=INK_SOFT),
        "sign": ParagraphStyle("Sign", fontSize=8, leading=11, textColor=MUTED),
        "foot": ParagraphStyle("Foot", fontSize=7.5, leading=10, textColor=MUTED),
    }


class _NumberedCanvas(_canvas.Canvas):
    """两遍渲染，页脚才能写出「Página x de y」。"""

    def __init__(
        self,
        *args,
        footer_note: str = "",
        show_page_numbers: bool = True,
        footer_band: Optional[tuple] = None,
        footer_totals: Optional[Sequence[tuple]] = None,
        **kwargs,
    ):
        super().__init__(*args, **kwargs)
        self._footer_note = footer_note
        self._show_page_numbers = show_page_numbers
        self._footer_band = footer_band
        self._footer_totals = footer_totals
        self._pages = []

    def showPage(self):
        self._pages.append(dict(self.__dict__))
        self._startPage()

    def save(self):
        total = len(self._pages)
        for index, state in enumerate(self._pages, start=1):
            self.__dict__.update(state)
            self._draw_footer(total)
            if (self._footer_band or self._footer_totals) and index == total:
                self._draw_footer_summary()
            super().showPage()
        super().save()

    def _draw_footer_summary(self):
        """Subtotal/IVA/Tasa + USD/BS 汇总固定在最后一页页底。"""
        self.saveState()
        y0 = MARGIN
        band_height = 22 * mm
        inset = 4 * mm
        value_x = PAGE_W - MARGIN - 4 * mm

        if self._footer_totals:
            row_count = len(self._footer_totals)
            spacing = 4.5 * mm
            label_x = PAGE_W - MARGIN - 40 * mm
            line_y = 40 * mm + (row_count - 1) * spacing + 5 * mm
            self.setStrokeColor(LINE)
            self.setLineWidth(0.6)
            self.line(MARGIN, line_y, PAGE_W - MARGIN, line_y)
            self.setFont(FONT_FAMILY, 9)
            self.setFillColor(INK_SOFT)
            for index, (label, value, *_rest) in enumerate(reversed(self._footer_totals)):
                y = 40 * mm + index * spacing
                self.drawRightString(label_x, y, str(label))
                self.drawRightString(value_x, y, str(value))

        if self._footer_band:
            left, right = self._footer_band
            self.setFillColor(HEAD_BG)
            self.rect(MARGIN, y0, CONTENT_W, band_height, fill=1, stroke=0)
            self.setStrokeColor(INK)
            self.setLineWidth(1.0)
            self.line(MARGIN, y0 + band_height, PAGE_W - MARGIN, y0 + band_height)
            self.setStrokeColor(LINE)
            self.setLineWidth(0.6)
            self.line(MARGIN, y0, PAGE_W - MARGIN, y0)
            self.setFillColor(MUTED)
            self.setFont(f"{FONT_FAMILY}-Bold", 9)
            self.drawString(MARGIN + inset, y0 + 13 * mm, left[0])
            self.drawRightString(PAGE_W - MARGIN - inset, y0 + 13 * mm, right[0])
            self.setFillColor(INK)
            self.setFont(f"{FONT_FAMILY}-Bold", 15)
            self.drawString(MARGIN + inset, y0 + 4 * mm, left[1])
            self.drawRightString(PAGE_W - MARGIN - inset, y0 + 4 * mm, right[1])
        self.restoreState()

    def _draw_footer(self, total: int):
        if not self._footer_note and not self._show_page_numbers:
            return
        self.saveState()
        y = 9 * mm
        self.setStrokeColor(LINE)
        self.setLineWidth(0.6)
        self.line(MARGIN, y + 6, PAGE_W - MARGIN, y + 6)
        self.setFont(FONT_FAMILY, 7.5)
        self.setFillColor(MUTED)
        if self._footer_note:
            self.drawString(MARGIN, y, self._footer_note)
        if self._show_page_numbers:
            self.drawRightString(PAGE_W - MARGIN, y, f"Página {self._pageNumber} de {total}")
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
        ("TOPPADDING", (0, 0), (-1, -1), 6),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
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
        for (label, _, align), value in zip(columns, row):
            if label == "Código":
                style = st["td_code"]
            elif label == "Descripción":
                style = st["td_desc"]
            else:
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
        ("TOPPADDING", (0, 0), (-1, -1), 3),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
        ("TOPPADDING", (0, 0), (-1, 0), 5),
        ("BOTTOMPADDING", (0, 0), (-1, 0), 5),
        ("LEFTPADDING", (0, 0), (-1, -1), 4),
        ("RIGHTPADDING", (0, 0), (-1, -1), 4),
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


def _dual_currency_totals(left, right, st):
    """底部左右双币种合计：左 USD / 右 Bs，通栏强调。"""
    left_cell = [
        _p(esc(left[0]), st["grand_total_label"]),
        _p(esc(left[1]), st["grand_total_value"]),
    ]
    right_cell = [
        _p(esc(right[0]), st["grand_total_label_right"]),
        _p(esc(right[1]), st["grand_total_value_right"]),
    ]
    table = Table([[left_cell, right_cell]], colWidths=[CONTENT_W / 2, CONTENT_W / 2])
    table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), HEAD_BG),
        ("LINEABOVE", (0, 0), (-1, 0), 1.0, INK),
        ("LINEBELOW", (0, 0), (-1, 0), 0.6, LINE),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("TOPPADDING", (0, 0), (-1, -1), 8),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
        ("LEFTPADDING", (0, 0), (-1, -1), 10),
        ("RIGHTPADDING", (0, 0), (-1, -1), 10),
    ]))
    return table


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
    currency_totals: Optional[tuple] = None,
    notes: Optional[tuple] = None,
    signatures: Optional[Sequence[str]] = None,
    footer_note: str = "",
    show_page_numbers: bool = True,
    pin_currency_totals: bool = False,
    rows_per_page: int = 0,
) -> None:
    st = _styles()
    page_size = rows_per_page if rows_per_page and rows_per_page > 0 else max(1, len(rows))
    chunks = [list(rows[i : i + page_size]) for i in range(0, len(rows), page_size)] or [[]]

    story = []
    for page_index, chunk in enumerate(chunks):
        if page_index == 0:
            story += [
                _header_block(title, doc_no, meta_lines, company, st),
                Spacer(1, 5),
                _parties(left_title, left_lines, right_title, right_lines, st),
                Spacer(1, 5),
            ]
        else:
            if pin_currency_totals and page_index == len(chunks) - 1:
                story.append(NextPageTemplate("last"))
            story.append(PageBreak())
        story.append(_items_table(columns, chunk, st))

    if not pin_currency_totals:
        story += [Spacer(1, 6), _totals_table(totals, st)]
        if currency_totals:
            story += [Spacer(1, 8), _dual_currency_totals(currency_totals[0], currency_totals[1], st)]
    if notes:
        story += [Spacer(1, 10), _notes_block(notes[0], notes[1], st)]
    if signatures:
        story += [Spacer(1, 14), _signatures(signatures, st)]
    story.append(Spacer(1, 10))

    # 固定页底时：普通页尽量多放内容，最后一页为金额区预留空间。
    full_bottom = 18 * mm
    last_bottom = (64 + max(0, len(totals) - 5) * 5) * mm
    doc = BaseDocTemplate(
        pdf_path,
        pagesize=A4,
        leftMargin=MARGIN,
        rightMargin=MARGIN,
        topMargin=MARGIN,
        bottomMargin=full_bottom,
        title=f"{title} {doc_no}",
        author=company.get("name") or "TOS ERP",
    )
    full_frame = Frame(MARGIN, full_bottom, CONTENT_W, PAGE_H - MARGIN - full_bottom, id="body")
    last_frame = Frame(MARGIN, last_bottom, CONTENT_W, PAGE_H - MARGIN - last_bottom, id="last")
    if pin_currency_totals:
        templates = [PageTemplate(id="last", frames=[last_frame])]
        if len(chunks) > 1:
            templates.insert(0, PageTemplate(id="full", frames=[full_frame]))
    else:
        templates = [PageTemplate(id="a4", frames=[full_frame])]
    doc.addPageTemplates(templates)
    doc.build(
        story,
        canvasmaker=lambda *a, **kw: _NumberedCanvas(
            *a,
            footer_note=footer_note,
            show_page_numbers=show_page_numbers,
            footer_band=currency_totals if pin_currency_totals and currency_totals else None,
            footer_totals=totals if pin_currency_totals else None,
            **kw,
        ),
    )


# ───────────────────────── 单据构建器 ─────────────────────────

def company_from_settings(settings) -> dict:
    name = (getattr(settings, "company_name", "") or "TOS ERP").strip()
    rif = (getattr(settings, "rif", "") or "").strip()
    address = (getattr(settings, "address", "") or "").strip()
    phone = (getattr(settings, "phone", "") or "").strip()
    issuer_phone = (getattr(settings, "issuer_phone", "") or "").strip()
    email = (getattr(settings, "email", "") or "").strip()
    meta = " · ".join(x for x in (f"RIF: {rif}" if rif else "", address, phone, email) if x)
    return {
        "name": name,
        "rif": rif,
        "address": address,
        "phone": phone,
        "issuer_phone": issuer_phone,
        "email": email,
        "meta": meta,
    }


ITEM_COLUMNS = (
    ("Código", 0.13, "left"),
    ("Descripción", 0.49, "left"),
    ("P. Unidad", 0.14, "right"),
    ("Cant.", 0.08, "center"),
    ("Total", 0.16, "right"),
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
    payment_status = str(getattr(order, "payment_status", "") or "").upper()
    # 赊账/未结清走送货签收单；POS 现结走销售凭证。版式相同，只切标题。
    doc_title = "NOTA DE ENTREGA" if payment_status in {"UNPAID", "PARTIAL"} else "COMPROBANTE DE VENTA"

    client_lines = [
        f"Código: {getattr(client_obj, 'client_code', '') or '-'}",
        f"Nombre: {getattr(order, 'client_name', '') or getattr(client_obj, 'name', '') or 'Cliente General'}",
        f"RIF: {getattr(client_obj, 'rif_or_cedula', '') or '-'}",
        f"Dirección: {getattr(client_obj, 'address', '') or '-'}",
        f"Teléfono: {getattr(client_obj, 'phone', '') or '-'}",
    ]
    company_lines = [
        f"RIF: {company_dict['rif'] or '-'}",
        f"Dirección: {company_dict['address'] or '-'}",
        f"Vendedor: {vendor_name or '-'}",
        f"Tel. vendedor: {company_dict['issuer_phone'] or '-'}",
        f"Tel. empresa: {company_dict['phone'] or '-'}",
    ]

    base_usd = float(getattr(order, "base_amount_usd", 0) or 0)
    tax_usd = float(getattr(order, "tax_amount_usd", 0) or 0)
    igtf_usd = float(getattr(order, "igtf_amount_usd", 0) or 0)
    gross_usd = float(getattr(order, "gross_amount_usd", 0) or 0)
    discount_usd = float(getattr(order, "discount_amount_usd", 0) or 0)
    discount_pct = float(getattr(order, "client_discount_percent", 0) or 0)

    totals = []
    if discount_usd > 0.009:
        totals.extend([
            ("Importe bruto USD", money(gross_usd), False),
            (f"Descuento cliente ({discount_pct:g}%)", f"- {money(discount_usd)}", False),
        ])
    totals.extend([
        ("Subtotal USD", money(base_usd), False),
        ("Subtotal Bs", money(base_usd * rate, "Bs."), False),
        ("IVA USD", money(tax_usd), False),
        ("IVA Bs", money(tax_usd * rate, "Bs."), False),
    ])
    if igtf_usd > 0:
        totals.append(("IGTF USD", money(igtf_usd), False))
        totals.append(("IGTF Bs", money(igtf_usd * rate, "Bs."), False))
    totals.append(("Tasa BCV", f"{rate:,.2f} Bs/$" if rate else "-", False))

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
        title=doc_title,
        doc_no=f"Nro: {getattr(order, 'order_no', '-')}",
        meta_lines=[
            f"Fecha: {getattr(order, 'created_at', None).strftime('%Y/%m/%d %H:%M') if hasattr(getattr(order, 'created_at', None), 'strftime') else ve_now()}",
        ],
        company=company_dict,
        left_title="EMPRESA",
        left_lines=company_lines,
        right_title="CLIENTE",
        right_lines=client_lines,
        columns=ITEM_COLUMNS,
        rows=_item_rows(items),
        totals=totals,
        currency_totals=(
            ("TOTAL USD:", money(total_usd)),
            ("TOTAL BS:", money(total_bs, "Bs.")),
        ),
        notes=("PAGOS", payments) if payments else None,
        footer_note="",
        show_page_numbers=False,
        pin_currency_totals=True,
        rows_per_page=12,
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
    show_costs: bool = True,
) -> None:
    """采购订单 A4。show_costs=False 时生成收货联：只显示数量，不显示价格与总额。"""
    company_dict = company_from_settings(settings)
    total_usd = float(getattr(po, "total_amount_usd", 0) or 0)
    base_usd = float(getattr(po, "base_amount_usd", 0) or 0)
    iva_usd = float(getattr(po, "iva_amount_usd", 0) or 0)
    igtf_usd = float(getattr(po, "igtf_amount_usd", 0) or 0)
    snap_rate = float(getattr(po, "bcv_rate", 0) or 0)
    use_rate = snap_rate or float(rate or 0)
    total_bs = round(total_usd * use_rate, 2) if use_rate else 0.0

    status_label = {
        "PENDING": "Pendiente",
        "RECEIVED": "Cargado al inventario",
        "PARTIAL": "Recepción parcial",
        "PARTIALLY_RECEIVED": "Recepción parcial",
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

    meta = [
        f"Fecha: {getattr(po, 'created_at', None).strftime('%Y/%m/%d %H:%M') if hasattr(getattr(po, 'created_at', None), 'strftime') else ve_now()}",
        f"Estado: {status_label}",
        f"Entrega estimada: {expected.strftime('%Y/%m/%d') if hasattr(expected, 'strftime') else '-'}",
    ]
    notes = None
    if getattr(po, "notes", None):
        notes = ("OBSERVACIONES", [po.notes])

    if show_costs:
        columns = (
            ("#", 0.05, "center"),
            ("Descripción", 0.38, "left"),
            ("SKU / Ref", 0.17, "left"),
            ("Cant.", 0.10, "center"),
            ("P. Unit", 0.15, "right"),
            ("Importe", 0.15, "right"),
        )
        rows = [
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
        ]
        totals = [
            ("Base USD", money(base_usd), False),
            ("IVA USD", money(iva_usd), False),
            ("IGTF USD", money(igtf_usd), False),
            ("TOTAL USD", money(total_usd), True),
            ("Total Bs", money(total_bs, "Bs.") if use_rate else "-", False),
            ("Tasa aplicada", f"{use_rate:,.2f} Bs/$" if use_rate else "No registrada", False),
        ]
        title = "ORDEN DE COMPRA"
    else:
        received_map = {}
        try:
            for received in json.loads(getattr(po, "received_items_json", None) or "[]"):
                key = (
                    (received.get("oem") or "").strip().upper(),
                    (received.get("brand") or "GENERAL").strip().upper() or "GENERAL",
                )
                received_map[key] = received_map.get(key, 0) + int(received.get("received_quantity") or 0)
        except Exception:
            received_map = {}

        columns = (
            ("#", 0.06, "center"),
            ("Descripción", 0.42, "left"),
            ("SKU / Ref", 0.20, "left"),
            ("Pedido", 0.10, "center"),
            ("Recibido", 0.11, "center"),
            ("Pendiente", 0.11, "center"),
        )
        rows = []
        total_ordered = 0.0
        total_received = 0.0
        total_pending = 0.0
        for index, item in enumerate(items):
            key = (
                (_field(item, "oem", "") or "").strip().upper(),
                (_field(item, "brand", "GENERAL") or "GENERAL").strip().upper() or "GENERAL",
            )
            ordered = float(_field(item, "quantity", 0) or 0)
            received = float(received_map.get(key, 0) or 0)
            pending = max(ordered - received, 0)
            total_ordered += ordered
            total_received += min(received, ordered)
            total_pending += pending
            rows.append([
                str(index + 1),
                (_field(item, "name", "") or "").strip() or f"Producto {_field(item, 'oem', '') or ''}".strip(),
                _field(item, "oem", "") or "",
                f"{ordered:g}",
                f"{received:g}",
                f"{pending:g}",
            ])
        totals = [
            ("Líneas", str(len(items)), True),
            ("Unidades pedidas", f"{total_ordered:g}", False),
            ("Unidades recibidas", f"{total_received:g}", False),
            ("Unidades pendientes", f"{total_pending:g}", False),
        ]
        title = "ORDEN DE COMPRA · RECEPCIÓN"

    if terms <= 0:
        totals.append(("Condición", "Contado", False))
    else:
        totals.append(("Condición", f"Crédito {terms} días", False))
    if due is not None and hasattr(due, "strftime"):
        totals.append(("Vence", due.strftime("%Y/%m/%d"), False))

    build_a4_document(
        pdf_path=pdf_path,
        title=title,
        doc_no=f"Nro: {getattr(po, 'po_no', '-')}",
        meta_lines=meta,
        company=company_dict,
        left_title="EMPRESA",
        left_lines=company_lines,
        right_title="PROVEEDOR",
        right_lines=supplier_lines,
        columns=columns,
        rows=rows,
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
    movements=None,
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

    opening_usd = float(getattr(record, "opening_float_usd", 0) or 0)
    opening_bs = float(getattr(record, "opening_float_bs", 0) or 0)
    totals = [
        ("Tasa BCV", f"{rate:,.2f}", False),
        ("Ventas del día (USD)", f"${float(getattr(record, 'total_revenue_usd', 0) or 0):,.2f}", True),
        ("Fondo inicial", f"${opening_usd:,.2f} / Bs {opening_bs:,.2f}", False),
        ("Diferencia total (USD equiv.)", f"${total_diff_usd:+,.2f}", True),
    ]

    build_a4_document(
        pdf_path=pdf_path,
        title="ACTA DE CIERRE DE CAJA",
        doc_no=f"Nro: Z-{getattr(record, 'id', '-')}",
        meta_lines=[
            f"Apertura: {getattr(record, 'opened_at', None) or '-'}",
            f"Cierre: {getattr(record, 'closed_at', '-')}",
            f"Operador: {getattr(record, 'operator', '-')} / Cerró: {getattr(record, 'closed_by', '') or '-'}",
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
                f"Fondo inicial: ${opening_usd:,.2f} + Bs {opening_bs:,.2f}",
                *[
                    f"{m.movement_type} {float(m.amount):,.2f} {m.currency}"
                    + (f" · {m.reference}" if getattr(m, "reference", "") else "")
                    for m in (movements or [])[:8]
                ],
                f"Autorizado por: {getattr(record, 'authorized_by', '') or '-'}",
                f"Motivo de diferencia: {getattr(record, 'difference_reason', '') or '-'}",
                f"Notas: {getattr(record, 'notes', '') or 'Sin notas'}",
                "Los montos en Bs se comparan contra el sistema a la tasa de cierre indicada.",
            ],
        ),
        signatures=["Contado por", "Revisado por", "Aprobado por"],
        footer_note="Documento de control interno — generado por TOS ERP",
    )


DAILY_CLOSE_COLUMNS = (
    ("Turno", 0.12, "left"),
    ("Cajero", 0.25, "left"),
    ("Cierre", 0.20, "left"),
    ("Sistema USD", 0.14, "right"),
    ("Real USD", 0.14, "right"),
    ("Diferencia", 0.15, "right"),
)


def build_daily_close_pdf(
    *,
    pdf_path: str,
    date: str,
    rows: Sequence[dict],
    totals: dict,
    settings=None,
    company_name: Optional[str] = None,
    generated_by: str = "Administrador",
) -> None:
    """Acta de cierre diario: consolida varios turnos sin cambiar su归属. """
    company_dict = company_from_settings(settings)
    table_rows = []
    for row in rows:
        if row.get("status") != "CLOSED":
            continue
        system = float(row.get("system_total_usd") or 0)
        actual = float(row.get("actual_total_usd") or 0)
        diff = float(row.get("difference_usd") or 0)
        table_rows.append(
            [
                f"Z-{row.get('id', '-')}",
                row.get("operator") or "-",
                (row.get("closed_at") or "-")[:16],
                f"${system:,.2f}",
                f"${actual:,.2f}",
                f"${diff:+,.2f}" if abs(diff) >= 0.005 else "$0.00",
            ]
        )

    build_a4_document(
        pdf_path=pdf_path,
        title="ACTA DE CIERRE DIARIO",
        doc_no=f"Nro: D-{date.replace('-', '')}",
        meta_lines=[
            f"Fecha de operación: {date}",
            f"Emitido: {ve_now()}",
            f"Turnos cerrados: {totals.get('closed_shift_count', len(table_rows))}",
            "Documento interno — resumen consolidado de caja",
        ],
        company=company_dict,
        left_title="EMPRESA",
        left_lines=[
            f"RIF: {company_dict['rif'] or '-'}",
            f"Dirección: {company_dict['address'] or '-'}",
            f"Teléfono: {company_dict['phone'] or '-'}",
            f"Elaborado por: {generated_by or '-'}",
        ],
        right_title="RESUMEN DEL DÍA",
        right_lines=[
            f"Ventas del día: ${float(totals.get('total_revenue_usd', 0) or 0):,.2f}",
            f"Base imponible: ${float(totals.get('total_base_amount_usd', 0) or 0):,.2f}",
            f"IVA: ${float(totals.get('total_iva_amount_usd', 0) or 0):,.2f}",
            f"IGTF: ${float(totals.get('total_igtf_amount_usd', 0) or 0):,.2f}",
        ],
        columns=DAILY_CLOSE_COLUMNS,
        rows=table_rows,
        totals=[
            ("Turnos consolidados", str(totals.get("closed_shift_count", len(table_rows))), False),
            ("Sistema total (USD equiv.)", f"${float(totals.get('system_total_usd', 0) or 0):,.2f}", False),
            ("Real total (USD equiv.)", f"${float(totals.get('actual_total_usd', 0) or 0):,.2f}", False),
            ("Diferencia total (USD equiv.)", f"${float(totals.get('difference_usd', 0) or 0):+,.2f}", True),
        ],
        notes=(
            "OBSERVACIONES",
            [
                "Cada turno conserva su propia acta Z, operador y autorización de diferencia.",
                "Este documento solo consolida turnos del día; no redistribuye efectivo entre cajas.",
                "Los montos en Bs se convierten a USD usando la tasa snapshot de cada turno.",
            ],
        ),
        signatures=["Contado por", "Revisado por", "Aprobado por"],
        footer_note="Documento de control interno — generado por TOS ERP",
    )


PAYROLL_COLUMNS = (
    ("Empleado", 0.20, "left"),
    ("Base", 0.11, "right"),
    ("Bono", 0.08, "right"),
    ("Deducción", 0.10, "right"),
    ("Neto", 0.12, "right"),
    ("Aportes", 0.10, "right"),
    ("Costo total", 0.14, "right"),
    ("Mon.", 0.06, "center"),
    ("Pago", 0.09, "center"),
)


def build_payroll_pdf(
    *,
    pdf_path: str,
    period,
    items,
    settings=None,
    operator_label: str = "Operador",
) -> None:
    """Nómina A4：期间汇总 + 员工明细 + 合计与签字位（台账与工资单，不直接发钱）。"""
    company_dict = company_from_settings(settings)
    rows = []
    total_usd = 0.0
    total_ves = 0.0
    total_cost_usd = 0.0
    total_cost_ves = 0.0
    paid_count = 0

    for item in items:
        currency = (getattr(item, "currency", "USD") or "USD").upper()
        symbol = "Bs " if currency == "VES" else "$"
        net = float(getattr(item, "net_salary", 0) or 0)
        employer = float(getattr(item, "employer_contributions", 0) or 0)
        total_cost = float(getattr(item, "total_cost", 0) or (net + float(getattr(item, "deductions", 0) or 0) + employer))
        if currency == "VES":
            total_ves += net
            total_cost_ves += total_cost
        else:
            total_usd += net
            total_cost_usd += total_cost
        payment_status = (getattr(item, "payment_status", "UNPAID") or "UNPAID").upper()
        if payment_status == "PAID":
            paid_count += 1
        rows.append(
            [
                getattr(item, "employee_name", None)
                or getattr(item, "staff_full_name", None)
                or getattr(item, "employee_code", None)
                or getattr(item, "staff_username", "-"),
                f"{symbol}{float(getattr(item, 'base_salary', 0) or 0):,.2f}",
                f"{symbol}{float(getattr(item, 'bonus', 0) or 0):,.2f}",
                f"{symbol}{float(getattr(item, 'deductions', 0) or 0):,.2f}",
                f"{symbol}{net:,.2f}",
                f"{symbol}{employer:,.2f}",
                f"{symbol}{total_cost:,.2f}",
                currency,
                "PAGADO" if payment_status == "PAID" else ("PARCIAL" if payment_status == "PARTIAL" else "PENDIENTE"),
            ]
        )

    totals = [
        ("Total neto USD", f"${total_usd:,.2f}", True),
        ("Total neto Bs", f"Bs {total_ves:,.2f}", False),
        ("Costo total USD", f"${total_cost_usd:,.2f}", True),
        ("Costo total Bs", f"Bs {total_cost_ves:,.2f}", False),
        ("Empleados", str(len(rows)), False),
        ("Pagados", f"{paid_count}/{len(rows)}", False),
    ]

    build_a4_document(
        pdf_path=pdf_path,
        title="NÓMINA",
        doc_no=f"Nro: NOM-{getattr(period, 'id', '-')}",
        meta_lines=[
            f"Período: {getattr(period, 'period_start', '-')} → {getattr(period, 'period_end', '-')}",
            f"Estado: {getattr(period, 'status', 'DRAFT')}",
            f"Aprobado por: {getattr(period, 'approved_by', None) or '-'}",
            f"Emitido: {ve_now()} · Operador: {operator_label}",
        ],
        company=company_dict,
        left_title="EMPRESA",
        left_lines=[
            f"RIF: {company_dict['rif'] or '-'}",
            f"Dirección: {company_dict['address'] or '-'}",
            f"Teléfono: {company_dict['phone'] or '-'}",
        ],
        right_title="RESUMEN",
        right_lines=[
            f"Empleados: {len(rows)}",
            f"Pagados: {paid_count}/{len(rows)}",
            f"Total neto USD: ${total_usd:,.2f}",
            f"Costo total USD: ${total_cost_usd:,.2f}",
        ],
        columns=PAYROLL_COLUMNS,
        rows=rows,
        totals=totals,
        notes=(
            "OBSERVACIONES",
            [
                f"Nota del período: {getattr(period, 'note', '') or 'Sin notas'}",
                f"Estado del costo: {getattr(period, 'cost_status', 'NONE')} · Costo empresa incluido en Finanzas.",
            ],
        ),
        signatures=["Preparado por", "Revisado por", "Recibido por"],
        footer_note="Documento de control interno — generado por TOS ERP",
    )


SHIFT_FLOW_COLUMNS = (
    ("Hora", 0.11, "left"),
    ("Tipo", 0.12, "left"),
    ("Referencia", 0.22, "left"),
    ("Detalle", 0.27, "left"),
    ("USD", 0.14, "right"),
    ("Bs", 0.14, "right"),
)


def build_shift_flow_pdf(
    *,
    pdf_path: str,
    record,
    flow: dict,
    settings=None,
    company_name: Optional[str] = None,
    operator_label: str = "Operador",
) -> None:
    """A4 班次流水：销售、退款、回款、开支、现金存取逐行打印。"""
    company_dict = company_from_settings(settings)

    def amount(value, unit):
        value = float(value or 0)
        if abs(value) < 0.005:
            return ""
        return f"{'-' if value < 0 else ''}{unit}{abs(value):,.2f}"

    rows = [
        [
            row["time"],
            row["type"],
            row["reference"],
            row["detail"],
            amount(row["usd"], "$"),
            amount(row["bs"], "Bs "),
        ]
        for row in flow.get("rows", [])
    ]
    totals_data = flow.get("totals", {})
    totals = [
        ("Tasa BCV", f"{float(flow.get('rate', 0) or 0):,.2f}", False),
        ("Ventas", f"${float(totals_data.get('sales_usd', 0) or 0):,.2f}", True),
        ("Cobros", f"${float(totals_data.get('payments_usd', 0) or 0):,.2f}", False),
        ("Gastos", f"${float(totals_data.get('expenses_usd', 0) or 0):,.2f}", False),
        ("Devoluciones", f"${float(totals_data.get('refunds_usd', 0) or 0):,.2f}", False),
        ("Entradas de caja", f"${float(totals_data.get('cash_in_usd', 0) or 0):,.2f}", False),
        ("Salidas de caja", f"${float(totals_data.get('cash_out_usd', 0) or 0):,.2f}", False),
    ]

    build_a4_document(
        pdf_path=pdf_path,
        title="FLUJO DE CAJA DEL TURNO",
        doc_no=f"Nro: FLUJO Z-{getattr(record, 'id', '-')}",
        meta_lines=[
            f"Apertura: {getattr(record, 'opened_at', None) or '-'}",
            f"Cierre: {getattr(record, 'closed_at', None) or 'Turno abierto'}",
            f"Operador: {getattr(record, 'operator', '-')} / Cerró: {getattr(record, 'closed_by', '') or '-'}",
            f"Estado: {getattr(record, 'status', '-') or '-'}",
        ],
        company=company_dict,
        left_title="EMPRESA",
        left_lines=[
            f"RIF: {company_dict['rif'] or '-'}",
            f"Dirección: {company_dict['address'] or '-'}",
            f"Teléfono: {company_dict['phone'] or '-'}",
            f"Impreso por: {operator_label}",
        ],
        right_title="RESUMEN DEL TURNO",
        right_lines=[
            f"Fondo inicial: ${float(getattr(record, 'opening_float_usd', 0) or 0):,.2f}",
            f"Fondo inicial Bs: {float(getattr(record, 'opening_float_bs', 0) or 0):,.2f}",
            f"Movimientos: {len(rows)}",
        ],
        columns=SHIFT_FLOW_COLUMNS,
        rows=rows,
        totals=totals,
        notes=(
            "OBSERVACIONES",
            [
                "Ventas y cobros positivos; devoluciones, gastos y salidas en negativo.",
                "Los montos en Bs se convierten a USD a la tasa indicada solo para resumir.",
                f"Notas del turno: {getattr(record, 'notes', '') or 'Sin notas'}",
            ],
        ),
        signatures=["Contado por", "Revisado por"],
        footer_note="Documento de control interno — generado por TOS ERP",
        rows_per_page=26,
    )
