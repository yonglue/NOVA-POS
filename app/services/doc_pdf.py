"""统一 A4 单据 PDF（订单 / 报价单 / 采购单）。

单一事实源：抬头、双方信息、明细表、合计、备注、签名、页脚页码都在这里。
不要在别处再拼 A4 排版；新增单据类型只加一个 build_* 函数。

纸张固定 A4（210×297mm）。字体 Noto Sans（见 quotation_pdf.register_fonts）。
"""

from __future__ import annotations

import json
import os
from contextvars import ContextVar
from functools import wraps
from datetime import datetime
from decimal import Decimal, ROUND_HALF_UP
from typing import Optional, Sequence
from zoneinfo import ZoneInfo
from xml.sax.saxutils import escape

from reportlab.graphics import renderPDF
from reportlab.graphics.barcode.qr import QrCodeWidget
from reportlab.graphics.shapes import Drawing
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfgen import canvas as _canvas
from reportlab.platypus import (
    BaseDocTemplate,
    Frame,
    KeepInFrame,
    NextPageTemplate,
    PageBreak,
    PageTemplate,
    Paragraph,
    Spacer,
    Table,
    TableStyle,
)

from app.config import UPLOAD_DIR
from app.services.print_templates import (
    apply_pdf_copies,
    column_config_map,
    column_custom_label,
    column_entry,
    column_order,
    column_visible,
    layout_blocks,
    layout_orientation,
    layout_settings,
    ORIENTATION_LANDSCAPE,
)
from app.services.quotation_pdf import FONT_FAMILY, register_fonts
from app.services.payroll_slips import slip_amount, slip_fit, slip_wrap

register_fonts()

_slip_amount = slip_amount
_slip_fit = slip_fit
_slip_wrap = slip_wrap

PAGE_W, PAGE_H = A4
MARGIN = 16 * mm
CONTENT_W = PAGE_W - 2 * MARGIN
_PAGE_W_CTX: ContextVar[float] = ContextVar("nova_pdf_page_w", default=PAGE_W)
_PAGE_H_CTX: ContextVar[float] = ContextVar("nova_pdf_page_h", default=PAGE_H)
_PAGE_MARGIN_CTX: ContextVar[float] = ContextVar("nova_pdf_page_margin", default=MARGIN)
_BLOCK_LEFT_CTX: ContextVar[float] = ContextVar("nova_pdf_block_left", default=0.0)
_BLOCK_W_CTX: ContextVar[Optional[float]] = ContextVar("nova_pdf_block_w", default=None)


def _page_w() -> float:
    return _PAGE_W_CTX.get()


def _page_h() -> float:
    return _PAGE_H_CTX.get()


def _page_margin() -> float:
    return _PAGE_MARGIN_CTX.get()


def _content_w() -> float:
    return _page_w() - 2 * _page_margin()


def _orientation_page_context(func):
    """按模板方向设置 A4 逻辑画布宽高（横向 A4 297×210mm）。"""

    @wraps(func)
    def wrapper(*args, **kwargs):
        orientation = layout_orientation(kwargs.get("layout"))
        page_w, page_h = (A4[1], A4[0]) if orientation == ORIENTATION_LANDSCAPE else A4
        tok_w = _PAGE_W_CTX.set(page_w)
        tok_h = _PAGE_H_CTX.set(page_h)
        try:
            return func(*args, **kwargs)
        finally:
            _PAGE_H_CTX.reset(tok_h)
            _PAGE_W_CTX.reset(tok_w)

    return wrapper


def _block_left() -> float:
    return _BLOCK_LEFT_CTX.get()


def _block_w() -> float:
    return _BLOCK_W_CTX.get() or _content_w()


def _position_geometry(positions, block_type: str) -> tuple[float, Optional[float]]:
    """读取模板 positions 的水平偏移 / 宽度；无配置返回 (0, None) 走原版式。"""
    raw = positions.get(block_type) if isinstance(positions, dict) else None
    if not isinstance(raw, dict):
        return 0.0, None
    try:
        x_mm = float(raw.get("x_mm") or 0)
        w_mm = float(raw.get("w_mm") or 0)
    except (TypeError, ValueError):
        return 0.0, None
    if x_mm <= 0 and w_mm <= 0:
        return 0.0, None
    left = max(0.0, min(150.0, x_mm)) * mm
    max_w = max(12 * mm, _content_w() - left)
    if w_mm > 0:
        width = min(max(12 * mm, w_mm * mm), max_w)
    else:
        width = max_w
    return left, width


def _has_absolute_positions(positions) -> bool:
    """A4 模板是否启用了二维自由排版（存在任意 y/h 坐标）。"""
    if not isinstance(positions, dict):
        return False
    return any(
        isinstance(box, dict) and ("y_mm" in box or "h_mm" in box)
        for box in positions.values()
    )


def _block_style(positions, block_type: str) -> dict:
    """读取 positions[block] 里的区块样式（字号/对齐/内边距/边框/底色），带默认值。"""
    raw = positions.get(block_type) if isinstance(positions, dict) else None
    style = {
        "font_scale": 100,
        "align": "auto",
        "padding_mm": 0.0,
        "border": False,
        "border_width_mm": 0.3,
        "border_color": "",
        "background_color": "",
    }
    if not isinstance(raw, dict):
        return style
    try:
        style["font_scale"] = max(70, min(150, int(raw.get("font_scale", 100) or 100)))
    except (TypeError, ValueError):
        pass
    align = str(raw.get("align") or "auto")
    if align in ("auto", "left", "center", "right"):
        style["align"] = align
    try:
        style["padding_mm"] = max(0.0, min(10.0, float(raw.get("padding_mm") or 0)))
    except (TypeError, ValueError):
        pass
    style["border"] = bool(raw.get("border", False))
    try:
        style["border_width_mm"] = max(0.1, min(2.0, float(raw.get("border_width_mm") or 0.3)))
    except (TypeError, ValueError):
        pass
    style["border_color"] = _safe_hex_color(raw.get("border_color"))
    style["background_color"] = _safe_hex_color(raw.get("background_color"))
    return style


def _styled_block_styles(st: dict, style: dict, *, align: bool = True) -> dict:
    """按区块样式生成缩放字号 / 对齐后的 ParagraphStyle 字典（不修改全局 st）。"""
    scale = float(style.get("font_scale") or 100) / 100.0
    align_key = style.get("align") or "auto"
    align_value = {"left": TA_LEFT, "center": TA_CENTER, "right": TA_RIGHT}.get(align_key)
    if abs(scale - 1.0) < 0.001 and (not align or align_value is None):
        return st
    out = {}
    for key, base in st.items():
        changes = {}
        if abs(scale - 1.0) >= 0.001:
            changes["fontSize"] = round(base.fontSize * scale, 1)
            changes["leading"] = round(base.leading * scale, 1)
        if align and align_value is not None and hasattr(base, "alignment"):
            changes["alignment"] = align_value
        if not changes:
            out[key] = base
        else:
            out[key] = ParagraphStyle(f"{base.name}_blk_{style.get('font_scale')}_{align_key}", parent=base, **changes)
    return out


def _block_pad_pt(style: dict) -> tuple[float, float]:
    """返回 (内边距, 边框宽度) 对应的 pt，用于计算区块内容区宽度。"""
    pad = float(style.get("padding_mm") or 0) * mm
    border_pt = float(style.get("border_width_mm") or 0) * mm if style.get("border") else 0.0
    return pad, border_pt


def _wrap_block_flow(flow, width_pt: float, style: dict):
    """给固定区块加内边距 / 边框 / 底色（明细表在自身 TableStyle 内处理）。"""
    pad, border_pt = _block_pad_pt(style)
    bg = style.get("background_color") or ""
    border = bool(style.get("border")) and border_pt > 0
    if pad <= 0.01 and not border and not bg:
        return flow
    inner = list(flow) if isinstance(flow, (list, tuple)) else flow
    if isinstance(inner, list) and not inner:
        return flow
    table = Table([[inner]], colWidths=[max(6 * mm, width_pt)])
    table.hAlign = "LEFT"
    cmds = [
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), pad),
        ("RIGHTPADDING", (0, 0), (-1, -1), pad),
        ("TOPPADDING", (0, 0), (-1, -1), pad),
        ("BOTTOMPADDING", (0, 0), (-1, -1), pad),
    ]
    if bg:
        cmds.append(("BACKGROUND", (0, 0), (-1, -1), colors.HexColor(bg)))
    if border:
        color = _safe_hex_color(style.get("border_color"), "#94a3b8")
        cmds.append(("BOX", (0, 0), (-1, -1), border_pt, colors.HexColor(color)))
    table.setStyle(TableStyle(cmds))
    return table


# ── A4 原子元素层（模板 body.elements）：字段级文本/线条/矩形/分组容器 ──

def _normalize_ctx_key(value) -> str:
    text = str(value or "").strip().lower()
    for src, dst in (("á", "a"), ("é", "e"), ("í", "i"), ("ó", "o"), ("ú", "u"), ("ü", "u"), ("ñ", "n")):
        text = text.replace(src, dst)
    return text


def _line_value_after(lines, prefixes) -> str:
    wanted = {_normalize_ctx_key(item) for item in prefixes}
    for raw in lines or []:
        text = str(raw or "").strip()
        if not text:
            continue
        for sep in (":", "："):
            if sep in text:
                key, value = text.split(sep, 1)
                if _normalize_ctx_key(key) in wanted:
                    return value.strip()
        if _normalize_ctx_key(text) in wanted:
            return ""
    return ""


def _qr_items_summary(columns, rows) -> str:
    """从单据列与行中提取前 5 条商品摘要（与前端预览 elementQrValue 保持一致）。"""
    if not columns or not rows:
        return ""
    labels: list[str] = []
    for col in columns:
        raw = col[0] if isinstance(col, (list, tuple)) else col
        labels.append(_normalize_ctx_key(raw))

    def find_col(needles) -> int:
        for index, label in enumerate(labels):
            if any(needle in label for needle in needles):
                return index
        return -1

    desc_index = find_col(("desc", "描述", "商品"))
    total_index = find_col(("total", "importe", "金额", "合计"))
    qty_index = find_col(("cant", "qty", "quantity", "数量"))
    if desc_index < 0 or total_index < 0:
        return ""
    lines: list[str] = []
    total_count = 0
    for row in rows:
        if not isinstance(row, (list, tuple)) or desc_index >= len(row):
            continue
        desc = str(row[desc_index] or "").strip()
        if not desc:
            continue
        total_count += 1
        if len(lines) >= 5:
            continue
        qty = str(row[qty_index] or "").strip() if 0 <= qty_index < len(row) else ""
        total = str(row[total_index] or "").strip() if 0 <= total_index < len(row) else ""
        line = desc
        if qty:
            line += f" x{qty}"
        if total:
            line += f" = {total}"
        lines.append(line)
    if total_count > 5:
        lines.append(f"... +{total_count - 5}")
    return "\n".join(lines)


def build_element_context(
    *,
    company,
    title: str,
    doc_no: str,
    meta_lines,
    left_lines,
    right_lines,
    totals,
    currency_totals,
    notes,
    items=None,
    payment_lines=None,
) -> dict[str, str]:
    """把真实单据数据映射为自由元素可引用的字段值。"""
    company = company if isinstance(company, dict) else {}
    meta_list = [str(x or "").strip() for x in (meta_lines or []) if str(x or "").strip()]
    left_list = [str(x or "").strip() for x in (left_lines or []) if str(x or "").strip()]
    right_list = [str(x or "").strip() for x in (right_lines or []) if str(x or "").strip()]
    total_rows = []
    for row in totals or []:
        if isinstance(row, (list, tuple)) and len(row) >= 2:
            total_rows.append((_normalize_ctx_key(row[0]), str(row[1] or "").strip()))
    currency_map: dict[str, str] = {}
    if isinstance(currency_totals, (list, tuple)) and len(currency_totals) == 2:
        for label, value in currency_totals:
            currency_map[_normalize_ctx_key(label)] = str(value or "").strip()

    def total_find(*needles: str, exact: bool = False) -> str:
        for label, value in total_rows:
            for needle in needles:
                key = _normalize_ctx_key(needle)
                if (label == key) if exact else (key in label):
                    return value
        return ""

    date_text = ""
    for line in meta_list:
        low = _normalize_ctx_key(line)
        if any(word in low for word in ("fecha", "date", "日期")):
            date_text = _line_value_after([line], ["fecha", "date", "日期"]) or line
            break

    total_usd = ""
    total_bs = ""
    for label, value in currency_map.items():
        if "total usd" in label:
            total_usd = value
        elif "total bs" in label:
            total_bs = value
    if not total_usd:
        total_usd = total_find("total usd", exact=True) or total_find("total usd")
    if not total_bs:
        total_bs = total_find("total bs", exact=True) or total_find("total bs")

    note_lines = []
    if isinstance(notes, (list, tuple)) and len(notes) >= 2:
        note_lines = [str(x or "").strip() for x in (notes[1] or []) if str(x or "").strip()]
    payment_text_lines: list[str] = []
    for row in payment_lines or []:
        if isinstance(row, (list, tuple)) and len(row) >= 2:
            label = str(row[0] or "").strip()
            val = str(row[1] or "").strip()
            if label and val:
                payment_text_lines.append(f"{label}: {val}")
            elif label or val:
                payment_text_lines.append(label or val)
        else:
            text = str(row or "").strip()
            if text:
                payment_text_lines.append(text)

    client_name = _line_value_after(right_list, ["nombre", "name", "razon social"])
    if not client_name and right_list:
        first = right_list[0]
        if ":" not in first and "：" not in first:
            client_name = first

    items_columns, items_rows = (items if isinstance(items, tuple) and len(items) == 2 else (None, None))
    items_summary = _qr_items_summary(items_columns, items_rows)

    return {
        "items_summary": items_summary,
        "company_name": str(company.get("name") or ""),
        "company_rif": str(company.get("rif") or ""),
        "company_address": str(company.get("address") or ""),
        "company_phone": str(company.get("phone") or ""),
        "company_email": str(company.get("email") or ""),
        "company_lines": "\n".join(left_list),
        "doc_title": str(title or ""),
        "doc_no": str(doc_no or ""),
        "doc_date": date_text,
        "doc_meta": "\n".join(meta_list),
        "client_code": _line_value_after(right_list, ["codigo", "code"]),
        "client_name": client_name,
        "client_rif": _line_value_after(right_list, ["rif"]),
        "client_address": _line_value_after(right_list, ["direccion", "dirección", "dir", "address"]),
        "client_phone": _line_value_after(right_list, ["telefono", "teléfono", "tel", "phone"]),
        "client_lines": "\n".join(right_list),
        "subtotal_usd": total_find("subtotal usd", "base usd"),
        "subtotal_bs": total_find("subtotal bs"),
        "discount_usd": total_find("descuento", "discount"),
        "tax_usd": total_find("iva usd"),
        "tax_bs": total_find("iva bs"),
        "igtf_usd": total_find("igtf usd"),
        "total_usd": total_usd,
        "total_bs": total_bs,
        "exchange_rate": total_find("tasa"),
        "notes": "\n".join(note_lines),
        "payment_lines": "\n".join(payment_text_lines),
        "page_number": "",
    }


def _element_inner_metrics(el: dict) -> tuple[float, float, float, float]:
    """返回 (内边距pt, 边框pt, 内容宽pt, 内容高pt)。"""
    pad = float(el.get("padding_mm") or 0) * mm
    border = float(el.get("border_width_mm") or 0.3) * mm if el.get("border") else 0.0
    return pad, border


def _element_resolve_text(el: dict, ctx: dict) -> str:
    if el.get("type") == "text":
        raw = str(el.get("text") or "")
    else:
        raw = str(ctx.get(str(el.get("field") or ""), "") or "")
    if el.get("uppercase"):
        raw = raw.upper()
    return raw


def _element_qr_payload(el: dict, ctx: dict) -> str:
    """生成二维码内容（与前端 pdfPreview 的 elementQrValue 保持一致）。"""
    content = str(el.get("qr_content") or "summary")
    if content not in ("summary", "doc_no", "items", "company", "client", "totals", "payment", "custom"):
        content = "summary"
    if content == "custom":
        return str(el.get("qr_text") or "").strip()

    def value(key: str) -> str:
        return str(ctx.get(key) or "").strip()

    if content == "doc_no":
        return value("doc_no")
    if content == "items":
        return value("items_summary")
    lines: list[str] = []

    def add(label: str, val: str):
        if val:
            lines.append(f"{label}: {val}" if label else val)

    if content == "company":
        add("", value("company_name"))
        add("RIF", value("company_rif"))
        add("Direccion", value("company_address"))
        add("Telefono", value("company_phone"))
        add("Email", value("company_email"))
    elif content == "client":
        add("", value("client_name"))
        add("RIF", value("client_rif"))
        add("Direccion", value("client_address"))
        add("Telefono", value("client_phone"))
    elif content == "totals":
        add("Total USD", value("total_usd"))
        add("Total Bs", value("total_bs"))
        add("Tasa", value("exchange_rate"))
    elif content == "payment":
        head = " ".join(part for part in (value("doc_title"), value("doc_no")) if part)
        add("", head)
        for line in value("payment_lines").splitlines():
            add("", line)
        add("Total USD", value("total_usd"))
        add("Total Bs", value("total_bs"))
    else:  # summary
        head = " ".join(part for part in (value("doc_title"), value("doc_no")) if part)
        add("", head)
        add("Fecha", value("doc_date"))
        add("Cliente", value("client_name"))
        add("RIF", value("client_rif"))
        add("Total USD", value("total_usd"))
        add("Total Bs", value("total_bs"))
    return "\n".join(lines)


def _element_draw_qr(canv, el: dict, left: float, top: float, width: float, height: float, ctx: dict):
    """绘制数据字段二维码：按内容区取正方形，按对齐方式放置并保留 2 格静区。"""
    payload = _element_qr_payload(el, ctx)
    if not payload:
        return
    pad, border = _element_inner_metrics(el)
    inset = pad + border
    inner_left = left + inset
    inner_top = top - inset
    inner_w = max(1.0, width - 2 * inset)
    inner_h = max(1.0, height - 2 * inset)
    side = min(inner_w, inner_h)
    align = str(el.get("align") or "left")
    if align == "center":
        x = inner_left + (inner_w - side) / 2.0
    elif align == "right":
        x = inner_left + inner_w - side
    else:
        x = inner_left
    valign = str(el.get("valign") or "top")
    if valign == "middle":
        qr_top = inner_top - (inner_h - side) / 2.0
    elif valign == "bottom":
        qr_top = inner_top - (inner_h - side)
    else:
        qr_top = inner_top
    y = qr_top - side
    ec = str(el.get("qr_ec") or "M")
    if ec not in ("L", "M", "Q", "H"):
        ec = "M"
    canv.saveState()
    clip = canv.beginPath()
    clip.rect(inner_left, inner_top - inner_h, inner_w, inner_h)
    canv.clipPath(clip, stroke=0, fill=0)
    canv.setFillColor(colors.white)
    canv.rect(x, y, side, side, stroke=0, fill=1)
    try:
        widget = QrCodeWidget(
            payload,
            barLevel=ec,
            barWidth=side,
            barHeight=side,
            barBorder=2,
            barFillColor=colors.black,
        )
        drawing = Drawing(side, side)
        drawing.add(widget)
        renderPDF.draw(drawing, canv, x, y)
    except Exception:
        # 内容超出二维码容量等异常时降级为占位块，避免整张单据 PDF 生成失败
        canv.setFillColor(colors.HexColor("#fee2e2"))
        canv.rect(x, y, side, side, stroke=0, fill=1)
        canv.setFillColor(colors.HexColor("#b91c1c"))
        canv.setFont("Helvetica-Bold", max(5.0, min(side * 0.22, 18.0)))
        canv.drawCentredString(x + side / 2.0, y + side / 2.0 - max(2.0, side * 0.07), "QR")
    canv.restoreState()


def _element_draw_text(canv, el: dict, left: float, top: float, width: float, height: float, ctx: dict):
    pad, border = _element_inner_metrics(el)
    inset = pad + border
    inner_left = left + inset
    inner_top = top - inset
    inner_w = max(1.0, width - 2 * inset)
    inner_h = max(1.0, height - 2 * inset)
    raw = _element_resolve_text(el, ctx)
    if not raw:
        return
    color = _safe_hex_color(el.get("color"), "#0f172a")
    font_name = f"{FONT_FAMILY}-Bold" if el.get("font_weight") == "bold" else FONT_FAMILY
    align = str(el.get("align") or "left")
    align_enum = {"left": TA_LEFT, "center": TA_CENTER, "right": TA_RIGHT}.get(align, TA_LEFT)
    size = float(el.get("font_size") or 10)
    style = ParagraphStyle(
        f"CustomEl_{el.get('id', 'x')}_{size:.1f}",
        fontName=font_name,
        fontSize=size,
        leading=round(size * 1.25, 2),
        textColor=colors.HexColor(color),
        alignment=align_enum,
        wordWrap="CJK",
        splitLongWords=1,
        spaceBefore=0,
        spaceAfter=0,
    )
    body = escape(raw).replace("\n", "<br/>")
    if el.get("underline"):
        body = f"<u>{body}</u>"
    paragraph = Paragraph(body, style)
    _, text_h = paragraph.wrap(inner_w, 10**7)
    valign = str(el.get("valign") or "top")
    if valign == "middle":
        offset = max(0.0, (inner_h - text_h) / 2.0)
    elif valign == "bottom":
        offset = max(0.0, inner_h - text_h)
    else:
        offset = 0.0
    y = inner_top - offset - text_h
    canv.saveState()
    clip = canv.beginPath()
    clip.rect(inner_left, inner_top - inner_h, inner_w, inner_h)
    canv.clipPath(clip, stroke=0, fill=0)
    paragraph.drawOn(canv, inner_left, y)
    canv.restoreState()


def _element_draw_line(canv, el: dict, left: float, top: float, width: float, height: float):
    pad, border = _element_inner_metrics(el)
    inset = pad + border
    inner_left = left + inset
    inner_top = top - inset
    inner_w = max(1.0, width - 2 * inset)
    inner_h = max(1.0, height - 2 * inset)
    color = _safe_hex_color(el.get("color"), "#0f172a")
    width_pt = float(el.get("border_width_mm") or 0.3) * mm
    style = str(el.get("line_style") or "solid")
    canv.saveState()
    canv.setStrokeColor(colors.HexColor(color))
    canv.setLineWidth(max(0.2, width_pt))
    if style == "dashed":
        canv.setDash([3, 2])
    elif style == "dotted":
        canv.setDash([1, 2])
    if inner_w >= inner_h:
        y = inner_top - inner_h / 2.0
        canv.line(inner_left, y, inner_left + inner_w, y)
    else:
        x = inner_left + inner_w / 2.0
        canv.line(x, inner_top, x, inner_top - inner_h)
    canv.restoreState()


def _element_draw_frame(canv, el: dict, left: float, top: float, width: float, height: float):
    bg = _safe_hex_color(el.get("background_color"), "")
    has_border = bool(el.get("border"))
    if not bg and not has_border:
        return
    canv.saveState()
    if bg:
        canv.setFillColor(colors.HexColor(bg))
        canv.rect(left, top - height, width, height, stroke=0, fill=1)
    if has_border:
        canv.setStrokeColor(colors.HexColor(_safe_hex_color(el.get("border_color"), "#cbd5e1")))
        canv.setLineWidth(max(0.2, float(el.get("border_width_mm") or 0.3) * mm))
        canv.rect(left, top - height, width, height, stroke=1, fill=0)
    canv.restoreState()


def _element_draw_shape(canv, el: dict, left: float, top: float, width: float, height: float):
    """绘制 A4 自由形状/符号：闭合形状可填充描边，符号用矢量线条；支持水平/垂直翻转。"""
    shape = str(el.get("shape") or "rectangle")
    pad = max(0.0, float(el.get("padding_mm") or 0)) * mm
    x = left + pad
    top_inner = top - pad
    w = max(1.0, width - 2 * pad)
    h = max(1.0, height - 2 * pad)
    bottom = top_inner - h
    cx = x + w / 2.0
    cy = bottom + h / 2.0
    canv.saveState()
    if el.get("flip_h") or el.get("flip_v"):
        canv.translate(cx, cy)
        canv.scale(-1 if el.get("flip_h") else 1, -1 if el.get("flip_v") else 1)
        canv.translate(-cx, -cy)
    stroke_w = max(0.2, float(el.get("border_width_mm") or 0.3) * mm)
    canv.setLineWidth(stroke_w)
    canv.setLineCap(1)
    canv.setLineJoin(1)

    def point(px: float, py: float) -> tuple[float, float]:
        return (x + px * w, top_inner - py * h)

    if shape in ("check", "cross", "arrow_right"):
        canv.setStrokeColor(colors.HexColor(_safe_hex_color(el.get("color"), "#0f172a")))
        path = canv.beginPath()
        if shape == "check":
            path.moveTo(*point(0.14, 0.52))
            path.lineTo(*point(0.4, 0.78))
            path.lineTo(*point(0.86, 0.22))
        elif shape == "cross":
            path.moveTo(*point(0.2, 0.2))
            path.lineTo(*point(0.8, 0.8))
            path.moveTo(*point(0.8, 0.2))
            path.lineTo(*point(0.2, 0.8))
        else:  # arrow_right
            path.moveTo(*point(0.08, 0.5))
            path.lineTo(*point(0.88, 0.5))
            path.moveTo(*point(0.6, 0.22))
            path.lineTo(*point(0.9, 0.5))
            path.lineTo(*point(0.6, 0.78))
        canv.drawPath(path, stroke=1, fill=0)
        canv.restoreState()
        return

    bg = _safe_hex_color(el.get("background_color"), "")
    has_border = bool(el.get("border"))
    fill = 1 if bg else 0
    stroke = 1 if has_border else 0
    if not fill and not stroke:
        canv.restoreState()
        return
    if bg:
        canv.setFillColor(colors.HexColor(bg))
    if has_border:
        canv.setStrokeColor(colors.HexColor(_safe_hex_color(el.get("border_color"), "#cbd5e1")))

    if shape == "rounded_rect":
        radius = min(max(0.0, float(el.get("corner_radius_mm") or 0)) * mm, w / 2.0, h / 2.0)
        canv.roundRect(x, bottom, w, h, radius, stroke=stroke, fill=fill)
    elif shape == "circle":
        d = min(w, h)
        sx = x + (w - d) / 2.0
        sy = bottom + (h - d) / 2.0
        canv.ellipse(sx, sy, sx + d, sy + d, stroke=stroke, fill=fill)
    elif shape == "ellipse":
        canv.ellipse(x, bottom, x + w, bottom + h, stroke=stroke, fill=fill)
    elif shape == "triangle":
        path = canv.beginPath()
        path.moveTo(cx, top_inner)
        path.lineTo(x + w, bottom)
        path.lineTo(x, bottom)
        path.close()
        canv.drawPath(path, stroke=stroke, fill=fill)
    elif shape == "diamond":
        path = canv.beginPath()
        path.moveTo(cx, top_inner)
        path.lineTo(x + w, cy)
        path.lineTo(cx, bottom)
        path.lineTo(x, cy)
        path.close()
        canv.drawPath(path, stroke=stroke, fill=fill)
    else:  # rectangle
        canv.rect(x, bottom, w, h, stroke=stroke, fill=fill)
    canv.restoreState()


def _draw_custom_element(canv, el: dict, left: float, top: float, width: float, height: float, ctx: dict, all_elements):
    if not isinstance(el, dict) or not el.get("enabled", True):
        return
    el_type = str(el.get("type") or "text")
    shape_name = str(el.get("shape") or "rectangle")
    # 形状自带几何填充/边框；只有符号类允许把 background_color/border 当作外框使用。
    if el_type != "shape" or shape_name in ("check", "cross", "arrow_right"):
        _element_draw_frame(canv, el, left, top, width, height)
    if el_type == "rect":
        return
    if el_type == "shape":
        _element_draw_shape(canv, el, left, top, width, height)
        return
    if el_type == "line":
        _element_draw_line(canv, el, left, top, width, height)
        return
    if el_type == "field" and str(el.get("field") or "") == "qr_code":
        _element_draw_qr(canv, el, left, top, width, height, ctx)
        return
    if el_type in ("text", "field"):
        _element_draw_text(canv, el, left, top, width, height, ctx)
        return
    if el_type != "group":
        return
    pad, border = _element_inner_metrics(el)
    inset = pad + border
    inner_left = left + inset
    inner_top = top - inset
    inner_w = max(1.0, width - 2 * inset)
    inner_h = max(1.0, height - 2 * inset)
    children = [
        item for item in all_elements
        if isinstance(item, dict) and item.get("parent_id") == el.get("id") and item.get("enabled", True)
    ]
    if not children:
        return
    canv.saveState()
    clip = canv.beginPath()
    clip.rect(inner_left, inner_top - inner_h, inner_w, inner_h)
    canv.clipPath(clip, stroke=0, fill=0)
    layout_mode = str(el.get("group_layout") or "free")
    gap = max(0.0, float(el.get("gap_mm") or 0)) * mm
    if layout_mode == "free":
        for child in children:
            cx = inner_left + float(child.get("x_mm") or 0) * mm
            cy = inner_top - float(child.get("y_mm") or 0) * mm
            cw = max(1.0, float(child.get("w_mm") or 1) * mm)
            ch = max(0.5, float(child.get("h_mm") or 0.5) * mm)
            _draw_custom_element(canv, child, cx, cy, cw, ch, ctx, all_elements)
    elif layout_mode == "row":
        total_gap = gap * max(0, len(children) - 1)
        fixed = sum(max(0.0, float(c.get("w_mm") or 0)) * mm for c in children if float(c.get("w_mm") or 0) > 0)
        flex_count = sum(1 for c in children if float(c.get("w_mm") or 0) <= 0)
        avail = max(0.0, inner_w - total_gap)
        if flex_count and fixed >= avail:
            fixed = 0.0
        flex_w = (avail - fixed) / flex_count if flex_count else 0.0
        if not flex_count and fixed > avail and fixed > 0:
            scale = avail / fixed
        else:
            scale = 1.0
        cursor = inner_left
        for child in children:
            raw_w = float(child.get("w_mm") or 0) * mm
            cw = max(1.0, (raw_w if raw_w > 0 else flex_w) * scale)
            ch = max(0.5, float(child.get("h_mm") or 0) * mm) if float(child.get("h_mm") or 0) > 0 else inner_h
            ch = min(ch, inner_h)
            _draw_custom_element(canv, child, cursor, inner_top, cw, ch, ctx, all_elements)
            cursor += cw + gap
    else:  # column
        total_gap = gap * max(0, len(children) - 1)
        fixed = sum(max(0.0, float(c.get("h_mm") or 0)) * mm for c in children if float(c.get("h_mm") or 0) > 0)
        flex_count = sum(1 for c in children if float(c.get("h_mm") or 0) <= 0)
        avail = max(0.0, inner_h - total_gap)
        if flex_count and fixed >= avail:
            fixed = 0.0
        flex_h = (avail - fixed) / flex_count if flex_count else 0.0
        if not flex_count and fixed > avail and fixed > 0:
            scale = avail / fixed
        else:
            scale = 1.0
        cursor_top = inner_top
        for child in children:
            raw_h = float(child.get("h_mm") or 0) * mm
            ch = max(0.5, (raw_h if raw_h > 0 else flex_h) * scale)
            raw_w = float(child.get("w_mm") or 0) * mm
            cw = min(inner_w, raw_w) if raw_w > 0 else inner_w
            _draw_custom_element(canv, child, inner_left, cursor_top, cw, ch, ctx, all_elements)
            cursor_top -= ch + gap
    canv.restoreState()


def draw_custom_elements(
    canv,
    elements,
    ctx: dict,
    *,
    scopes=None,
    page_number: Optional[str] = None,
):
    """在内容区绘制模板 elements 原子元素层（坐标原点 = 页边距内左上角）。

    scopes 可限定只画某几种跨页范围（first / all / last）；不传时保持旧行为，
    画出全部启用元素。
    """
    if not elements:
        return
    active = [el for el in elements if isinstance(el, dict) and el.get("enabled", True)]
    if not active:
        return
    scope_set = set(scopes) if scopes is not None else None
    page_ctx = dict(ctx or {})
    page_ctx["page_number"] = str(page_number) if page_number is not None else str(canv.getPageNumber())
    margin = _page_margin()
    origin_left = margin
    origin_top = _page_h() - margin
    for el in active:
        if el.get("parent_id"):
            continue
        if scope_set is not None and str(el.get("page_scope") or "first") not in scope_set:
            continue
        left = origin_left + float(el.get("x_mm") or 0) * mm
        top = origin_top - float(el.get("y_mm") or 0) * mm
        width = max(1.0, float(el.get("w_mm") or 1) * mm)
        height = max(0.5, float(el.get("h_mm") or 0.5) * mm)
        _draw_custom_element(canv, el, left, top, width, height, page_ctx, active)


def _overlay_last_page_elements(pdf_path: str, elements, ctx: dict) -> None:
    """把 page_scope=last 的自由元素叠加到最终页。

    PageTemplate 的 onPage 在分页前绘制，拿不到总页数；构建完成后用单独一层
    A4 透明页绘制这些元素，再叠加到最后一页，最后统一进入纸张缩放流程。
    """
    if not elements:
        return
    last_roots = [
        el
        for el in elements
        if isinstance(el, dict)
        and el.get("enabled", True)
        and not el.get("parent_id")
        and str(el.get("page_scope") or "first") == "last"
    ]
    if not last_roots:
        return
    import fitz
    import shutil
    import tempfile

    doc = fitz.open(pdf_path)
    total_pages = doc.page_count
    doc.close()
    if total_pages < 1:
        return
    with tempfile.TemporaryDirectory() as tmp:
        overlay_path = os.path.join(tmp, "elements_last.pdf")
        c = _canvas.Canvas(overlay_path, pagesize=(_page_w(), _page_h()))
        draw_custom_elements(
            c,
            elements,
            ctx,
            scopes={"last"},
            page_number=str(total_pages),
        )
        c.save()
        merged_path = os.path.join(tmp, "merged.pdf")
        doc = fitz.open(pdf_path)
        overlay_doc = fitz.open(overlay_path)
        page = doc[total_pages - 1]
        page.show_pdf_page(page.rect, overlay_doc, 0, overlay=True)
        doc.save(merged_path)
        doc.close()
        overlay_doc.close()
        shutil.copyfile(merged_path, pdf_path)


def _inset_flow(flow, left_pt: float, width_pt: Optional[float]):
    """非表格跨页区块：套一层左侧留白表格实现水平偏移。"""
    if left_pt <= 0.01 or width_pt is None:
        return flow
    outer = Table([["", flow]], colWidths=[left_pt, width_pt])
    outer.hAlign = "LEFT"
    outer.setStyle(TableStyle([
        ("LEFTPADDING", (0, 0), (-1, -1), 0),
        ("RIGHTPADDING", (0, 0), (-1, -1), 0),
        ("TOPPADDING", (0, 0), (-1, -1), 0),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 0),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
    ]))
    return outer

# 页底安全区：A4 打印机在纸尾一圈的不可打印区，驱动普遍报 3～5mm，
# 但走 SumatraPDF/驱动链时实测会把纸条底部 10mm 以上一起吃掉（纸型或
# 缩放对不上时更狠）。所有页底元素整体上移 6mm，画在 30mm/26mm 以上，
# 打印后底部留白更稳，也不会切到金额和页码。
FOOTER_SAFE_Y = 30 * mm      # 页底整块汇总区下沿
FOOTER_BAND_H = 20 * mm      # TOTAL 大金额区高度（汇总区底部）
FOOTER_NOTE_Y = 26 * mm      # 页码/内部单据说明（色带下方）
TOTALS_BASE_Y = 53 * mm      # 兼容旧常量；页底合计框按下方统一定位
PAY_ROW_H = 4.6 * mm         # PAGOS 每行行高
SUMMARY_GAP = 0 * mm         # 已合并为同一块，上下不再留缝
TOTALS_ROW_H = 4.6 * mm
TOTALS_BOTTOM_PAD = 4.4 * mm


def payments_block_height(row_count: int) -> float:
    """PAGOS 方框内容高：标题 6mm + 每行 4.6mm。"""
    return 6 * mm + max(1, int(row_count or 1)) * PAY_ROW_H


def totals_block_height(row_count: int) -> float:
    """右侧金额合计框内容高：首行顶部留白 + 每行 4.6mm。"""
    return TOTALS_BOTTOM_PAD + max(1, int(row_count or 1)) * TOTALS_ROW_H


def summary_top(totals_count: int, payment_count: int) -> float:
    """页底整块汇总区顶边：PAGOS / 合计 / TOTAL 共用一个外框，正文让开此高度。"""
    heights = []
    if totals_count:
        heights.append(totals_block_height(totals_count))
    if payment_count:
        heights.append(payments_block_height(payment_count))
    return FOOTER_SAFE_Y + FOOTER_BAND_H + (max(heights) if heights else 0)

from app.services.pdf_theme import (
    BAND_BG,
    BLOCK_BG,
    HEAD_BG,
    INK,
    INK_SOFT,
    LINE,
    MUTED,
    ZEBRA,
)

MONEY_ALIGN = TA_RIGHT
VE_TZ = ZoneInfo("America/Caracas")


# ───────────────────────── 基础工具 ─────────────────────────

def esc(value) -> str:
    """用户可填文本一律转义，避免 XML 解析报错与版式注入。"""
    text = "" if value is None else str(value)
    return escape(text).replace("\n", "<br/>")


def money(value, symbol: str = "") -> str:
    try:
        amount = Decimal(str(value or 0)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    except Exception:
        amount = Decimal("0.00")
    return f"{symbol} {amount:,.2f}" if symbol else f"{amount:,.2f}"


def _safe_hex_color(value, fallback: str = "") -> str:
    raw = str(value or "").strip()
    if len(raw) == 7 and raw.startswith("#") and all(ch in "0123456789abcdefABCDEF" for ch in raw[1:]):
        return raw
    return fallback


def _company_logo_flowable(company, max_width_mm: float = 30.0, max_height_mm: float = 15.0):
    """企业 Logo（Ajustes 上传的 /uploads/ 图片）：文件缺失或格式不支持时静默跳过。"""
    url = str((company or {}).get("logo_url") or "").strip()
    if not url.startswith("/uploads/"):
        return None
    filename = os.path.basename(url)
    if not filename:
        return None
    path = os.path.join(UPLOAD_DIR, filename)
    if not os.path.isfile(path):
        return None
    try:
        from reportlab.lib.utils import ImageReader
        from reportlab.platypus import Image

        iw, ih = ImageReader(path).getSize()
        if not iw or not ih:
            return None
        scale = min((max_width_mm * mm) / float(iw), (max_height_mm * mm) / float(ih))
        img = Image(path)
        img.drawWidth = iw * scale
        img.drawHeight = ih * scale
        img.hAlign = "LEFT"
        return img
    except Exception:
        return None


def _party_company_line_allowed(line, opts) -> bool:
    """parties 选项控制公司块里 RIF / 地址 / 电话 / 邮箱 行是否显示（多语言标签都认）。"""
    raw = str(line or "").strip()
    if not raw:
        return False
    low = raw.lower()
    if not bool(opts.get("show_rif", True)):
        if low.startswith("rif") or low.startswith("tax id") or "税号" in raw:
            return False
    if not bool(opts.get("show_address", True)):
        if low.startswith("dirección") or low.startswith("direccion") or low.startswith("address") or low.startswith("dir:") or raw.startswith("地址"):
            return False
    if not bool(opts.get("show_phone", True)):
        if low.startswith("tel") or low.startswith("phone") or raw.startswith("电话"):
            return False
    if not bool(opts.get("show_email", True)):
        if low.startswith("email") or low.startswith("e-mail") or low.startswith("correo"):
            return False
    return True


def ve_now() -> str:
    return datetime.now(VE_TZ).strftime("%Y/%m/%d %H:%M")


def _field(item, name: str, default=None):
    if isinstance(item, dict):
        return item.get(name, default)
    return getattr(item, name, default)


def _styles():
    base = dict(fontName=FONT_FAMILY, textColor=INK)
    styles = {
        "company": ParagraphStyle("Company", fontSize=21, leading=25, fontName=f"{FONT_FAMILY}-Bold", textColor=INK),
        "company_meta": ParagraphStyle("CompanyMeta", fontSize=8.5, leading=11.5, textColor=MUTED),
        "doc_title": ParagraphStyle("DocTitle", fontSize=13, leading=17, alignment=TA_RIGHT,
                                    fontName=f"{FONT_FAMILY}-Bold", textColor=INK),
        "doc_meta": ParagraphStyle("DocMeta", fontSize=8.5, leading=12, alignment=TA_RIGHT, textColor=INK_SOFT),
        "block_title": ParagraphStyle("BlockTitle", fontSize=9.5, leading=12, textColor=INK,
                                      fontName=f"{FONT_FAMILY}-Bold"),
        "block_line": ParagraphStyle("BlockLine", fontSize=9.0, leading=13.0, textColor=INK_SOFT),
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
        "td_qty": ParagraphStyle("TdQty", fontSize=7.5, leading=9.5, alignment=TA_CENTER, textColor=INK_SOFT),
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
    # ParagraphStyle 未显式指定 fontName 时默认 Helvetica，中文会变成方块；
    # 这里统一回退到已注册的 Noto Sans，保持西班牙语/中文/英文共用同一套样式。
    for style in styles.values():
        if getattr(style, "fontName", None) in (None, "Helvetica"):
            style.fontName = FONT_FAMILY
    return styles


class _NumberedCanvas(_canvas.Canvas):
    """两遍渲染，页脚才能写出「Página x de y」。"""

    def __init__(
        self,
        *args,
        footer_note: str = "",
        show_page_numbers: bool = True,
        footer_band: Optional[tuple] = None,
        footer_totals: Optional[Sequence[tuple]] = None,
        footer_payments: Optional[Sequence[tuple]] = None,
        footer_payments_title: str = "PAGOS",
        footer_summary_every_page: bool = False,
        page_border: bool = False,
        watermark_text: str = "",
        watermark_color: str = "",
        **kwargs,
    ):
        super().__init__(*args, **kwargs)
        self._footer_note = footer_note
        self._show_page_numbers = show_page_numbers
        self._footer_band = footer_band
        self._footer_totals = footer_totals
        self._footer_payments = footer_payments
        self._footer_payments_title = footer_payments_title or "PAGOS"
        self._footer_summary_every_page = footer_summary_every_page
        self._page_border = page_border
        self._watermark_text = watermark_text or ""
        self._watermark_color = watermark_color or ""
        self._pages = []

    def showPage(self):
        self._pages.append(dict(self.__dict__))
        self._startPage()

    def save(self):
        total = len(self._pages)
        for index, state in enumerate(self._pages, start=1):
            self.__dict__.update(state)
            self._draw_footer(total)
            if (self._footer_band or self._footer_totals) and (
                self._footer_summary_every_page or index == total
            ):
                self._draw_footer_summary()
            super().showPage()
        super().save()

    def _draw_footer_summary(self):
        """页底汇总合并为一块整体：上方左 PAGOS / 右金额合计，下方 TOTAL 大金额区。

        三块共用同一个浅底外框，内部只用细线分隔，不再各自套小框。
        """
        self.saveState()
        y0 = FOOTER_SAFE_Y
        band_height = FOOTER_BAND_H
        band_top = y0 + band_height
        inset = 4 * mm
        half = _content_w() / 2
        totals_rows = list(self._footer_totals or [])
        payment_rows = list(self._footer_payments or [])
        totals_h = totals_block_height(len(totals_rows)) if totals_rows else 0
        pay_h = payments_block_height(len(payment_rows)) if payment_rows else 0
        card_h = max(totals_h, pay_h)
        top = band_top + card_h
        has_upper = bool(totals_rows or payment_rows)
        block_top = top if has_upper else band_top

        # 一整块底部汇总区：浅底 + 细外框
        self.setFillColor(BLOCK_BG)
        self.setStrokeColor(LINE)
        self.setLineWidth(0.45)
        self.rect(_page_margin(), y0, _content_w(), block_top - y0, fill=1, stroke=1)

        # 内部分隔：上方左右两栏之间一条竖线，上方汇总与 TOTAL 之间一条横线
        if has_upper:
            self.setStrokeColor(LINE)
            self.setLineWidth(0.4)
            self.line(_page_margin(), band_top, _page_w() - _page_margin(), band_top)
            if totals_rows and payment_rows:
                self.line(_page_margin() + half, band_top, _page_margin() + half, top)

        if totals_rows:
            self._draw_totals_block(
                top=top,
                bottom=band_top,
                content_height=totals_h,
                rows=totals_rows,
                value_x=_page_w() - _page_margin() - inset,
                inset=inset,
            )

        if payment_rows:
            self._draw_payments_block(
                top=top,
                value_x=_page_margin() + half - inset,
                inset=inset,
            )

        if self._footer_band:
            left, right = self._footer_band
            self.setFillColor(MUTED)
            self.setFont(f"{FONT_FAMILY}-Bold", 9)
            if left[0]:
                self.drawString(_page_margin() + inset, y0 + 13 * mm, left[0])
            self.drawRightString(_page_w() - _page_margin() - inset, y0 + 13 * mm, right[0])
            self.setFillColor(INK)
            self.setFont(f"{FONT_FAMILY}-Bold", 15)
            self.drawString(_page_margin() + inset, y0 + 4 * mm, left[1])
            self.drawRightString(_page_w() - _page_margin() - inset, y0 + 4 * mm, right[1])
        self.restoreState()

    def _draw_totals_block(self, *, top: float, bottom: float, content_height: float,
                           rows, value_x: float, inset: float):
        """右上金额明细：合并在整块汇总区内，只画文字，不再单独画框。"""
        label_x = value_x - 36 * mm
        shift = (top - bottom) - content_height
        base_y = bottom + TOTALS_BOTTOM_PAD + shift
        count = len(rows)
        for index, (label, value, *_rest) in enumerate(reversed(rows)):
            y = base_y + index * TOTALS_ROW_H
            is_top = index == count - 1
            self.setFillColor(INK if is_top else INK_SOFT)
            self.setFont(f"{FONT_FAMILY}-Bold" if is_top else FONT_FAMILY, 9)
            self.drawRightString(label_x, y, str(label))
            self.drawRightString(value_x, y, str(value))

    def _draw_payments_block(self, *, top: float, value_x: float, inset: float):
        """左上 PAGOS：合并在整块汇总区内，只画文字，不再单独画框。"""
        rows = self._footer_payments or []
        self.setFillColor(MUTED)
        self.setFont(f"{FONT_FAMILY}-Bold", 8)
        self.drawString(_page_margin() + inset, top - 5 * mm, self._footer_payments_title)
        self.setFont(FONT_FAMILY, 9)
        self.setFillColor(INK_SOFT)
        y = top - 5 * mm - PAY_ROW_H
        for label, amount in rows:
            self.drawString(_page_margin() + inset, y, str(label))
            if amount:
                self.drawRightString(value_x, y, str(amount))
            y -= PAY_ROW_H

    def _draw_watermark(self):
        text = (self._watermark_text or "").strip()
        if not text:
            return
        try:
            from reportlab.pdfbase.pdfmetrics import stringWidth

            self.saveState()
            custom = bool(_safe_hex_color(self._watermark_color))
            hex_color = _safe_hex_color(self._watermark_color, "#cbd5e1")
            self.setFillColor(colors.HexColor(hex_color))
            if custom:
                self.setFillAlpha(0.28)
            font = f"{FONT_FAMILY}-Bold"
            size = 58.0
            width = stringWidth(text, font, size)
            max_w = _page_w() * 0.82
            if width > max_w and width > 0:
                size = max(20.0, size * max_w / width)
            self.translate(_page_w() / 2.0, _page_h() / 2.0)
            self.rotate(32)
            self.setFont(font, size)
            self.drawCentredString(0, 0, text)
            self.restoreState()
        except Exception:
            pass

    def _draw_footer(self, total: int):
        self._draw_watermark()
        self.saveState()
        if self._page_border:
            # 外框贴合主体：左右/顶部仅留 2mm，底边与 TOTAL 色带下沿相接，
            # 让外框成为正文的边界，而不是悬空套在页面上的第二层框。
            pad = 2 * mm
            self.setStrokeColor(LINE)
            self.setLineWidth(0.45)
            self.rect(_page_margin() - pad, FOOTER_SAFE_Y, _content_w() + 2 * pad,
                      _page_h() - _page_margin() + pad - FOOTER_SAFE_Y, fill=0, stroke=1)
        if self._footer_note or self._show_page_numbers:
            y = FOOTER_NOTE_Y
            # 有合计色带的页面不再画这条细线，否则会压在色带下沿上。
            if not self._footer_band:
                self.setStrokeColor(LINE)
                self.setLineWidth(0.6)
                self.line(_page_margin(), y + 4, _page_w() - _page_margin(), y + 4)
            self.setFont(FONT_FAMILY, 7.5)
            self.setFillColor(MUTED)
            if self._footer_note:
                self.drawString(_page_margin(), y, self._footer_note)
            if self._show_page_numbers:
                self.drawRightString(_page_w() - _page_margin(), y, f"Página {self._pageNumber} de {total}")
        self.restoreState()

def _p(text, style) -> Paragraph:
    return Paragraph(text, style)


def _header_block(title, doc_no, meta_lines, company, st, title_color=None,
                  show_company: bool = True, show_doc_no: bool = True, show_title: bool = True,
                  show_logo: bool = False):
    """左公司抬头 / 右单据类型+编号，页眉之外的第二层信息。"""
    left = [_p(esc(company.get("name") or ""), st["company"])] if show_company else []
    if show_logo:
        logo = _company_logo_flowable(company)
        if logo is not None:
            name_flow = left[0] if left else ""
            brand = Table(
                [[logo, name_flow]],
                colWidths=[logo.drawWidth + 4 * mm, _block_w() * 0.60 - logo.drawWidth - 4 * mm],
            )
            brand.hAlign = "LEFT"
            brand.setStyle(TableStyle([
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("LEFTPADDING", (0, 0), (-1, -1), 0),
                ("RIGHTPADDING", (0, 0), (-1, -1), 0),
                ("TOPPADDING", (0, 0), (-1, -1), 0),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 0),
            ]))
            left = [brand]
    if not left:
        left = [""]
    title_style = st["doc_title"]
    if title_color:
        title_style = ParagraphStyle(
            "DocTitleColored",
            parent=st["doc_title"],
            textColor=colors.HexColor(title_color),
        )
    right = [_p(esc(title), title_style)] if show_title else []
    if show_doc_no:
        right.append(_p(esc(doc_no), st["doc_meta"]))
    for line in meta_lines:
        right.append(_p(esc(line), st["doc_meta"]))
    if not right:
        right = [""]
    table = Table([[left, right]], colWidths=[_block_w() * 0.60, _block_w() * 0.40])
    table.hAlign = "LEFT"
    table.setStyle(TableStyle([
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 0),
        ("RIGHTPADDING", (0, 0), (-1, -1), 0),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 0),
    ]))
    return table


def _party_line(line: str, style):
    """双方信息里的固定字段（RIF / Dirección / Teléfono 等）加粗加深，
    与填写内容区分开，避免信息多时糊成一片。"""
    raw = str(line or "")
    if ":" in raw:
        label, value = raw.split(":", 1)
        return _p(f'<font color="#0f172a"><b>{esc(label)}</b></font>:{esc(value)}', style)
    return _p(esc(raw), style)


def _parties(left_title, left_lines, right_title, right_lines, st,
             show_left: bool = True, show_right: bool = True):
    def cell(title, lines):
        content = [_p(esc(title), st["block_title"])]
        for line in lines:
            if line:
                content.append(_party_line(line, st["block_line"]))
        return content

    cells = []
    if show_left:
        cells.append(cell(left_title, left_lines))
    if show_right:
        cells.append(cell(right_title, right_lines))
    if not cells:
        return None
    if len(cells) == 1:
        col_widths = [_block_w()]
        boxes = [("BOX", (0, 0), (0, 0), 0.45, LINE)]
    else:
        col_widths = [_block_w() / 2, _block_w() / 2]
        boxes = [("BOX", (0, 0), (0, 0), 0.45, LINE), ("BOX", (1, 0), (1, 0), 0.45, LINE)]
    table = Table([cells], colWidths=col_widths)
    table.hAlign = "LEFT"
    table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), HEAD_BG),
        *boxes,
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("TOPPADDING", (0, 0), (-1, -1), 7),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 7),
        ("LEFTPADDING", (0, 0), (-1, -1), 9),
        ("RIGHTPADDING", (0, 0), (-1, -1), 9),
    ]))
    return table


def _items_table(
    columns,
    rows,
    st,
    compact: bool = False,
    font_size: str = "normal",
    text_align: str = "auto",
    width_mode: str = "auto",
    striped: bool = True,
    row_height_mm: float = 0,
    header_height_mm: float = 0,
    header_font_size: str = "auto",
    body_font_size: str = "auto",
    block_style: Optional[dict] = None,
):
    """columns: [(label, width_ratio, align)]；表头跨页重复。

    compact 用于订单/批发单的 25 行/页版式：轻微收紧行距与上下内边距，
    确保 25 行在带折扣、IGTF 和多种付款方式时仍能完整落在一页。
    font_size 是通用回退档位；header_font_size / body_font_size 为 auto 时沿用它。
    """
    scale_map = {"small": 0.88, "normal": 1.0, "large": 1.16}
    base_scale = scale_map.get(font_size, 1.0)
    head_scale = scale_map.get(header_font_size, base_scale) if header_font_size in scale_map else base_scale
    body_scale = scale_map.get(body_font_size, base_scale) if body_font_size in scale_map else base_scale

    def sized(style, scale: float, tag: str):
        if scale == 1.0:
            return style
        return ParagraphStyle(
            f"{style.name}{tag}{scale}",
            parent=style,
            fontSize=round(style.fontSize * scale, 1),
            leading=round(style.leading * scale, 1),
        )

    def cell_style(key: str):
        style = st[key]
        if compact:
            leading = {"td": 10.0, "td_right": 10.0, "td_center": 10.0, "td_desc": 9.2}.get(key)
            if leading:
                style = ParagraphStyle(f"{style.name}Compact", parent=style, leading=leading)
        return sized(style, body_scale, "Body")

    def pick_align(align):
        return text_align if text_align in ("left", "center", "right") else align

    head = []
    for label, ratio, align in columns:
        align = pick_align(align)
        style = st["th_left"] if align == "left" else st["th_right"] if align == "right" else st["th_center"]
        head.append(_p(esc(label), sized(style, head_scale, "Head")))
    body = [head]
    for row in rows:
        cells = []
        for (label, _, align), value in zip(columns, row):
            align = pick_align(align)
            if label in ("Código", "代码", "Code"):
                style = cell_style("td_code")
            elif label in ("Descripción", "描述", "Description"):
                style = cell_style("td_desc")
            elif label in ("Cant.", "数量", "Qty", "Qty."):
                style = cell_style("td_qty")
            else:
                style = cell_style(
                    "td" if align == "left" else "td_right" if align == "right" else "td_center"
                )
            cells.append(_p(esc(value), style))
        body.append(cells)

    count = max(1, len(columns))
    if width_mode == "equal":
        ratios = [1.0 / count] * count
    elif width_mode == "first_wide" and count > 1:
        ratios = [0.42] + [0.58 / (count - 1)] * (count - 1)
    elif width_mode == "first_wide":
        ratios = [1.0]
    else:
        ratios = [ratio for _, ratio, _ in columns]
    widths = [_block_w() * ratio for ratio in ratios]
    left_pt = _block_left()
    data_col = 0
    if left_pt > 0.01:
        head = [""] + head
        body = [[""] + row for row in body]
        widths = [left_pt] + widths
        data_col = 1
    table = Table(body, colWidths=widths, repeatRows=1)
    table.hAlign = "LEFT"
    row_pad = 1.0 if compact else 3
    head_pad = 2.0 if compact else 5
    if row_height_mm and row_height_mm > 0:
        base_lead = 10.0 if compact else 11.5
        row_pad = max(1.0, (float(row_height_mm) * mm - base_lead) / 2.0)
    if header_height_mm and header_height_mm > 0:
        head_lead = 9.5 if compact else 10.5
        head_pad = max(1.0, (float(header_height_mm) * mm - head_lead) / 2.0)
    style_cmds = [
        ("BACKGROUND", (data_col, 0), (-1, 0), HEAD_BG),
        ("TEXTCOLOR", (data_col, 0), (-1, 0), INK),
        ("LINEBELOW", (data_col, 0), (-1, 0), 0.45, INK_SOFT),
        ("GRID", (data_col, 0), (-1, -1), 0.3, LINE),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("TOPPADDING", (data_col, 0), (-1, -1), row_pad),
        ("BOTTOMPADDING", (data_col, 0), (-1, -1), row_pad),
        ("TOPPADDING", (data_col, 0), (-1, 0), head_pad),
        ("BOTTOMPADDING", (data_col, 0), (-1, 0), head_pad),
        ("LEFTPADDING", (data_col, 0), (-1, -1), 4),
        ("RIGHTPADDING", (data_col, 0), (-1, -1), 4),
        ("ROWBACKGROUNDS", (data_col, 1), (-1, -1), [colors.white, ZEBRA] if striped else [colors.white, colors.white]),
    ]
    if data_col:
        style_cmds += [
            ("LEFTPADDING", (0, 0), (0, -1), 0),
            ("RIGHTPADDING", (0, 0), (0, -1), 0),
            ("TOPPADDING", (0, 0), (0, -1), 0),
            ("BOTTOMPADDING", (0, 0), (0, -1), 0),
        ]
    if block_style:
        bpad = float(block_style.get("padding_mm") or 0) * mm
        if bpad > 0.01:
            # 明细表可能跨页，不能套外层 1×1 表格；把内边距折进外侧单元格/首尾行。
            style_cmds += [
                ("LEFTPADDING", (data_col, 0), (-1, -1), 4 + bpad),
                ("RIGHTPADDING", (data_col, 0), (-1, -1), 4 + bpad),
                ("TOPPADDING", (data_col, 0), (-1, 0), head_pad + bpad),
                ("BOTTOMPADDING", (data_col, -1), (-1, -1), row_pad + bpad),
            ]
        bw = float(block_style.get("border_width_mm") or 0) * mm
        bg = _safe_hex_color(block_style.get("background_color"))
        if bg:
            # 明确指定底色时统一铺底（覆盖表头/斑马纹，避免只影响空隙）。
            style_cmds.append(("BACKGROUND", (data_col, 0), (-1, -1), colors.HexColor(bg)))
        if block_style.get("border") and bw > 0:
            bcolor = _safe_hex_color(block_style.get("border_color"), "#94a3b8")
            style_cmds.append(("BOX", (data_col, 0), (-1, -1), bw, colors.HexColor(bcolor)))
    table.setStyle(TableStyle(style_cmds))
    return table


def _totals_table(totals, st):
    """totals: [(label, value, emphasize)]，右对齐 45% 宽。

    兼容旧调用方传入的 (label, value) 两元组（等价于 emphasize=False）。
    """
    normalized = []
    for row in totals:
        if len(row) >= 3:
            label, value, emph = row[0], row[1], row[2]
        else:
            label, value = row[0], row[1]
            emph = False
        normalized.append((label, value, emph))
    totals = normalized
    body = []
    for label, value, emph in totals:
        body.append([
            _p(esc(label), st["total_label_em"] if emph else st["total_label"]),
            _p(esc(value), st["total_value_em"] if emph else st["total_value"]),
        ])
    explicit_w = _BLOCK_W_CTX.get()
    if explicit_w is not None:
        # 自由排版指定了区块宽度：合计表直接填满该区块，随 x/w 整体移动 / 缩放。
        width = max(12 * mm, explicit_w)
    else:
        width = _content_w() * 0.45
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
    if explicit_w is not None:
        table.hAlign = "LEFT"
        return table
    # 默认版式右对齐摆放：外层 1×1 表格占位
    outer = Table([["", table]], colWidths=[_content_w() * 0.55, width])
    outer.hAlign = "LEFT"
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
    table = Table([[left_cell, right_cell]], colWidths=[_block_w() / 2, _block_w() / 2])
    table.hAlign = "LEFT"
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
    table = Table([[content]], colWidths=[_block_w()])
    table.hAlign = "LEFT"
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
    table = Table([cells], colWidths=[_block_w() / len(pairs)] * len(pairs))
    table.hAlign = "LEFT"
    table.setStyle(TableStyle([
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("TOPPADDING", (0, 0), (-1, -1), 6),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
        ("LEFTPADDING", (0, 0), (-1, -1), 6),
        ("RIGHTPADDING", (0, 0), (-1, -1), 6),
    ]))
    return table


def _payments_block(rows, title, st):
    """A4 自由排版里的付款 / 条件区块（对应预览里的 payments 区块）。"""
    flow = [_p(esc(title or "PAGOS"), st["block_title"])]
    body = []
    value_style = ParagraphStyle("PaymentValue", parent=st["block_line"], alignment=TA_RIGHT)
    for label, amount in rows or []:
        body.append([
            _p(esc(str(label or "")), st["block_line"]),
            _p(esc(str(amount or "")), value_style),
        ])
    if body:
        table = Table(body, colWidths=[_block_w() * 0.6, _block_w() * 0.4])
        table.hAlign = "LEFT"
        table.setStyle(TableStyle([
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("LEFTPADDING", (0, 0), (-1, -1), 0),
            ("RIGHTPADDING", (0, 0), (-1, -1), 0),
            ("TOPPADDING", (0, 0), (-1, -1), 2),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 2),
            ("LINEBELOW", (0, -1), (-1, -1), 0.4, LINE),
        ]))
        flow.append(table)
    return flow


# 列名 → 模板选项 key（多语言表头都认）；匹配不到的列永远保留。
_COLUMN_OPTION_ALIASES = {
    "item_no": ("item", "ítem", "nro. / item", "#", "nro", "nro.", "no.", "序号"),
    "code": ("código", "codigo", "代码", "code", "sku / ref"),
    "desc": ("descripción", "descripcion", "描述", "description"),
    "unit_price": ("p. unit.", "p. unit", "p.u.", "p. unitario", "precio unit.", "单价", "unit price"),
    "qty": ("cant.", "cant", "cantidad", "cantidad / pedido", "pedido", "数量", "qty", "qty."),
    "total": ("total", "total / importe", "金额", "importe"),
    "received": ("recibido", "received"),
    "pending": ("pendiente", "pend.", "pending"),
    "label": ("canal", "turno", "label"),
    "system": ("sistema", "sistema usd", "system"),
    "real": ("real", "real usd"),
    "difference": ("diferencia", "diferencia usd", "difference"),
    "cashier": ("cajero", "cashier"),
    "closed_at": ("cierre", "fecha cierre", "closed at"),
}


def _column_option_key(label) -> Optional[str]:
    text = str(label or "").strip().lower()
    for key, aliases in _COLUMN_OPTION_ALIASES.items():
        if text in aliases:
            return key
    return None


def _filter_item_columns(columns, rows, opts):
    """按模板列配置去掉/排序/改表头/调宽/对齐列，并同步重排数据行。

    兼容旧模板：没有 columns 时沿用 show_* / label_* 与全局 column_width/align。
    """
    config = column_config_map(opts)
    order = column_order(opts)
    indexed = []
    for index, column in enumerate(columns):
        key = _column_option_key(column[0])
        if key and not column_visible(opts, key):
            continue
        indexed.append((index, key, column))
    if not indexed:
        return columns, rows

    # 配置了 columns 的列按配置顺序排；未识别的列保持原顺序排在末尾。
    if order:
        indexed.sort(key=lambda item: (order.get(item[1], 10_000) if item[1] else 10_000, item[0]))
    kept_indices = [item[0] for item in indexed]

    width_mode = str(opts.get("column_width") or "auto")
    global_align = str(opts.get("align") or "auto")
    n = len(indexed)
    custom_widths = False
    weights = []
    resolved = []
    for pos, (_, key, column) in enumerate(indexed):
        entry = column_entry(opts, key) if key else {}
        custom_width = entry.get("width") if isinstance(entry, dict) else 0
        # 权重统一用「百分比份额」：自定义 width 直接是 1–60，未自定义的
        # 按原比例 ×100，这样 20 就不会和 0.37 这种比例值混用。
        if isinstance(custom_width, int) and custom_width > 0:
            custom_widths = True
            weight = float(custom_width)
        elif width_mode == "equal":
            weight = 100.0 / max(1, n)
        elif width_mode == "first_wide":
            weight = 42.0 if pos == 0 else (58.0 / (n - 1) if n > 1 else 100.0)
        else:
            weight = float(column[1]) * 100.0
        weights.append(weight)

        custom_label = column_custom_label(opts, key) if key else ""
        entry_align = str(entry.get("align") or "auto") if isinstance(entry, dict) else "auto"
        if entry_align in ("left", "center", "right"):
            align = entry_align
        elif global_align in ("left", "center"):
            align = global_align
        else:
            align = column[2]
        resolved.append((custom_label or column[0], align))

    if custom_widths or width_mode in ("equal", "first_wide"):
        total = sum(weights) or 1.0
        ratios = [weight / total for weight in weights]
    elif len(kept_indices) != len(columns):
        total = sum(weights) or 1.0
        ratios = [weight / total for weight in weights]
    else:
        ratios = [float(column[1]) for _, _, column in indexed]

    new_columns = tuple(
        (resolved[i][0], ratios[i], resolved[i][1]) for i in range(n)
    )
    reordered = kept_indices != list(range(len(columns)))
    new_rows = (
        [tuple(row[i] for i in kept_indices if i < len(row)) for row in rows]
        if reordered
        else rows
    )
    return new_columns, new_rows

_PAPER_SIZES_PT = {"a4": (595.28, 841.89), "a5": (419.53, 595.28), "letter": (612.0, 792.0)}


def _fit_pdf_to_paper(pdf_path: str, paper: str, orientation: str = "portrait") -> None:
    """把按 A4 排版的 PDF 等比缩放到目标纸张（a5 / letter）；a4 或未知值不动。"""
    import os

    paper = (paper or "a4").strip().lower()
    target = _PAPER_SIZES_PT.get(paper)
    if not target or paper == "a4":
        return
    if orientation == ORIENTATION_LANDSCAPE:
        target = (target[1], target[0])
    import fitz

    tw, th = target
    src = fitz.open(pdf_path)
    out = fitz.open()
    try:
        for page in src:
            r = page.rect
            scale = min(tw / r.width, th / r.height)
            w, h = r.width * scale, r.height * scale
            dst = out.new_page(width=tw, height=th)
            dst.show_pdf_page(
                fitz.Rect((tw - w) / 2, (th - h) / 2, (tw + w) / 2, (th + h) / 2),
                src,
                page.number,
            )
        tmp = f"{pdf_path}.paper.pdf"
        out.save(tmp)
    finally:
        src.close()
        out.close()
    os.replace(tmp, pdf_path)


@_orientation_page_context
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
    payment_lines: Optional[Sequence[tuple]] = None,
    signatures: Optional[Sequence[str]] = None,
    footer_note: str = "",
    show_page_numbers: bool = True,
    pin_currency_totals: bool = False,
    pin_totals_every_page: bool = False,
    pinned_payments: Optional[Sequence[tuple]] = None,
    payments_title: str = "PAGOS",
    rows_per_page: int = 0,
    title_color: Optional[str] = None,
    compact_rows: bool = False,
    page_border: bool = True,
    layout: Optional[dict] = None,
    paper: str = "a4",
) -> None:
    st = _styles()
    _PAGE_MARGIN_CTX.set(MARGIN)
    blocks = layout_blocks(layout)
    meta_lines = list(meta_lines)
    qr_items_columns = list(columns)
    qr_items_rows = [list(row) for row in rows]

    # ── 模板（layout）生效时按模板覆盖入参；layout=None 走改造前的原有路径 ──
    block_order: list[str] = []
    show_header = show_parties = show_items = True
    show_company = show_doc_no = show_title = True
    show_party_left = show_party_right = True
    show_totals = True
    show_logo = False
    watermark_text = ""
    watermark_color = ""
    item_font_size = "normal"
    item_text_align = "auto"
    item_width_mode = "auto"
    item_striped = True
    item_row_height_mm = 0.0
    item_header_height_mm = 0.0
    item_header_font_size = "auto"
    item_body_font_size = "auto"
    if blocks is not None:
        block_order = [
            str(b.get("type") or "")
            for b in (layout or {}).get("blocks") or []
            if isinstance(b, dict) and b.get("enabled")
        ]
        header_opts = blocks.get("header")
        show_header = header_opts is not None
        if header_opts:
            show_company = bool(header_opts.get("show_company", True))
            show_title = bool(header_opts.get("show_title", True))
            show_doc_no = bool(header_opts.get("show_doc_no", True))
            show_logo = bool(header_opts.get("show_logo", False))
            watermark_text = str(header_opts.get("watermark_text") or "").strip()
            watermark_color = str(header_opts.get("watermark_color") or "").strip()
            tpl_color = str(header_opts.get("title_color") or "").strip()
            if tpl_color:
                title_color = tpl_color
            tpl_title = str(header_opts.get("title_text") or "").strip()
            if tpl_title:
                title = tpl_title
            try:
                pm = int(header_opts.get("page_margin_mm") or 0)
            except (TypeError, ValueError):
                pm = 0
            if 5 <= pm <= 20:
                _PAGE_MARGIN_CTX.set(pm * mm)
        parties_opts = blocks.get("parties")
        show_parties = parties_opts is not None
        if parties_opts:
            show_party_left = bool(parties_opts.get("show_company", True))
            show_party_right = bool(parties_opts.get("show_client", True))
            left_lines = [line for line in (left_lines or []) if _party_company_line_allowed(line, parties_opts)]
            if not show_party_left and not show_party_right:
                show_parties = False
        if "meta" not in blocks:
            meta_lines = []
        items_opts = blocks.get("items")
        show_items = items_opts is not None
        if items_opts:
            columns, rows = _filter_item_columns(columns, rows, items_opts)
            if "rows_per_page" in items_opts:
                rows_per_page = int(items_opts.get("rows_per_page") or 0)
            compact_rows = bool(items_opts.get("compact", compact_rows))
            item_font_size = str(items_opts.get("font_size") or "normal")
            item_header_font_size = str(items_opts.get("header_font_size") or "auto")
            item_body_font_size = str(items_opts.get("body_font_size") or "auto")
            # 列宽/对齐已在 _filter_item_columns 里按列解析完毕
            item_text_align = "auto"
            item_width_mode = "auto"
            item_striped = bool(items_opts.get("striped", True))
            try:
                item_row_height_mm = float(items_opts.get("row_height_mm") or 0)
            except (TypeError, ValueError):
                item_row_height_mm = 0.0
            try:
                item_header_height_mm = float(items_opts.get("header_height_mm") or 0)
            except (TypeError, ValueError):
                item_header_height_mm = 0.0
        totals_opts = blocks.get("totals")
        show_totals = totals_opts is not None
        if totals_opts:
            if not bool(totals_opts.get("dual_currency", True)):
                currency_totals = None
            pin_currency_totals = bool(totals_opts.get("pin_to_footer", pin_currency_totals))
        else:
            currency_totals = None
            pin_currency_totals = False
        if "notes" not in blocks:
            notes = None
        else:
            notes_extra = str((blocks.get("notes") or {}).get("text") or "").strip()
            if notes_extra:
                notes = (notes[0], [*notes[1], notes_extra]) if notes else ("OBSERVACIONES", [notes_extra])
            if layout_settings(layout)["hide_empty_blocks"] and notes:
                kept = [line for line in notes[1] if str(line).strip()]
                notes = (notes[0], kept) if kept else None
        if "signatures" not in blocks:
            signatures = None
        elif signatures:
            sig_opts = blocks.get("signatures") or {}
            sig_list = list(signatures)
            first = str(sig_opts.get("first_label") or "").strip()
            second = str(sig_opts.get("second_label") or "").strip()
            if first and sig_list:
                sig_list[0] = first
            if second and len(sig_list) > 1:
                sig_list[1] = second
            signatures = sig_list
        if "payments" not in blocks:
            pinned_payments = None
        footer_opts = blocks.get("footer")
        if footer_opts is None:
            footer_note = ""
            show_page_numbers = False
        else:
            show_page_numbers = bool(footer_opts.get("show_page_numbers", show_page_numbers))
            tpl_footer_text = str(footer_opts.get("text") or "").strip()
            if tpl_footer_text:
                footer_note = tpl_footer_text

    custom_elements = []
    if isinstance(layout, dict) and isinstance(layout.get("elements"), list):
        custom_elements = [el for el in layout.get("elements") if isinstance(el, dict)]
    element_ctx = build_element_context(
        company=company,
        title=title,
        doc_no=doc_no,
        meta_lines=meta_lines,
        left_lines=left_lines,
        right_lines=right_lines,
        totals=totals,
        currency_totals=currency_totals,
        notes=notes,
        items=(qr_items_columns, qr_items_rows),
        payment_lines=payment_lines,
    ) if custom_elements else {}

    page_size = rows_per_page if rows_per_page and rows_per_page > 0 else max(1, len(rows))
    chunks = [list(rows[i : i + page_size]) for i in range(0, len(rows), page_size)] or [[]]
    full_bottom = 34 * mm
    positions = layout.get("positions") if isinstance(layout, dict) else None
    absolute_layout = blocks is not None and _has_absolute_positions(positions)
    positioned_blocks: list[tuple[object, float, float, float, float]] = []
    items_position: Optional[tuple[float, float, float, float]] = None
    items_flowable = None

    story = []
    if blocks is None:
        for page_index, chunk in enumerate(chunks):
            if page_index == 0:
                story += [
                    _header_block(title, doc_no, meta_lines, company, st, title_color=title_color, show_logo=show_logo),
                    Spacer(1, 5),
                    _parties(left_title, left_lines, right_title, right_lines, st),
                    Spacer(1, 5),
                ]
            else:
                if pin_currency_totals and not pin_totals_every_page and page_index == len(chunks) - 1:
                    story.append(NextPageTemplate("last"))
                story.append(PageBreak())
            story.append(
                _items_table(
                    columns, chunk, st, compact=compact_rows,
                    font_size=item_font_size, text_align=item_text_align, width_mode=item_width_mode,
                    striped=item_striped, row_height_mm=item_row_height_mm,
                    header_height_mm=item_header_height_mm,
                    header_font_size=item_header_font_size,
                    body_font_size=item_body_font_size,
                )
            )

        if not pin_currency_totals:
            story += [Spacer(1, 6), _totals_table(totals, st)]
            if currency_totals:
                story += [Spacer(1, 8), _dual_currency_totals(currency_totals[0], currency_totals[1], st)]
        if notes:
            story += [Spacer(1, 10), _notes_block(notes[0], notes[1], st)]
        if signatures:
            story += [Spacer(1, 14), _signatures(signatures, st)]
        # 固定页底的订单/批发单汇总画在 canvas 页脚里，正文末尾不再塞 Spacer：
        # 18 行刚好填满时，多一个 spacer 也会把整页挤出一个只有页脚的空白页。
        if not (compact_rows and pin_currency_totals):
            story.append(Spacer(1, 10))
    elif absolute_layout:
        # 二维自由排版：各区块按 positions 的 x/y/w/h 画在第一页（坐标原点为
        # 页边距内的内容区左上角）。明细表单独放进 Frame，行数超出会自动分页。
        content_w_pt = _content_w()
        content_h_pt = _page_h() - _page_margin() - full_bottom
        cursor_y_mm = 0.0

        def box_for(block_type: str) -> tuple[float, float, float, float]:
            nonlocal cursor_y_mm
            raw = positions.get(block_type) if isinstance(positions, dict) else None
            max_w_mm = content_w_pt / mm
            max_h_mm = content_h_pt / mm
            if isinstance(raw, dict) and "y_mm" in raw:
                x_mm = float(raw.get("x_mm") or 0)
                y_mm = float(raw.get("y_mm") or 0)
                w_mm = float(raw.get("w_mm") or 0)
                h_mm = float(raw.get("h_mm") or 0)
            else:
                # 兼容部分区块未提供二维坐标（例如后来重新启用某区块）：顺序往下排。
                x_mm = 0.0
                y_mm = cursor_y_mm
                w_mm = max_w_mm
                h_mm = min(30.0, max(6.0, max_h_mm - cursor_y_mm))
                cursor_y_mm = min(max_h_mm, y_mm + h_mm + 5.0)
            x_mm = max(0.0, min(x_mm, max(0.0, max_w_mm - 5.0)))
            y_mm = max(0.0, min(y_mm, max(0.0, max_h_mm - 3.0)))
            w_mm = max(5.0, min(w_mm or max_w_mm, max_w_mm - x_mm))
            h_mm = max(3.0, min(h_mm or (max_h_mm - y_mm), max_h_mm - y_mm))
            left = _page_margin() + x_mm * mm
            top = _page_h() - _page_margin() - y_mm * mm
            return left, top, w_mm * mm, h_mm * mm

        def build_with_width(width_pt: float, factory):
            tok_w = _BLOCK_W_CTX.set(width_pt)
            tok_l = _BLOCK_LEFT_CTX.set(0.0)
            try:
                return factory()
            finally:
                _BLOCK_W_CTX.reset(tok_w)
                _BLOCK_LEFT_CTX.reset(tok_l)

        def inner_width_for(style: dict, width_pt: float) -> float:
            pad, border_pt = _block_pad_pt(style)
            return max(6 * mm, width_pt - 2 * pad - 2 * border_pt)

        for block_type in block_order:
            if block_type == "header" and show_header:
                left, top, width_pt, height_pt = box_for(block_type)
                style = _block_style(positions, block_type)
                st_block = _styled_block_styles(st, style)
                inner_w = inner_width_for(style, width_pt)
                flow = build_with_width(
                    inner_w,
                    lambda: _header_block(
                        title, doc_no, meta_lines, company, st_block,
                        title_color=title_color,
                        show_company=show_company,
                        show_title=show_title,
                        show_doc_no=show_doc_no,
                        show_logo=show_logo,
                    ),
                )
                flow = _wrap_block_flow(flow, width_pt, style)
                positioned_blocks.append((flow, left, top, width_pt, height_pt))
            elif block_type == "parties" and show_parties:
                left, top, width_pt, height_pt = box_for(block_type)
                style = _block_style(positions, block_type)
                st_block = _styled_block_styles(st, style)
                inner_w = inner_width_for(style, width_pt)
                parties = build_with_width(
                    inner_w,
                    lambda: _parties(
                        left_title, left_lines, right_title, right_lines, st_block,
                        show_left=show_party_left,
                        show_right=show_party_right,
                    ),
                )
                if parties is not None:
                    parties = _wrap_block_flow(parties, width_pt, style)
                    positioned_blocks.append((parties, left, top, width_pt, height_pt))
            elif block_type == "items" and show_items:
                left, top, width_pt, height_pt = box_for(block_type)
                style = _block_style(positions, block_type)
                st_items = _styled_block_styles(st, style, align=False)
                items_align = style["align"] if style["align"] != "auto" else item_text_align
                items_flowable = build_with_width(
                    width_pt,
                    lambda: _items_table(
                        columns, rows, st_items, compact=compact_rows,
                        font_size=item_font_size, text_align=items_align, width_mode=item_width_mode,
                        striped=item_striped, row_height_mm=item_row_height_mm,
                        header_height_mm=item_header_height_mm,
                        header_font_size=item_header_font_size,
                        body_font_size=item_body_font_size,
                        block_style=style,
                    ),
                )
                items_position = (left, top, width_pt, height_pt)
            elif block_type == "totals" and show_totals:
                left, top, width_pt, height_pt = box_for(block_type)
                style = _block_style(positions, block_type)
                st_block = _styled_block_styles(st, style)
                inner_w = inner_width_for(style, width_pt)
                def _totals_flow():
                    flow = [_totals_table(totals, st_block)]
                    if currency_totals:
                        flow += [Spacer(1, 8), _dual_currency_totals(currency_totals[0], currency_totals[1], st_block)]
                    return flow
                flow = build_with_width(inner_w, _totals_flow)
                flow = _wrap_block_flow(flow, width_pt, style)
                positioned_blocks.append((flow, left, top, width_pt, height_pt))
            elif block_type == "payments" and pinned_payments:
                left, top, width_pt, height_pt = box_for(block_type)
                style = _block_style(positions, block_type)
                st_block = _styled_block_styles(st, style)
                inner_w = inner_width_for(style, width_pt)
                flow = build_with_width(
                    inner_w, lambda: _payments_block(pinned_payments, payments_title, st_block)
                )
                flow = _wrap_block_flow(flow, width_pt, style)
                positioned_blocks.append((flow, left, top, width_pt, height_pt))
            elif block_type == "notes" and notes:
                left, top, width_pt, height_pt = box_for(block_type)
                style = _block_style(positions, block_type)
                st_block = _styled_block_styles(st, style)
                inner_w = inner_width_for(style, width_pt)
                flow = build_with_width(inner_w, lambda: _notes_block(notes[0], notes[1], st_block))
                flow = _wrap_block_flow(flow, width_pt, style)
                positioned_blocks.append((flow, left, top, width_pt, height_pt))
            elif block_type == "signatures" and signatures:
                left, top, width_pt, height_pt = box_for(block_type)
                style = _block_style(positions, block_type)
                st_block = _styled_block_styles(st, style)
                inner_w = inner_width_for(style, width_pt)
                flow = build_with_width(inner_w, lambda: _signatures(signatures, st_block))
                flow = _wrap_block_flow(flow, width_pt, style)
                positioned_blocks.append((flow, left, top, width_pt, height_pt))
        # 自由排版的 items 区块在固定高度框内显示；rows_per_page > 0 时按
        # 「每页最多 N 行 + 区块/后续页可用高度」分块，块间强制分页并重复表头，
        # 与前端预览 paginateItemRows 的规则保持一致。
        if (
            items_position is not None
            and items_flowable is not None
            and rows
            and rows_per_page
            and rows_per_page > 0
        ):
            item_left, item_top, item_width, item_height = items_position
            item_bottom = max(full_bottom, item_top - item_height)
            first_cap = max(1.0, item_top - item_bottom)
            later_cap = max(1.0, _page_h() - _page_margin() - full_bottom)
            items_flowable.wrap(item_width, 10**7)
            row_heights = [float(h) for h in (getattr(items_flowable, "_rowHeights", None) or [])]
            header_h = row_heights[0] if row_heights else 0.0
            data_heights = row_heights[1:]

            def _fit_rows(start: int, capacity: float) -> int:
                used = header_h
                count = 0
                while start + count < len(data_heights):
                    if count >= rows_per_page:
                        break
                    row_h = data_heights[start + count]
                    if count > 0 and used + row_h > capacity + 0.5:
                        break
                    used += row_h
                    count += 1
                    if used > capacity + 0.5:
                        break
                return max(1, count)

            counts: list[int] = []
            cursor = 0
            first_count = _fit_rows(0, first_cap)
            counts.append(first_count)
            cursor += first_count
            while cursor < len(rows):
                count = _fit_rows(cursor, later_cap)
                counts.append(count)
                cursor += count

            def _chunk_table(item_rows):
                return build_with_width(
                    item_width,
                    lambda: _items_table(
                        columns, item_rows, st_items, compact=compact_rows,
                        font_size=item_font_size, text_align=items_align, width_mode=item_width_mode,
                        striped=item_striped, row_height_mm=item_row_height_mm,
                        header_height_mm=item_header_height_mm,
                        header_font_size=item_header_font_size,
                        body_font_size=item_body_font_size,
                        block_style=style,
                    ),
                )

            chunk_flows = []
            cursor = 0
            for idx, count in enumerate(counts):
                if idx:
                    chunk_flows.append(PageBreak())
                chunk_flows.append(_chunk_table(rows[cursor : cursor + count]))
                cursor += count
            items_flowable = chunk_flows[0] if len(chunk_flows) == 1 else chunk_flows
        # 二维排版时合计/付款已按坐标绘制，不再使用页脚固定汇总区。
        pin_currency_totals = False
    else:
        # 模板路径：按 blocks 顺序组装正文。meta 画在 header 里；totals/payments
        # 固定页底时由页脚 canvas 负责，不在正文流里。
        items_done = False
        for block_type in block_order:
            left_pt, width_pt = _position_geometry(positions, block_type)
            tok_left = _BLOCK_LEFT_CTX.set(left_pt)
            tok_width = _BLOCK_W_CTX.set(width_pt)
            if block_type == "header" and show_header:
                story.append(
                    _inset_flow(
                        _header_block(
                            title, doc_no, meta_lines, company, st,
                            title_color=title_color,
                            show_company=show_company,
                            show_title=show_title,
                            show_doc_no=show_doc_no,
                            show_logo=show_logo,
                        ),
                        left_pt, width_pt,
                    )
                )
                story.append(Spacer(1, 5))
            elif block_type == "parties" and show_parties:
                parties = _parties(
                    left_title, left_lines, right_title, right_lines, st,
                    show_left=show_party_left,
                    show_right=show_party_right,
                )
                if parties is not None:
                    story.append(_inset_flow(parties, left_pt, width_pt))
                    story.append(Spacer(1, 5))
            elif block_type == "items" and show_items and not items_done:
                items_done = True
                for page_index, chunk in enumerate(chunks):
                    if page_index > 0:
                        if pin_currency_totals and not pin_totals_every_page and page_index == len(chunks) - 1:
                            story.append(NextPageTemplate("last"))
                        story.append(PageBreak())
                    story.append(
                        _items_table(
                            columns, chunk, st, compact=compact_rows,
                            font_size=item_font_size, text_align=item_text_align, width_mode=item_width_mode,
                            striped=item_striped, row_height_mm=item_row_height_mm,
                            header_height_mm=item_header_height_mm,
                            header_font_size=item_header_font_size,
                            body_font_size=item_body_font_size,
                        )
                    )
            elif block_type == "totals" and show_totals and not pin_currency_totals:
                story.append(Spacer(1, 6))
                story.append(_inset_flow(_totals_table(totals, st), left_pt, width_pt))
                if currency_totals:
                    story.append(Spacer(1, 8))
                    story.append(_inset_flow(_dual_currency_totals(currency_totals[0], currency_totals[1], st), left_pt, width_pt))
            elif block_type == "notes" and notes:
                story.append(Spacer(1, 10))
                story.append(_inset_flow(_notes_block(notes[0], notes[1], st), left_pt, width_pt))
            elif block_type == "signatures" and signatures:
                story.append(Spacer(1, 14))
                story.append(_inset_flow(_signatures(signatures, st), left_pt, width_pt))
            _BLOCK_LEFT_CTX.reset(tok_left)
            _BLOCK_W_CTX.reset(tok_width)
        if not (compact_rows and pin_currency_totals):
            story.append(Spacer(1, 10))

    # 固定页底时：普通页尽量多放内容，最后一页为金额区预留空间。
    # PAGOS 与合计左右并排后，页底高度取两者较高的一侧；正文让开该高度即可。
    pinned = list(pinned_payments or []) if pin_currency_totals else []
    footer_top = summary_top(len(totals), len(pinned)) if pin_currency_totals else full_bottom
    body_gap = 1 * mm if compact_rows else 4 * mm
    last_bottom = footer_top + body_gap if pin_currency_totals else full_bottom
    doc = BaseDocTemplate(
        pdf_path,
        pagesize=(_page_w(), _page_h()),
        leftMargin=_page_margin(),
        rightMargin=_page_margin(),
        topMargin=_page_margin(),
        bottomMargin=full_bottom,
        title=f"{title} {doc_no}",
        author=company.get("name") or "",
    )
    full_frame = Frame(_page_margin(), full_bottom, _content_w(), _page_h() - _page_margin() - full_bottom, id="body")
    last_frame = Frame(_page_margin(), last_bottom, _content_w(), _page_h() - _page_margin() - last_bottom, id="last")
    if absolute_layout:
        if items_position is not None and items_flowable is not None:
            item_left, item_top, item_width, item_height = items_position
            item_bottom = max(full_bottom, item_top - item_height)
            first_frame = Frame(
                item_left, item_bottom, item_width, max(1.0, item_top - item_bottom),
                leftPadding=0, rightPadding=0, topPadding=0, bottomPadding=0, id="items_first",
            )
            later_frame = Frame(
                item_left, full_bottom, item_width,
                max(1.0, _page_h() - _page_margin() - full_bottom),
                leftPadding=0, rightPadding=0, topPadding=0, bottomPadding=0, id="items_later",
            )
            # 首屏由 first 模板绘制二维区块（表头/客户/合计等），从第二页起切到
            # later 模板：只延续明细表并重复表头，不再重复绘制首页固定区块。
            story = [
                NextPageTemplate("later"),
                *(list(items_flowable) if isinstance(items_flowable, list) else [items_flowable]),
            ]
        else:
            first_frame = Frame(
                _page_margin(), full_bottom, max(1.0, _content_w()), 1.0,
                leftPadding=0, rightPadding=0, topPadding=0, bottomPadding=0, id="dummy",
            )
            later_frame = first_frame
            story = [Spacer(1, 0.1)]
        def _draw_first(canv, _doc):
            for flow, left, top, width_pt, height_pt in positioned_blocks:
                content = list(flow) if isinstance(flow, (list, tuple)) else [flow]
                kif = KeepInFrame(width_pt, height_pt, content, mode="shrink", hAlign="LEFT", vAlign="TOP")
                kif.canv = canv
                _, actual_h = kif.wrap(width_pt, height_pt)
                kif.drawOn(canv, left, top - actual_h)

        # 自由元素层必须盖在所有区块/明细 flowable 之上（与前端预览叠加层一致），
        # onPage 在 flowable 之前执行，因此这里改到 onPageEnd 绘制。
        def _draw_first_end(canv, _doc):
            draw_custom_elements(canv, custom_elements, element_ctx, scopes={"first", "all"})

        def _draw_later_end(canv, _doc):
            draw_custom_elements(canv, custom_elements, element_ctx, scopes={"all"})

        templates = [
            PageTemplate(id="first", frames=[first_frame], onPage=_draw_first, onPageEnd=_draw_first_end),
            PageTemplate(id="later", frames=[later_frame], onPageEnd=_draw_later_end),
        ]
        doc.addPageTemplates(templates)
        doc.build(
            story,
            canvasmaker=lambda *a, **kw: _NumberedCanvas(
                *a,
                footer_note=footer_note,
                show_page_numbers=show_page_numbers,
                footer_band=None,
                footer_totals=None,
                footer_payments=None,
                footer_payments_title=payments_title,
                footer_summary_every_page=False,
                page_border=page_border,
                watermark_text=watermark_text,
                watermark_color=watermark_color,
                **kw,
            ),
        )
    else:
        def _draw_elements_on_page(canv, _doc):
            scopes = {"first", "all"} if canv.getPageNumber() == 1 else {"all"}
            draw_custom_elements(canv, custom_elements, element_ctx, scopes=scopes)

        page_kwargs = {"onPageEnd": _draw_elements_on_page} if custom_elements else {}
        if pin_currency_totals:
            templates = [PageTemplate(id="last", frames=[last_frame], **page_kwargs)]
            if not pin_totals_every_page and len(chunks) > 1:
                templates.insert(0, PageTemplate(id="full", frames=[full_frame], **page_kwargs))
        else:
            templates = [PageTemplate(id="a4", frames=[full_frame], **page_kwargs)]
        doc.addPageTemplates(templates)
        doc.build(
            story,
            canvasmaker=lambda *a, **kw: _NumberedCanvas(
                *a,
                footer_note=footer_note,
                show_page_numbers=show_page_numbers,
                footer_band=currency_totals if pin_currency_totals and currency_totals else None,
                footer_totals=totals if pin_currency_totals else None,
                footer_payments=pinned or None,
                footer_payments_title=payments_title,
                footer_summary_every_page=pin_totals_every_page,
                page_border=page_border,
                watermark_text=watermark_text,
                watermark_color=watermark_color,
                **kw,
            ),
        )
    _overlay_last_page_elements(pdf_path, custom_elements, element_ctx)
    _fit_pdf_to_paper(pdf_path, paper, layout_orientation(layout))
    apply_pdf_copies(pdf_path, layout)


# ───────────────────────── 单据构建器 ─────────────────────────

def company_from_settings(settings, store=None) -> dict:
    from app.services.store_header import store_company_overrides

    overrides = store_company_overrides(settings=settings, store=store) if store is not None else {}
    name = overrides.get("name") or (getattr(settings, "company_name", "") or "").strip()
    rif = overrides.get("rif") or (getattr(settings, "rif", "") or "").strip()
    address = overrides.get("address") or (getattr(settings, "address", "") or "").strip()
    phone = overrides.get("phone") or (getattr(settings, "phone", "") or "").strip()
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
        "logo_url": overrides.get("logo_url") or (getattr(settings, "logo_url", "") or "").strip(),
        "meta": meta,
    }


ITEM_COLUMNS = (
    ("Código", 0.12, "left"),
    ("Descripción", 0.40, "left"),
    ("P. Unit.", 0.14, "center"),
    ("Cant.", 0.19, "center"),
    ("Total", 0.15, "center"),
)


def format_qty(value) -> str:
    """全系统单据统一的数量写法：整数不拖小数（1 而不是 1.0000），
    带小数则去尾零（1.5 / 2.25），最多 4 位。"""
    try:
        d = Decimal(str(value if value is not None else 0))
    except Exception:
        return str(value or "")
    if d == d.to_integral_value():
        return f"{int(d)}"
    text = format(d.normalize(), "f")
    if "." in text:
        text = text.rstrip("0").rstrip(".")
    return text or "0"


_PDF_UNIT_LABELS = {
    "zh": {
        "UNIDAD": "件", "UNIDADES": "件", "UNIT": "件", "UNITS": "件",
        "CAJA": "箱", "CAJAS": "箱", "BOX": "箱", "BOXES": "箱",
        "BULTO": "包", "BULTOS": "包", "PACK": "包", "PACKS": "包",
        "PAQUETE": "包", "PAQUETES": "包", "BUNDLE": "包", "BUNDLES": "包",
        "DOCENA": "打", "DOCENAS": "打", "DOZEN": "打",
        "PAR": "双", "PARES": "双", "PAIR": "双", "PAIRS": "双",
        "KILO": "公斤", "KILOGRAMO": "公斤", "KG": "公斤",
        "LITRO": "升", "LITROS": "升", "L": "升",
        "GRAMO": "克", "GRAMOS": "克", "G": "克",
    },
    "en": {
        "UNIDAD": "Unit", "UNIDADES": "Units",
        "CAJA": "Box", "CAJAS": "Boxes",
        "BULTO": "Pack", "BULTOS": "Packs",
        "PAQUETE": "Pack", "PAQUETES": "Packs",
        "DOCENA": "Dozen", "DOCENAS": "Dozen",
        "PAR": "Pair", "PARES": "Pairs",
        "KILO": "kg", "KILOGRAMO": "kg", "KG": "kg",
        "LITRO": "L", "LITROS": "L", "L": "L",
        "GRAMO": "g", "GRAMOS": "g", "G": "g",
    },
}


def _pdf_unit_label(label, lang: str = "es") -> str:
    text = str(label or "").strip()
    if not text or lang not in _PDF_UNIT_LABELS:
        return text
    key = text.upper()
    for src, dst in (("Á", "A"), ("É", "E"), ("Í", "I"), ("Ó", "O"), ("Ú", "U"), ("Ü", "U")):
        key = key.replace(src, dst)
    return _PDF_UNIT_LABELS[lang].get(key, text)


def _qty_label(item, qty: Decimal, lang: str = "es") -> str:
    """Cant. 单元格：只显示实际销售数量和销售单位，如「1 Bulto」「12 Unidad」。"""
    qty_text = format_qty(qty)
    unit_label = _pdf_unit_label(_field(item, "unit_label", "") or "", lang)
    if unit_label:
        return f"{qty_text} {unit_label}"
    return qty_text


def _item_rows(items, use_tax_col: bool = False, lang: str = "es"):
    rows = []
    product_word = {"zh": "商品", "en": "Product"}.get(lang, "Producto")
    for item in items:
        code = _field(item, "code", "") or ""
        name = (_field(item, "name", "") or "").strip() or f"{product_word} {code}".strip()
        qty = Decimal(str(_field(item, "quantity", 0) or 0))
        price = Decimal(str(_field(item, "price", _field(item, "unit_price", _field(item, "price_usd", 0))) or 0)).quantize(
            Decimal("0.01"), rounding=ROUND_HALF_UP
        )
        # 行合计必须与落库 subtotal 一致（审计批次1 F6）：4 位净单价二次舍入后
        # 再乘数量会差 1–2 分，打印件行项加不出订单总额。
        stored_subtotal = _field(item, "subtotal", _field(item, "subtotal_usd", None))
        if stored_subtotal is None:
            amount = (price * qty).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        else:
            amount = Decimal(str(stored_subtotal or 0)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        rows.append([code, name, money(price), _qty_label(item, qty, lang=lang), money(amount)])
    return rows


def build_order_pdf(
    *,
    pdf_path: str,
    order,
    items: Sequence,
    client_obj=None,
    settings=None,
    vendor_name: Optional[str] = None,
    lang: str = "es",
    include_client_pii: bool = True,
    layout: Optional[dict] = None,
    paper: str = "a4",
    store=None,
) -> None:
    """销售订单 / 收据的 A4 正式单据（支持 es / zh / en）。"""
    import json

    lang = str(lang or "es").strip().lower().split("-")[0]
    if lang not in ("es", "zh", "en"):
        lang = "es"

    def tr(es: str, zh: str, en: str) -> str:
        return {"es": es, "zh": zh, "en": en}[lang]

    blocks = layout_blocks(layout)

    def bopt(block: str, key: str, default):
        """模板选项；layout=None 时返回默认（= 改造前行为）。"""
        if blocks is None:
            return default
        return blocks.get(block, {}).get(key, default)

    company_dict = company_from_settings(settings, store=store)
    rate = float(getattr(order, "bcv_rate", 0) or 0)
    total_usd = float(getattr(order, "total_usd", 0) or 0)
    total_bs = float(getattr(order, "total_bs", 0) or 0)
    # 内部销售单据统一叫 FORMA LIBRE（委内瑞拉对非税控自由格式单据的叫法）；
    # 税控发票是另一条链路（Factura），不在这里。
    doc_title = tr("FORMA LIBRE", "自由格式销售单（FORMA LIBRE）", "FORMA LIBRE")

    client_rif = (
        getattr(client_obj, 'rif_or_cedula', '') or getattr(order, 'client_rif', '') or '-'
        if include_client_pii
        else '***'
    )
    client_addr = (getattr(client_obj, 'address', '') or '-') if include_client_pii else '***'
    client_phone = (getattr(client_obj, 'phone', '') or '-') if include_client_pii else '***'
    client_lines = [
        f"{tr('Código', '代码', 'Code')}: {getattr(client_obj, 'client_code', '') or '-'}",
        f"{tr('Nombre', '名称', 'Name')}: {getattr(order, 'client_name', '') or getattr(client_obj, 'name', '') or tr('Cliente General', '散客', 'General Customer')}",
        f"{tr('RIF', '税号 (RIF)', 'Tax ID (RIF)')}: {client_rif}",
        f"{tr('Dirección', '地址', 'Address')}: {client_addr}",
        f"{tr('Teléfono', '电话', 'Phone')}: {client_phone}",
    ]
    company_lines = [
        f"{tr('RIF', '税号 (RIF)', 'Tax ID (RIF)')}: {company_dict['rif'] or '-'}",
        f"{tr('Dirección', '地址', 'Address')}: {company_dict['address'] or '-'}",
        f"{tr('Vendedor', '销售员', 'Seller')}: {vendor_name or '-'}",
        f"{tr('Tel. vendedor', '销售员电话', 'Seller phone')}: {company_dict['issuer_phone'] or '-'}",
        f"{tr('Tel. empresa', '公司电话', 'Company phone')}: {company_dict['phone'] or '-'}",
    ]

    base_usd = float(getattr(order, "base_amount_usd", 0) or 0)
    tax_usd = float(getattr(order, "tax_amount_usd", 0) or 0)
    igtf_usd = float(getattr(order, "igtf_amount_usd", 0) or 0)
    gross_usd = float(getattr(order, "gross_amount_usd", 0) or 0)
    discount_usd = float(getattr(order, "discount_amount_usd", 0) or 0)
    discount_pct = float(getattr(order, "client_discount_percent", 0) or 0)

    totals = []
    if discount_usd > 0.009 and bopt("totals", "show_discount", True):
        totals.extend([
            (tr("Importe bruto USD", "原总额 USD", "Gross amount USD"), money(gross_usd), False),
            (tr(f"Descuento cliente ({discount_pct:g}%)", f"客户折扣 ({discount_pct:g}%)", f"Customer discount ({discount_pct:g}%)"), f"- {money(discount_usd)}", False),
        ])
    if bopt("totals", "show_subtotal", True):
        totals.extend([
            (tr("Subtotal USD", "小计 USD", "Subtotal USD"), money(base_usd), False),
            (tr("Subtotal Bs", "小计 Bs", "Subtotal Bs"), money(base_usd * rate, "Bs."), False),
        ])
    if bopt("totals", "show_tax", True):
        totals.extend([
            (tr("IVA USD", "增值税 (IVA) USD", "VAT (IVA) USD"), money(tax_usd), False),
            (tr("IVA Bs", "增值税 (IVA) Bs", "VAT (IVA) Bs"), money(tax_usd * rate, "Bs."), False),
        ])
        if igtf_usd > 0:
            totals.append(("IGTF USD", money(igtf_usd), False))
            totals.append(("IGTF Bs", money(igtf_usd * rate, "Bs."), False))
    if bopt("totals", "show_bcv_rate", True):
        totals.append((tr("Tasa BCV", "BCV 汇率", "BCV rate"), f"{rate:,.2f} Bs/USD" if rate else "-", False))

    payments = []
    raw_splits = getattr(order, "payment_splits", None)
    if raw_splits:
        try:
            splits = json.loads(raw_splits) or {}
        except Exception:
            splits = {}
        custom_labels = {}
        raw_custom_labels = getattr(order, "custom_payment_labels", None)
        if raw_custom_labels:
            try:
                parsed_labels = json.loads(raw_custom_labels)
                if isinstance(parsed_labels, dict):
                    custom_labels = parsed_labels
            except Exception:
                custom_labels = {}
        labels = {
            "cashUsd": (tr("Efectivo USD", "美元现金", "Cash USD"), ""),
            "cashBs": (tr("Efectivo Bs", "玻利瓦尔现金", "Cash Bs"), "Bs."),
            "cardPos": (tr("Punto de Venta", "刷卡机", "POS terminal"), "Bs."),
            "biopago": ("Biopago", "Bs."),
            "pagoMovil": (tr("Pago Móvil", "移动支付（Pago Móvil）", "Mobile payment (Pago Móvil)"), "Bs."),
            "transferBs": (tr("Transferencia Bs", "玻利瓦尔转账", "Transfer Bs"), "Bs."),
            "transfer": (tr("Transferencia Bs", "玻利瓦尔转账", "Transfer Bs"), "Bs."),
            "zelle": ("Zelle", ""),
            "usdt": ("USDT", ""),
            "mixto": (tr("Pago Mixto", "混合支付", "Mixed payment"), ""),
        }
        for key, value in splits.items():
            if not value or isinstance(value, bool):
                continue
            try:
                num = float(value)
            except (TypeError, ValueError):
                continue
            if num <= 0:
                continue
            if key in labels:
                label, sym = labels[key]
            elif key.startswith("custom_"):
                label, sym = (custom_labels.get(key) or tr("Otro canal", "其他渠道", "Other channel")), "Bs."
            else:
                label, sym = key, ""
            payments.append((label, money(num, sym)))
    if getattr(order, "payment_reference", None) and bopt("payments", "show_reference", True):
        payments.append((tr("Referencia", "参考号", "Reference"), str(order.payment_reference)))
    if getattr(order, "pago_movil_verified", False) and bopt("payments", "show_reference", True):
        verified_by = getattr(order, "pago_movil_verified_by", None)
        verified_label = tr("Verificado por caja", "钱箱已核验", "Verified at register")
        if verified_by:
            verified_label = f"{verified_label} · {verified_by}"
        payments.append((tr("Verificación", "核验", "Verification"), verified_label))
    if float(getattr(order, "change_usd", 0) or 0) > 0 and bopt("payments", "show_change", True):
        payments.append((tr("Vuelto", "找零", "Change"), money(order.change_usd)))

    columns = (
        (tr("Item", "序号", "Item"), 0.06, "center"),
        (tr("Código", "代码", "Code"), 0.11, "left"),
        (tr("Descripción", "描述", "Description"), 0.37, "left"),
        (tr("P. Unit.", "单价", "Unit Price"), 0.14, "center"),
        (tr("Cant.", "数量", "Qty"), 0.17, "center"),
        (tr("Total", "金额", "Total"), 0.15, "center"),
    )
    numbered_rows = [
        [str(index)] + list(row)
        for index, row in enumerate(_item_rows(items, lang=lang), start=1)
    ]
    created = getattr(order, "created_at", None)
    created_text = created.strftime("%Y/%m/%d %H:%M") if hasattr(created, "strftime") else ve_now()

    meta_lines = [
        f"{tr('Fecha:', '日期：', 'Date:')} {created_text}",
    ]
    order_status = str(getattr(order, "status", "") or "").upper()
    order_items_raw = getattr(order, "items", None) or []
    refunded_usd = sum(float(getattr(it, "refunded_amount_usd", 0) or 0) for it in order_items_raw)
    if order_status == "REFUNDED" and bopt("meta", "show_status", True):
        meta_lines.append(
            tr("Estado: DEVUELTO / ANULADO", "状态：已退货 / 作废", "Status: REFUNDED / VOID")
        )
    elif refunded_usd > 0.009 and bopt("meta", "show_status", True):
        net_after_refund = max(0.0, total_usd - refunded_usd)
        meta_lines.append(
            tr(
                f"Devuelto: {money(refunded_usd)} · Neto: {money(net_after_refund)}",
                f"已退：{money(refunded_usd)} · 实效：{money(net_after_refund)}",
                f"Refunded: {money(refunded_usd)} · Net: {money(net_after_refund)}",
            )
        )

    pay_status = str(getattr(order, "payment_status", "") or "").upper()
    paid_usd = float(getattr(order, "paid_amount_usd", 0) or 0)
    due_date = getattr(order, "due_date", None)
    terms_days = int(getattr(order, "payment_terms_days", 0) or 0)
    delivery_date = getattr(order, "delivery_date", None)
    delivery_addr = getattr(order, "delivery_address", None) if include_client_pii else None
    client_ref = getattr(order, "client_ref", None) if include_client_pii else None

    payment_info = []
    if pay_status:
        pay_label_info = {
            "UNPAID": tr("Pendiente", "未付", "Unpaid"),
            "PARTIAL": tr("Parcial", "部分已付", "Partial"),
            "PAID": tr("Pagado", "已付", "Paid"),
        }.get(pay_status, pay_status)
        payment_info.append((tr("Estado", "状态", "Status"), pay_label_info))
        if terms_days > 0:
            payment_info.append((tr("Condición", "条件", "Terms"), tr(f"Crédito {terms_days} días", f"赊账 {terms_days} 天", f"Credit {terms_days} days")))
        elif pay_status in ("PAID", "PARTIAL"):
            payment_info.append((tr("Condición", "条件", "Terms"), tr("Contado", "现付", "Cash")))
        if paid_usd > 0:
            payment_info.append((tr("Pagado", "已付", "Paid"), money(paid_usd)))
        if pay_status in ("UNPAID", "PARTIAL"):
            payment_info.append((tr("Saldo", "待付", "Balance"), money(max(0.0, total_usd - paid_usd - refunded_usd))))
        if due_date:
            due_text_info = due_date.strftime("%Y-%m-%d") if hasattr(due_date, "strftime") else str(due_date)
            payment_info.append((tr("Vence", "到期", "Due"), due_text_info))
    payment_info.extend(payments)

    if bopt("meta", "show_terms", True) and (
        pay_status in ("UNPAID", "PARTIAL") or due_date or terms_days > 0
    ):
        saldo_usd = max(0.0, total_usd - paid_usd - refunded_usd)
        cond_label = (
            tr(f"Crédito ({terms_days}d)", f"赊账 ({terms_days}天)", f"Credit ({terms_days}d)")
            if terms_days > 0
            else tr("Crédito", "赊账", "Credit")
        )
        pay_label = {
            "UNPAID": tr("Pendiente", "未付", "Unpaid"),
            "PARTIAL": tr("Parcial", "部分已付", "Partial"),
            "PAID": tr("Pagado", "已付", "Paid"),
        }.get(pay_status, pay_status or "-")
        meta_lines.append(
            f"{tr('Condición:', '账期：', 'Terms:')} {cond_label} · {pay_label}"
        )
        meta_lines.append(
            f"{tr('Pagado:', '已付：', 'Paid:')} {money(paid_usd)} · {tr('Saldo:', '待付：', 'Balance:')} {money(saldo_usd)}"
        )
        if due_date and bopt("meta", "show_due_date", True):
            due_text = due_date.strftime("%Y-%m-%d") if hasattr(due_date, "strftime") else str(due_date)
            meta_lines.append(f"{tr('Vence:', '到期日：', 'Due:')} {due_text}")
    if bopt("meta", "show_delivery", True):
        if client_ref:
            meta_lines.append(f"{tr('OC Cliente:', '客户单号：', 'Customer PO:')} {client_ref}")
        if delivery_date:
            del_text = delivery_date.strftime("%Y-%m-%d") if hasattr(delivery_date, "strftime") else str(delivery_date)
            meta_lines.append(f"{tr('Entrega:', '送货日期：', 'Delivery:')} {del_text}")
        if delivery_addr:
            meta_lines.append(f"{tr('Dir. entrega:', '送货地址：', 'Ship to:')} {delivery_addr}")

    doc_notes = None
    if order_status == "REFUNDED":
        doc_notes = (
            tr("AVISO", "提示", "NOTICE"),
            [tr(
                "Este documento corresponde a una venta DEVUELTA / ANULADA.",
                "本单据对应的销售订单已退货 / 作废，请勿重复对账收款。",
                "This document corresponds to a REFUNDED / VOID sale.",
            )],
        )
    elif refunded_usd > 0.009:
        doc_notes = (
            tr("AVISO DE DEVOLUCIÓN", "部分退款说明", "REFUND NOTICE"),
            [tr(
                f"Devolución parcial registrada por {money(refunded_usd)}. Saldo efectivo: {money(max(0.0, total_usd - refunded_usd))}.",
                f"本单已发生部分退货 {money(refunded_usd)}，实际有效金额：{money(max(0.0, total_usd - refunded_usd))}。",
                f"Partial refund recorded for {money(refunded_usd)}. Effective total: {money(max(0.0, total_usd - refunded_usd))}.",
            )],
        )

    build_a4_document(
        pdf_path=pdf_path,
        title=doc_title,
        doc_no=f"{tr('Nro:', '单号：', 'No.:')} {getattr(order, 'order_no', '-')}",
        meta_lines=meta_lines,
        company=company_dict,
        left_title=tr("EMPRESA", "公司", "COMPANY"),
        left_lines=company_lines,
        right_title=tr("CLIENTE", "客户", "CUSTOMER"),
        right_lines=client_lines,
        columns=columns,
        rows=numbered_rows,
        totals=totals,
        currency_totals=(
            (tr("TOTAL USD:", "总计 USD：", "TOTAL USD:"), money(total_usd)),
            (tr("TOTAL BS:", "总计 Bs：", "TOTAL BS:"), money(total_bs, "Bs.")),
        ),
        notes=doc_notes,
        payment_lines=payment_info or None,
        signatures=(
            [tr("Recibido por", "收货人", "Received by"), tr("Entregado por", "发货人", "Delivered by")]
            if blocks is not None and "signatures" in blocks
            else None
        ),
        footer_note="",
        show_page_numbers=False,
        pin_currency_totals=True,
        pin_totals_every_page=True,
        pinned_payments=payments or None,
        payments_title=tr("PAGOS", "付款明细", "PAYMENTS"),
        rows_per_page=25,
        title_color="#c00000",
        compact_rows=True,
        page_border=True,
        layout=layout,
        paper=paper,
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
    layout: Optional[dict] = None,
    paper: str = "a4",
) -> None:
    """采购订单 A4。show_costs=False 时生成收货联：只显示数量，不显示价格与总额。"""
    blocks = layout_blocks(layout)

    def bopt(block: str, key: str, default):
        if blocks is None:
            return default
        return blocks.get(block, {}).get(key, default)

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
    ]
    if bopt("meta", "show_status", True):
        meta.append(f"Estado: {status_label}")
    if bopt("meta", "show_delivery", True):
        meta.append(f"Entrega estimada: {expected.strftime('%Y/%m/%d') if hasattr(expected, 'strftime') else '-'}")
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
                (_field(item, "name", "") or "").strip() or f"Producto {_field(item, 'code', '') or ''}".strip(),
                _field(item, "code", "") or "",
                f"{float(_field(item, 'quantity', 0) or 0):g}",
                money(_field(item, "price", _field(item, "unit_price", 0)) or 0),
                money(
                    float(_field(item, "price", _field(item, "unit_price", 0)) or 0)
                    * float(_field(item, "quantity", 0) or 0)
                ),
            ]
            for index, item in enumerate(items)
        ]
        totals = []
        if bopt("totals", "show_subtotal", True):
            totals.append(("Base USD", money(base_usd), False))
        if bopt("totals", "show_tax", True):
            totals.extend([
                ("IVA USD", money(iva_usd), False),
                ("IGTF USD", money(igtf_usd), False),
            ])
        totals.append(("TOTAL USD", money(total_usd), True))
        if bopt("totals", "dual_currency", True):
            totals.append(("Total Bs", money(total_bs, "Bs.") if use_rate else "-", False))
        if bopt("totals", "show_bcv_rate", True):
            totals.append(("Tasa aplicada", f"{use_rate:,.2f} Bs/USD" if use_rate else "No registrada", False))
        title = "ORDEN DE COMPRA"
    else:
        received_map = {}
        try:
            for received in json.loads(getattr(po, "received_items_json", None) or "[]"):
                key = (
                    (received.get("code") or "").strip().upper(),
                    (received.get("brand") or "GENERAL").strip().upper() or "GENERAL",
                )
                received_map[key] = received_map.get(key, 0) + float(received.get("received_quantity") or 0)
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
                (_field(item, "code", "") or "").strip().upper(),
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
                (_field(item, "name", "") or "").strip() or f"Producto {_field(item, 'code', '') or ''}".strip(),
                _field(item, "code", "") or "",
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

    if bopt("meta", "show_terms", True):
        if terms <= 0:
            totals.append(("Condición", "Contado", False))
        else:
            totals.append(("Condición", f"Crédito {terms} días", False))
    if due is not None and bopt("meta", "show_due_date", True):
        totals.append(("Vence", due.strftime("%Y/%m/%d"), False))
    payment_info = []
    if bopt("meta", "show_terms", True):
        payment_info.append(("Condición", "Contado" if terms <= 0 else f"Crédito {terms} días"))
    if due is not None and bopt("meta", "show_due_date", True):
        payment_info.append(("Vence", due.strftime("%Y/%m/%d")))
    supplier_invoice_no = str(getattr(po, "supplier_invoice_no", "") or "").strip()
    if supplier_invoice_no:
        payment_info.append(("Factura proveedor", supplier_invoice_no))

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
        payment_lines=payment_info or None,
        signatures=_report_signatures(layout, ["Firma quien entrega", "Firma / Sello receptor"]),
        footer_note="Documento de control interno",
        layout=layout,
        paper=paper,
    )


def _report_signatures(layout, defaults):
    blocks = layout_blocks(layout)
    if blocks is None or "signatures" not in blocks:
        return list(defaults)
    opts = blocks.get("signatures") or {}
    keys = ("first_label", "second_label", "third_label")
    return [
        str(opts.get(key) or "").strip() or default
        for key, default in zip(keys, defaults)
    ]


SHIFT_CLOSE_COLUMNS = (
    ("Canal", 0.34, "left"),
    ("Sistema", 0.22, "right"),
    ("Real", 0.22, "right"),
    ("Diferencia", 0.22, "right"),
)


def _report_block_opts(layout, block_type: str):
    """report 家族（Acta Z / Acta diaria）读取某区块的模板选项；未启用/无模板返回 None。"""
    blocks = layout_blocks(layout)
    if blocks is None or block_type not in blocks:
        return None
    return blocks.get(block_type) or {}


def _report_filter_lines(lines, opts, rules):
    """rules: [(opts_key, prefixes)]；opts 为 None 时保持原样。"""
    if opts is None:
        return list(lines)
    out = []
    for line in lines:
        low = str(line or "").strip().lower()
        if any(not bool(opts.get(key, True)) and low.startswith(prefix) for key, prefixes in rules for prefix in prefixes):
            continue
        out.append(line)
    return out


def build_shift_close_pdf(
    *,
    pdf_path: str,
    record,
    settings=None,
    company_name: Optional[str] = None,
    operator_label: str = "Operador",
    movements=None,
    layout: Optional[dict] = None,
) -> None:
    """Cierre de caja (Acta Z) A4：各渠道系统 vs 实盘、差额、备注与签字。

    close_reason=TRASPASO（坏机接管/强制关班）时改为「Cierre parcial」截账报告：
    只列系统 X 快照，不出现 arqueo 的实盘/差额栏位，同一抽屉最终只在新班清点一次。
    """
    company_dict = company_from_settings(settings)
    rate = float(getattr(record, "bcv_rate_snapshot", 0) or 0)
    is_takeover = (getattr(record, "close_reason", "") or "") == "TRASPASO"

    channels = [
        ("Efectivo USD", "", record.system_cash_usd, record.actual_cash_usd),
        ("Efectivo Bs", "Bs ", record.system_cash_bs, record.actual_cash_bs),
        ("Pago Móvil", "Bs ", record.system_pago_movil, record.actual_pago_movil),
        ("Card POS", "Bs ", record.system_card_pos, record.actual_card_pos),
        ("Biopago", "Bs ", record.system_biopago, record.actual_biopago),
        ("Transferencia", "Bs ", record.system_transfer_bs, record.actual_transfer_bs),
        ("Zelle", "", record.system_zelle, record.actual_zelle),
        ("USDT", "", record.system_usdt, record.actual_usdt),
    ]

    rows = []
    total_diff_usd = 0.0
    for label, unit, system, actual in channels:
        system = float(system or 0)
        actual = float(actual or 0)
        if is_takeover:
            if abs(system) >= 0.005:
                rows.append([label, f"{unit}{system:,.2f}"])
            continue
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
    totals_opts = _report_block_opts(layout, "totals")
    totals_spec = [
        ("bcv_rate", "Tasa BCV", f"{rate:,.2f}", False),
        ("revenue", "Ventas del día (USD)", f"{float(getattr(record, 'total_revenue_usd', 0) or 0):,.2f}", True),
        ("opening_float", "Fondo inicial", f"{opening_usd:,.2f} / Bs {opening_bs:,.2f}", False),
    ]
    if not is_takeover:
        totals_spec.append(
            ("difference", "Diferencia total (USD equiv.)", f"{total_diff_usd:+,.2f}", True)
        )
    totals = [
        (label, value, strong)
        for key, label, value, strong in totals_spec
        if totals_opts is None or bool(totals_opts.get(f"show_{key}", True))
    ]

    meta_opts = _report_block_opts(layout, "meta")
    meta_spec = [
        ("opening", f"Apertura: {getattr(record, 'opened_at', None) or '-'}"),
        ("closing", f"Cierre: {getattr(record, 'closed_at', '-')}"),
        ("operator", f"Operador: {getattr(record, 'operator', '-')} / Cerró: {getattr(record, 'closed_by', '') or '-'}"),
        (
            "internal_note",
            "Documento interno — corte parcial por traspaso de equipo (sin arqueo)"
            if is_takeover
            else "Documento interno — arqueo de caja (Cierre Z)",
        ),
    ]
    meta_lines = [
        text for key, text in meta_spec
        if meta_opts is None or bool(meta_opts.get(f"show_{key}", True))
    ]
    parties_opts = _report_block_opts(layout, "parties")
    right_lines = _report_filter_lines(
        [
            f"Base imponible: {float(getattr(record, 'total_base_amount_usd', 0) or 0):,.2f}",
            f"IVA: {float(getattr(record, 'total_iva_amount_usd', 0) or 0):,.2f}",
            f"IGTF: {float(getattr(record, 'total_igtf_amount_usd', 0) or 0):,.2f}",
        ],
        parties_opts,
        [
            ("show_fiscal_base", ("base imponible",)),
            ("show_fiscal_iva", ("iva:",)),
            ("show_fiscal_igtf", ("igtf:",)),
        ],
    )

    signatures = _report_signatures(
        layout,
        ["Entregó", "Recibió", "Autorizó"] if is_takeover else ["Contado por", "Revisado por", "Aprobado por"],
    )
    partial_columns = (("Canal", 0.55, "left"), ("Sistema (cierre parcial)", 0.45, "right"))

    build_a4_document(
        pdf_path=pdf_path,
        title="CIERRE PARCIAL DE CAJA (TRASPASO)" if is_takeover else "ACTA DE CIERRE DE CAJA",
        doc_no=f"Nro: Z-{getattr(record, 'id', '-')}",
        meta_lines=meta_lines,
        company=company_dict,
        left_title="EMPRESA",
        left_lines=[
            f"RIF: {company_dict['rif'] or '-'}",
            f"Dirección: {company_dict['address'] or '-'}",
            f"Teléfono: {company_dict['phone'] or '-'}",
            f"Despachado por: {operator_label}",
        ],
        right_title="RESUMEN FISCAL",
        right_lines=right_lines,
        columns=partial_columns if is_takeover else SHIFT_CLOSE_COLUMNS,
        rows=rows,
        totals=totals,
        notes=(
            "OBSERVACIONES",
            [
                f"Fondo inicial: {opening_usd:,.2f} + Bs {opening_bs:,.2f}",
                *[
                    f"{m.movement_type} {float(m.amount):,.2f} {m.currency}"
                    + (f" · {m.reference}" if getattr(m, "reference", "") else "")
                    for m in (movements or [])[:8]
                ],
                f"Autorizado por: {getattr(record, 'authorized_by', '') or '-'}",
                (
                    f"Motivo del traspaso: {getattr(record, 'difference_reason', '') or '-'}"
                    if is_takeover
                    else f"Motivo de diferencia: {getattr(record, 'difference_reason', '') or '-'}"
                ),
                f"Notas: {getattr(record, 'notes', '') or 'Sin notas'}",
                (
                    "Corte parcial: este documento no incluye arqueo; el conteo final se realiza en el turno que recibe la caja."
                    if is_takeover
                    else "Los montos en Bs se comparan contra el sistema a la tasa de cierre indicada."
                ),
            ],
        ),
        signatures=signatures,
        footer_note="Documento de control interno",
        layout=layout,
    )


CASH_CLOSE_SUMMARY_COLUMNS = (
    ("Canal", 0.60, "left"),
    ("Esperado", 0.40, "right"),
)


def build_cash_close_summary_pdf(
    *,
    pdf_path: str,
    record,
    summary: dict,
    scope_summary: Optional[Sequence[dict]] = None,
    settings=None,
    operator_label: str = "Operador",
) -> None:
    """Cierre de caja: resumen imprimible aun con el turno abierto.

    No es el acta de cierre (esa lleva arqueo real y firmas); es el "total"
    que el cajero necesita imprimir/entregar antes o durante el cierre.
    """
    company_dict = company_from_settings(settings)
    totals = summary.get("summary", {}) or {}
    channels = summary.get("expected_cash_drawer", {}) or {}
    rate = float(summary.get("bcv_rate") or 0)

    channel_rows = [
        ("Efectivo USD", "", channels.get("cashUsd")),
        ("Efectivo Bs", "Bs ", channels.get("cashBs")),
        ("Pago Móvil", "Bs ", channels.get("pagoMovil")),
        ("Card POS", "Bs ", channels.get("cardPos")),
        ("Biopago", "Bs ", channels.get("biopago")),
        ("Transferencia", "Bs ", channels.get("transfer")),
        ("Zelle", "", channels.get("zelle")),
        ("USDT", "", channels.get("usdt")),
    ]
    rows = [
        [label, f"{unit}{float(value or 0):,.2f}"]
        for label, unit, value in channel_rows
    ]

    net_sales = float(totals.get("total_net_sales_usd", 0) or 0)
    refunds = float(totals.get("total_refund_usd", 0) or 0)
    collected = float(totals.get("total_repaid_usd", 0) or 0)
    totals_rows = [
        ("Ventas netas (USD)", f"{net_sales:,.2f}", True),
        ("Devoluciones (USD)", f"{refunds:,.2f}", False),
        ("Cobros de crédito (USD)", f"{collected:,.2f}", False),
        ("Base imponible (USD)", f"{float(totals.get('total_sales_usd', 0) or 0) - float(totals.get('total_iva_usd', 0) or 0) - float(totals.get('total_igtf_usd', 0) or 0):,.2f}", False),
        ("IVA (USD)", f"{float(totals.get('total_iva_usd', 0) or 0):,.2f}", False),
        ("IGTF (USD)", f"{float(totals.get('total_igtf_usd', 0) or 0):,.2f}", False),
        ("Tickets", str(int(totals.get("ticket_count", 0) or 0)), False),
        ("Tasa BCV", f"{rate:,.2f}", False),
    ]

    scope_lines = []
    for row in scope_summary or []:
        scope_lines.append(
            f"{row.get('label', row.get('key', ''))}: "
            f"{float(row.get('net_sales_usd', 0) or 0):,.2f} "
            f"({int(row.get('tickets', 0) or 0)} fact.)"
        )

    build_a4_document(
        pdf_path=pdf_path,
        title="RESUMEN DE CAJA",
        doc_no=f"Nro: R-{getattr(record, 'id', '-')}",
        meta_lines=[
            f"Apertura: {getattr(record, 'opened_at', None) or '-'}",
            f"Estado: {getattr(record, 'status', '-')}",
            f"Operador: {getattr(record, 'operator', '-')}",
            "Documento interno — totales de caja",
        ],
        company=company_dict,
        left_title="EMPRESA",
        left_lines=[
            f"RIF: {company_dict['rif'] or '-'}",
            f"Dirección: {company_dict['address'] or '-'}",
            f"Teléfono: {company_dict['phone'] or '-'}",
            f"Despachado por: {operator_label}",
        ],
        right_title="TOTALES",
        right_lines=[
            f"Ventas netas: {net_sales:,.2f}",
            f"Devoluciones: {refunds:,.2f}",
            f"Tickets: {int(totals.get('ticket_count', 0) or 0)}",
            f"Tasa BCV: {rate:,.2f}",
        ],
        columns=CASH_CLOSE_SUMMARY_COLUMNS,
        rows=rows,
        totals=totals_rows,
        notes=("SUBTOTALES POR MÓDULO", scope_lines or ["Sin movimientos"]),
        signatures=["Contado por", "Revisado por"],
        footer_note="Resumen de caja",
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
    layout: Optional[dict] = None,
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
                f"{system:,.2f}",
                f"{actual:,.2f}",
                f"{diff:+,.2f}" if abs(diff) >= 0.005 else "0.00",
            ]
        )

    signatures = _report_signatures(layout, ["Contado por", "Revisado por", "Aprobado por"])

    meta_opts = _report_block_opts(layout, "meta")
    meta_spec = [
        ("operation_date", f"Fecha de operación: {date}"),
        ("issued_at", f"Emitido: {ve_now()}"),
        ("closed_shifts", f"Turnos cerrados: {totals.get('closed_shift_count', len(table_rows))}"),
        ("internal_note", "Documento interno — resumen consolidado de caja"),
    ]
    meta_lines = [
        text for key, text in meta_spec
        if meta_opts is None or bool(meta_opts.get(f"show_{key}", True))
    ]
    parties_opts = _report_block_opts(layout, "parties")
    right_lines = _report_filter_lines(
        [
            f"Ventas del día: {float(totals.get('total_revenue_usd', 0) or 0):,.2f}",
            f"Base imponible: {float(totals.get('total_base_amount_usd', 0) or 0):,.2f}",
            f"IVA: {float(totals.get('total_iva_amount_usd', 0) or 0):,.2f}",
            f"IGTF: {float(totals.get('total_igtf_amount_usd', 0) or 0):,.2f}",
        ],
        parties_opts,
        [
            ("show_daily_sales", ("ventas del día",)),
            ("show_fiscal_base", ("base imponible",)),
            ("show_fiscal_iva", ("iva:",)),
            ("show_fiscal_igtf", ("igtf:",)),
        ],
    )
    totals_opts = _report_block_opts(layout, "totals")
    totals_spec = [
        ("shifts", "Turnos consolidados", str(totals.get("closed_shift_count", len(table_rows))), False),
        ("system_total", "Sistema total (USD equiv.)", f"{float(totals.get('system_total_usd', 0) or 0):,.2f}", False),
        ("real_total", "Real total (USD equiv.)", f"{float(totals.get('actual_total_usd', 0) or 0):,.2f}", False),
        ("difference", "Diferencia total (USD equiv.)", f"{float(totals.get('difference_usd', 0) or 0):+,.2f}", True),
    ]
    filtered_totals = [
        (label, value, strong)
        for key, label, value, strong in totals_spec
        if totals_opts is None or bool(totals_opts.get(f"show_{key}", True))
    ]

    build_a4_document(
        pdf_path=pdf_path,
        title="ACTA DE CIERRE DIARIO",
        doc_no=f"Nro: D-{date.replace('-', '')}",
        meta_lines=meta_lines,
        company=company_dict,
        left_title="EMPRESA",
        left_lines=[
            f"RIF: {company_dict['rif'] or '-'}",
            f"Dirección: {company_dict['address'] or '-'}",
            f"Teléfono: {company_dict['phone'] or '-'}",
            f"Elaborado por: {generated_by or '-'}",
        ],
        right_title="RESUMEN DEL DÍA",
        right_lines=right_lines,
        columns=DAILY_CLOSE_COLUMNS,
        rows=table_rows,
        totals=filtered_totals,
        notes=(
            "OBSERVACIONES",
            [
                "Cada turno conserva su propia acta Z, operador y autorización de diferencia.",
                "Este documento solo consolida turnos del día; no redistribuye efectivo entre cajas.",
                "Los montos en Bs se convierten a USD usando la tasa snapshot de cada turno.",
            ],
        ),
        signatures=signatures,
        footer_note="Documento de control interno",
        layout=layout,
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

# VE_LEGAL 期间：工资以 VES 为法定基数，Cestaticket/外币奖金另列 USD 净额；
# Anticipo 单列，避免和法定扣款混在一起被误读。
PAYROLL_COLUMNS_VE = (
    ("Empleado", 0.17, "left"),
    ("Base Bs", 0.10, "right"),
    ("Bono Bs", 0.08, "right"),
    ("Ded. Bs", 0.09, "right"),
    ("Anticipo", 0.11, "right"),
    ("Neto Bs", 0.11, "right"),
    ("Neto USD", 0.10, "right"),
    ("Costo Bs", 0.13, "right"),
    ("Pago", 0.11, "center"),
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
    is_ve = (getattr(period, "calculation_mode", "") or "").upper() == "VE_LEGAL"
    bcv_rate = float(getattr(period, "bcv_rate", 0) or 0)
    rows = []
    total_usd = 0.0
    total_ves = 0.0
    total_cost_usd = 0.0
    total_cost_ves = 0.0
    total_advance_ves = 0.0
    total_advance_usd = 0.0
    paid_count = 0

    for item in items:
        payment_status = (getattr(item, "payment_status", "UNPAID") or "UNPAID").upper()
        if payment_status == "PAID":
            paid_count += 1

        if is_ve:
            net_ves = float(getattr(item, "net_ves", 0) or 0)
            net_usd = float(getattr(item, "net_usd", 0) or 0)
            advance_ves = float(getattr(item, "advance_deduction_ves", 0) or 0)
            advance_usd = float(getattr(item, "advance_deduction_usd", 0) or 0)
            employer_cost = float(getattr(item, "employer_cost_ves", 0) or getattr(item, "total_cost", 0) or 0)
            total_ves += net_ves
            total_usd += net_usd
            total_cost_ves += employer_cost
            total_advance_ves += advance_ves
            total_advance_usd += advance_usd
            if bcv_rate > 0:
                total_cost_usd += employer_cost / bcv_rate
            advance_label = []
            if advance_ves > 0:
                advance_label.append(f"Bs {advance_ves:,.2f}")
            if advance_usd > 0:
                advance_label.append(f"{advance_usd:,.2f}")
            rows.append(
                [
                    getattr(item, "employee_name", None)
                    or getattr(item, "staff_full_name", None)
                    or getattr(item, "employee_code", None)
                    or getattr(item, "staff_username", "-"),
                    f"Bs {float(getattr(item, 'base_salary', 0) or 0):,.2f}",
                    f"Bs {float(getattr(item, 'bonus', 0) or 0):,.2f}",
                    f"Bs {float(getattr(item, 'deductions', 0) or 0):,.2f}",
                    " / ".join(advance_label) or "—",
                    f"Bs {net_ves:,.2f}",
                    f"{net_usd:,.2f}" if net_usd > 0 else "—",
                    f"Bs {employer_cost:,.2f}",
                    "PAGADO" if payment_status == "PAID" else ("PARCIAL" if payment_status == "PARTIAL" else "PENDIENTE"),
                ]
            )
            continue

        currency = (getattr(item, "currency", "USD") or "USD").upper()
        symbol = "Bs " if currency == "VES" else ""
        net = float(getattr(item, "net_salary", 0) or 0)
        employer = float(getattr(item, "employer_contributions", 0) or 0)
        total_cost = float(getattr(item, "total_cost", 0) or (net + float(getattr(item, "deductions", 0) or 0) + employer))
        if currency == "VES":
            total_ves += net
            total_cost_ves += total_cost
        else:
            total_usd += net
            total_cost_usd += total_cost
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
        ("Total neto USD", f"{total_usd:,.2f}", True),
        ("Total neto Bs", f"Bs {total_ves:,.2f}", False),
        ("Costo total USD", f"{total_cost_usd:,.2f}", True),
        ("Costo total Bs", f"Bs {total_cost_ves:,.2f}", False),
        ("Empleados", str(len(rows)), False),
        ("Pagados", f"{paid_count}/{len(rows)}", False),
    ]
    if is_ve:
        totals.insert(2, ("Anticipos Bs", f"Bs {total_advance_ves:,.2f}", False))
        totals.insert(3, ("Anticipos USD", f"{total_advance_usd:,.2f}", True))

    meta_lines = [
        f"Período: {getattr(period, 'period_start', '-')} → {getattr(period, 'period_end', '-')}",
        f"Estado: {getattr(period, 'status', 'DRAFT')}",
    ]
    if is_ve:
        meta_lines.append(
            f"Modo: VE_LEGAL · Tasa BCV: {bcv_rate:,.4f}" if bcv_rate > 0 else "Modo: VE_LEGAL · Tasa BCV: no informada"
        )
    meta_lines += [
        f"Aprobado por: {getattr(period, 'approved_by', None) or '-'}",
        f"Emitido: {ve_now()} · Operador: {operator_label}",
    ]

    ve_notes = []
    if is_ve:
        ve_notes = [
            "LOTTT: bases normal/integral congeladas al crear el período; no se recalculan al editar.",
            f"Anticipos descontados: Bs {total_advance_ves:,.2f} · USD {total_advance_usd:,.2f} (no afectan IVSS/RPE/FAOV).",
            "Esta versión no calcula ISLR; LOPCYMAT se incluye solo si la tasa está configurada. Confirmar con el contador local antes de presentar.",
        ]

    build_a4_document(
        pdf_path=pdf_path,
        title="NÓMINA",
        doc_no=f"Nro: NOM-{getattr(period, 'id', '-')}",
        meta_lines=meta_lines,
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
            f"Total neto USD: {total_usd:,.2f}",
            f"Costo total USD: {total_cost_usd:,.2f}",
        ],
        columns=PAYROLL_COLUMNS_VE if is_ve else PAYROLL_COLUMNS,
        rows=rows,
        totals=totals,
        notes=(
            "OBSERVACIONES",
            [
                f"Nota del período: {getattr(period, 'note', '') or 'Sin notas'}",
                f"Estado del costo: {getattr(period, 'cost_status', 'NONE')} · Costo empresa incluido en Finanzas.",
                *ve_notes,
            ],
        ),
        signatures=["Preparado por", "Revisado por", "Recibido por"],
        footer_note="Documento de control interno",
    )


def build_payroll_slip_pdf(
    *,
    pdf_path: str,
    period,
    item,
    components=None,
    settings=None,
    operator_label: str = "Operador",
    layout: Optional[dict] = None,
) -> None:
    """A4 工资条：同一页上下两份，中间裁切线；上份给员工，下份给公司。"""
    company = company_from_settings(settings)
    is_ve = (getattr(period, "calculation_mode", "") or "").upper() == "VE_LEGAL"
    bcv_rate = float(getattr(period, "bcv_rate", 0) or 0)
    components = list(components or [])

    # 模板（layout）只影响区块开关/文本；layout=None 保持改造前版式。
    _blocks = layout_blocks(layout)
    _header_opts = (_blocks or {}).get("header") if _blocks is not None else None
    slip_title = str((_header_opts or {}).get("title_text") or "").strip() or "RECIBO DE PAGO"
    show_company = True if _blocks is None or _header_opts is None else bool(_header_opts.get("show_company", True))
    show_address = True if _blocks is None or _header_opts is None else bool(_header_opts.get("show_address", True))
    show_phone = True if _blocks is None or _header_opts is None else bool(_header_opts.get("show_phone", True))
    show_doc_no = True if _blocks is None or _header_opts is None else bool(_header_opts.get("show_doc_no", True))
    show_items = _blocks is None or "items" in _blocks
    _items_opts = (_blocks or {}).get("items") if _blocks is not None and "items" in _blocks else None
    show_employer = True if _items_opts is None else bool(_items_opts.get("show_employer_contributions", True))
    show_asig_bs = True if _items_opts is None else bool(_items_opts.get("show_asig_bs", True))
    show_asig_usd = True if _items_opts is None else bool(_items_opts.get("show_asig_usd", True))
    show_ded_bs = True if _items_opts is None else bool(_items_opts.get("show_ded_bs", True))
    show_ded_usd = True if _items_opts is None else bool(_items_opts.get("show_ded_usd", True))
    if _items_opts is not None and _items_opts.get("columns"):
        show_asig_bs = column_visible(_items_opts, "asig_bs")
        show_asig_usd = column_visible(_items_opts, "asig_usd")
        show_ded_bs = column_visible(_items_opts, "ded_bs")
        show_ded_usd = column_visible(_items_opts, "ded_usd")
    show_totals = _blocks is None or "totals" in _blocks
    _totals_opts = (_blocks or {}).get("totals") if _blocks is not None and "totals" in _blocks else None
    show_payment_status = True if _totals_opts is None else bool(_totals_opts.get("show_payment_status", True))
    emphasize_net = True if _totals_opts is None else bool(_totals_opts.get("emphasize_net", True))
    show_signatures = _blocks is None or "signatures" in _blocks
    _sig_opts = (_blocks or {}).get("signatures") if _blocks is not None and "signatures" in _blocks else None
    sig_left_label = str((_sig_opts or {}).get("left_label") or "").strip() or "Firma del trabajador"
    sig_right_label = str((_sig_opts or {}).get("right_label") or "").strip() or "Firma / sello de la empresa"
    show_footer = _blocks is None or "footer" in _blocks
    tpl_footer_text = ""
    if _blocks is not None and "footer" in _blocks:
        tpl_footer_text = str((_blocks.get("footer") or {}).get("text") or "").strip()

    entries = []
    total_income_ves = total_income_usd = 0.0
    total_deduct_ves = total_deduct_usd = 0.0
    seen_earning = seen_deduction = False
    for component in components:
        kind = (getattr(component, "kind", "") or "").upper()
        if kind == "EMPLOYER_CONTRIBUTION":
            continue
        amount_ves = float(getattr(component, "amount_ves", 0) or 0)
        amount_usd = float(getattr(component, "amount_usd", 0) or 0)
        if abs(amount_ves) < 0.005 and abs(amount_usd) < 0.005:
            continue
        name = getattr(component, "name", "") or getattr(component, "code", "") or "Concepto"
        if kind == "EARNING":
            seen_earning = True
            if (getattr(component, "currency", "VES") or "VES").upper() == "USD":
                entries.append((name, "", _slip_amount(amount_usd, ""), "", ""))
                total_income_usd += amount_usd
            else:
                entries.append((name, _slip_amount(amount_ves, "Bs"), "", "", ""))
                total_income_ves += amount_ves
        elif "DEDUCTION" in kind:
            seen_deduction = True
            if (getattr(component, "currency", "VES") or "VES").upper() == "USD":
                entries.append((name, "", "", "", _slip_amount(amount_usd, "")))
                total_deduct_usd += amount_usd
            else:
                entries.append((name, "", "", _slip_amount(amount_ves, "Bs"), ""))
                total_deduct_ves += amount_ves

    if not seen_earning:
        base = float(getattr(item, "base_salary", 0) or 0)
        bonus = float(getattr(item, "bonus", 0) or 0)
        currency = (getattr(item, "currency", "USD") or "USD").upper()
        if is_ve:
            if base:
                entries.insert(0, ("Sueldo base", _slip_amount(base, "Bs"), "", "", ""))
                total_income_ves += base
            if bonus:
                entries.insert(1, ("Bono", _slip_amount(bonus, "Bs"), "", "", ""))
                total_income_ves += bonus
            net_usd = float(getattr(item, "net_usd", 0) or 0)
            if net_usd:
                entries.append(("Asignación USD", "", _slip_amount(net_usd, ""), "", ""))
                total_income_usd += net_usd
        else:
            symbol = "" if currency == "USD" else "Bs"
            if base:
                entries.insert(0, ("Sueldo base", _slip_amount(base, symbol), "", "", ""))
                if currency == "USD":
                    total_income_usd += base
                else:
                    total_income_ves += base
            if bonus:
                row = ("Bono", _slip_amount(bonus, symbol), "", "", "") if currency == "VES" else ("Bono", "", _slip_amount(bonus, symbol), "", "")
                entries.insert(1, row)
                if currency == "USD":
                    total_income_usd += bonus
                else:
                    total_income_ves += bonus

    if not seen_deduction:
        deductions = float(getattr(item, "deductions", 0) or 0)
        manual = float(getattr(item, "manual_deductions", 0) or 0)
        advance_ves = float(getattr(item, "advance_deduction_ves", 0) or 0)
        advance_usd = float(getattr(item, "advance_deduction_usd", 0) or 0)
        if deductions:
            entries.append(("Deducciones legales", "", "", _slip_amount(deductions, "Bs"), ""))
            total_deduct_ves += deductions
        if manual:
            entries.append(("Otras deducciones", "", "", _slip_amount(manual, "Bs"), ""))
            total_deduct_ves += manual
        if advance_ves:
            entries.append(("Anticipo", "", "", _slip_amount(advance_ves, "Bs"), ""))
            total_deduct_ves += advance_ves
        if advance_usd:
            entries.append(("Anticipo USD", "", "", "", _slip_amount(advance_usd, "")))
            total_deduct_usd += advance_usd

    if is_ve:
        net_ves = float(getattr(item, "net_ves", 0) or 0)
        net_usd = float(getattr(item, "net_usd", 0) or 0)
    else:
        currency = (getattr(item, "currency", "USD") or "USD").upper()
        net = float(getattr(item, "net_salary", 0) or 0)
        net_ves, net_usd = (net, 0.0) if currency == "VES" else (0.0, net)

    if not entries:
        entries = [("Sin conceptos registrados", "", "", "", "")]

    employer = float(getattr(item, "employer_contributions", 0) or 0)
    payment_status = (getattr(item, "payment_status", "UNPAID") or "UNPAID").upper()
    status_label = {"PAID": "PAGADO", "PARTIAL": "PARCIAL"}.get(payment_status, "PENDIENTE")
    method = (getattr(item, "payment_method", "") or "").upper()
    method_label = {
        "TRANSFER": "TRANSFERENCIA",
        "CASH_USD": "EFECTIVO USD",
        "CASH_BS": "EFECTIVO BS",
        "PAGO_MOVIL": "PAGO MÓVIL",
        "CARD": "PUNTO DE VENTA",
        "ZELLE": "ZELLE",
        "USDT": "USDT",
    }.get(method, method or "—")
    worker = (
        getattr(item, "employee_name", None)
        or getattr(item, "staff_full_name", None)
        or getattr(item, "employee_code", None)
        or getattr(item, "staff_username", "-")
    )
    worker_code = getattr(item, "employee_code", None) or getattr(item, "staff_username", "-")
    period_label = f"{getattr(period, 'period_start', '-')} → {getattr(period, 'period_end', '-')}"
    doc_no = f"REC-{getattr(period, 'id', '-')}-{getattr(item, 'id', '-')}"
    is_landscape = layout_orientation(layout) == ORIENTATION_LANDSCAPE
    page_w, page_h = (A4[1], A4[0]) if is_landscape else A4

    c = _canvas.Canvas(pdf_path, pagesize=(page_w, page_h))
    c.setTitle(f"Recibo de pago {worker} {period_label}")
    c.setAuthor(company.get("name") or "")
    c.setSubject("Recibo de pago A4 — original y copia")
    c.setFont(FONT_FAMILY, 7)

    def draw_copy(base_y: float, top: float, copy_label: str, rows, full_page: bool):
        left = 10 * mm
        content_w = page_w - 20 * mm
        code_label_x = left + (content_w - 66 * mm if is_landscape else 124 * mm)
        code_value_x = left + (content_w - 47 * mm if is_landscape else 143 * mm)
        worker_name_w = max(40 * mm, code_label_x - left - 24 * mm) if is_landscape else 95 * mm
        worker_code_w = max(20 * mm, content_w - (code_value_x - left) - 2 * mm) if is_landscape else 35 * mm
        company_name = company.get("name") or ""
        if show_company:
            c.setFont(f"{FONT_FAMILY}-Bold", 12)
            c.setFillColor(INK)
            c.drawString(left, top - 7 * mm, _slip_fit(c, company_name, f"{FONT_FAMILY}-Bold", 12, 105 * mm))
            c.setFont(FONT_FAMILY, 7)
            c.setFillColor(INK_SOFT)
            rif = f"RIF: {company.get('rif') or '-'}"
            c.drawString(left, top - 12 * mm, _slip_fit(c, rif, FONT_FAMILY, 7, 110 * mm))
            address = (company.get("address") or "") if show_address else ""
            phone = (company.get("phone") or "") if show_phone else ""
            addr_w = 120 * mm if is_landscape else 62 * mm
            phone_right = left + (content_w - 75 * mm if is_landscape else 115 * mm)
            phone_w = 70 * mm if is_landscape else 52 * mm
            if address and phone:
                c.drawString(left, top - 16 * mm, _slip_fit(c, address, FONT_FAMILY, 6.5, addr_w))
                c.drawRightString(phone_right, top - 16 * mm, _slip_fit(c, f"Tel: {phone}", FONT_FAMILY, 6.5, phone_w))
            elif address:
                c.drawString(left, top - 16 * mm, _slip_fit(c, address, FONT_FAMILY, 6.5, addr_w))
            elif phone:
                c.drawString(left, top - 16 * mm, _slip_fit(c, f"Tel: {phone}", FONT_FAMILY, 6.5, addr_w))

        c.setFont(f"{FONT_FAMILY}-Bold", 13)
        c.setFillColor(INK)
        c.drawRightString(left + content_w, top - 7 * mm, _slip_fit(c, slip_title, f"{FONT_FAMILY}-Bold", 13, 95 * mm))
        c.setFont(FONT_FAMILY, 7)
        c.setFillColor(INK_SOFT)
        if show_doc_no:
            c.drawRightString(left + content_w, top - 12 * mm, doc_no)
        c.setFont(f"{FONT_FAMILY}-Bold", 7.5)
        c.setFillColor(MUTED)
        c.drawRightString(left + content_w, top - 16 * mm, copy_label)

        c.setStrokeColor(LINE)
        c.setLineWidth(0.6)
        c.line(left, top - 19 * mm, left + content_w, top - 19 * mm)

        c.setFillColor(INK)
        c.setFont(f"{FONT_FAMILY}-Bold", 8)
        c.drawString(left, top - 25 * mm, "Trabajador:")
        c.setFont(FONT_FAMILY, 8)
        c.drawString(left + 22 * mm, top - 25 * mm, _slip_fit(c, worker, FONT_FAMILY, 8, worker_name_w))
        c.setFont(f"{FONT_FAMILY}-Bold", 8)
        c.drawString(code_label_x, top - 25 * mm, "Código:")
        c.setFont(FONT_FAMILY, 8)
        c.drawString(code_value_x, top - 25 * mm, _slip_fit(c, worker_code, FONT_FAMILY, 8, worker_code_w))

        c.setFont(f"{FONT_FAMILY}-Bold", 8)
        c.drawString(left, top - 30 * mm, "Período:")
        c.setFont(FONT_FAMILY, 8)
        c.drawString(left + 22 * mm, top - 30 * mm, period_label)
        c.setFont(f"{FONT_FAMILY}-Bold", 8)
        c.drawString(code_label_x, top - 30 * mm, "Emisión:")
        c.setFont(FONT_FAMILY, 8)
        c.drawRightString(left + content_w, top - 30 * mm, ve_now())

        if show_items:
            table_top = top - 34 * mm
            base_cols = [
                ("concept", "Concepto", 75, "left"),
                ("asig_bs", "Asig. Bs", 30, "right"),
                ("asig_usd", "Asig. USD", 25, "right"),
                ("ded_bs", "Ded. Bs", 30, "right"),
                ("ded_usd", "Ded. USD", 26, "right"),
            ]
            _order = column_order(_items_opts)
            _base_total = sum(col[2] for col in base_cols) or 1
            _resolved = []
            for _idx, (_key, _label, _bw, _align) in enumerate(base_cols):
                if not column_visible(_items_opts, _key):
                    continue
                _entry = column_entry(_items_opts, _key)
                _weight = _entry.get("width") if isinstance(_entry, dict) else 0
                if not (isinstance(_weight, int) and _weight > 0):
                    _weight = _bw * 100.0 / _base_total
                _custom_label = column_custom_label(_items_opts, _key)
                _entry_align = str(_entry.get("align") or "auto") if isinstance(_entry, dict) else "auto"
                _col_align = _entry_align if _entry_align in ("left", "center", "right") else _align
                _resolved.append((_idx, _key, _custom_label or _label, _col_align, float(_weight)))
            if _order:
                _resolved.sort(key=lambda it: (_order.get(it[1], 10_000), it[0]))
            _weight_total = sum(it[4] for it in _resolved) or 1.0
            active_cols = [(it[1], it[2], it[3]) for it in _resolved]
            col_widths = [content_w * it[4] / _weight_total for it in _resolved]
            header_h = 5.5 * mm
            row_limit = 7.2 * mm
            if isinstance(_items_opts, dict):
                try:
                    _hh = float(_items_opts.get("header_height_mm") or 0)
                except (TypeError, ValueError):
                    _hh = 0.0
                if _hh > 0:
                    header_h = min(_hh * mm, 10 * mm)
                try:
                    _rh = float(_items_opts.get("row_height_mm") or 0)
                except (TypeError, ValueError):
                    _rh = 0.0
                if _rh > 0:
                    row_limit = min(_rh * mm, 12 * mm)
            available = table_top - header_h - (base_y + 59 * mm)
            row_h = max(1.5 * mm, min(row_limit, available / max(len(rows), 1)))
            text_size = 7.2 if row_h >= 4.2 * mm else 6.8 if row_h >= 3.4 * mm else 6.2 if row_h >= 2.8 * mm else 5.6
            text_pad = min(1.35 * mm, row_h * 0.4)
            c.setFillColor(HEAD_BG)
            c.rect(left, table_top - header_h, content_w, header_h, stroke=0, fill=1)
            c.setStrokeColor(LINE)
            c.setLineWidth(0.4)
            c.rect(left, table_top - header_h, content_w, header_h, stroke=1, fill=0)
            c.setFont(f"{FONT_FAMILY}-Bold", 6.5)
            c.setFillColor(INK)
            cx = left
            for (_key, label, align), cw in zip(active_cols, col_widths):
                label_text = _slip_fit(c, label, f"{FONT_FAMILY}-Bold", 6.5, max(cw - 3 * mm, 4 * mm))
                if align == "right":
                    c.drawRightString(cx + cw - 1.5 * mm, table_top - 3.8 * mm, label_text)
                elif align == "center":
                    c.drawCentredString(cx + cw / 2, table_top - 3.8 * mm, label_text)
                else:
                    c.drawString(cx + 1.5 * mm, table_top - 3.8 * mm, label_text)
                cx += cw

            y = table_top - header_h
            c.setFont(FONT_FAMILY, text_size)
            for idx, (concept, asig_bs, asig_usd, ded_bs, ded_usd) in enumerate(rows):
                c.setStrokeColor(LINE)
                c.setLineWidth(0.3)
                c.line(left, y - row_h, left + content_w, y - row_h)
                if idx % 2 == 1:
                    c.setFillColor(ZEBRA)
                    c.rect(left, y - row_h, content_w, row_h, stroke=0, fill=1)
                c.setFillColor(INK_SOFT)
                value_map = {
                    "concept": concept,
                    "asig_bs": asig_bs,
                    "asig_usd": asig_usd,
                    "ded_bs": ded_bs,
                    "ded_usd": ded_usd,
                }
                cx = left
                for (key, _, align), cw in zip(active_cols, col_widths):
                    value = value_map.get(key, "")
                    if value:
                        _val_text = _slip_fit(c, value, FONT_FAMILY, text_size, max(cw - 3 * mm, 4 * mm))
                        if align == "right":
                            c.drawRightString(cx + cw - 1.5 * mm, y - row_h + text_pad, _val_text)
                        elif align == "center":
                            c.drawCentredString(cx + cw / 2, y - row_h + text_pad, _val_text)
                        else:
                            c.drawString(cx + 1.5 * mm, y - row_h + text_pad, _val_text)
                    cx += cw
                y -= row_h

            c.setStrokeColor(LINE)
            c.setLineWidth(0.4)
            c.line(left, y, left + content_w, y)


        if show_totals:
            total_y = base_y + 53 * mm
            c.setFont(FONT_FAMILY, 7.5)
            c.setFillColor(INK_SOFT)
            bs_lines = []
            if show_asig_bs:
                bs_lines.append(f"Total asignaciones Bs: {total_income_ves:,.2f}")
            if show_ded_bs:
                bs_lines.append(f"Total deducciones Bs: {total_deduct_ves:,.2f}")
            second_col_x = left + (max(95 * mm, content_w - 95 * mm) if is_landscape else 95 * mm)
            for idx, line in enumerate(bs_lines[:2]):
                c.drawString(second_col_x if idx == 1 else left, total_y, line)
            usd_lines = []
            if show_asig_usd:
                usd_lines.append(f"Total asignaciones USD: {total_income_usd:,.2f}")
            if show_ded_usd:
                usd_lines.append(f"Total deducciones USD: {total_deduct_usd:,.2f}")
            if usd_lines and (total_income_usd or total_deduct_usd):
                for idx, line in enumerate(usd_lines[:2]):
                    c.drawString(second_col_x if idx == 1 else left, total_y - 4.5 * mm, line)

            if emphasize_net:
                c.setFillColor(HEAD_BG)
                c.rect(left, base_y + 38 * mm, content_w, 10.5 * mm, stroke=0, fill=1)
                c.setStrokeColor(LINE)
                c.rect(left, base_y + 38 * mm, content_w, 10.5 * mm, stroke=1, fill=0)
            else:
                c.setStrokeColor(LINE)
                c.setLineWidth(0.4)
                c.line(left, base_y + 47.5 * mm, left + content_w, base_y + 47.5 * mm)
                c.line(left, base_y + 39.5 * mm, left + content_w, base_y + 39.5 * mm)
            c.setFont(f"{FONT_FAMILY}-Bold", 8)
            c.setFillColor(INK)
            c.drawString(left + 2 * mm, base_y + 43.8 * mm, "NETO A PAGAR")
            net_text = []
            if net_ves > 0:
                net_text.append(f"Bs {net_ves:,.2f}")
            if net_usd > 0:
                net_text.append(f"{net_usd:,.2f}")
            c.setFont(f"{FONT_FAMILY}-Bold", 12 if emphasize_net else 10)
            c.drawRightString(left + content_w - 2 * mm, base_y + 42.8 * mm, " · ".join(net_text) or "Bs 0,00")

        c.setFont(FONT_FAMILY, 7)
        c.setFillColor(INK_SOFT)
        if show_employer:
            employer_text = f"Aportes patronales (informativo): Bs {employer:,.2f} · no se descuentan del neto"
            c.drawString(left, base_y + 33 * mm, _slip_fit(c, employer_text, FONT_FAMILY, 7, content_w))
        if show_payment_status:
            status_text = f"Estado del pago: {status_label} · Forma: {method_label}"
            reference = getattr(item, "payment_reference", None)
            if reference:
                status_text += f" · Ref: {reference}"
            c.drawString(left, base_y + 28 * mm, _slip_fit(c, status_text, FONT_FAMILY, 7, content_w))

        if show_signatures:
            if is_landscape:
                sig_left_start = left + 8 * mm
                sig_left_end = left + content_w * 0.40
                sig_right_start = left + content_w * 0.59
                sig_right_end = left + content_w - 8 * mm
                sig_left_cx = (sig_left_start + sig_left_end) / 2
                sig_right_cx = (sig_right_start + sig_right_end) / 2
            else:
                sig_left_start = left + 8 * mm
                sig_left_end = left + 76 * mm
                sig_right_start = left + 112 * mm
                sig_right_end = left + content_w - 8 * mm
                sig_left_cx = left + 42 * mm
                sig_right_cx = left + 137 * mm
            c.setStrokeColor(INK_SOFT)
            c.setLineWidth(0.5)
            c.line(sig_left_start, base_y + 26 * mm, sig_left_end, base_y + 26 * mm)
            c.line(sig_right_start, base_y + 26 * mm, sig_right_end, base_y + 26 * mm)
            c.setFont(FONT_FAMILY, 6.5)
            c.setFillColor(MUTED)
            c.drawCentredString(sig_left_cx, base_y + 22.5 * mm, sig_left_label)
            c.drawCentredString(sig_right_cx, base_y + 22.5 * mm, sig_right_label)

        if is_ve:
            note = (
                "Base legal congelada al crear el período. Esta versión no calcula ISLR; "
                "LOPCYMAT se incluye solo si la tasa está configurada. "
                "Confirmar con el contador antes de presentar."
            )
        else:
            note = "Documento de control interno."
        if tpl_footer_text:
            note = tpl_footer_text
        if show_footer:
            c.setFont(FONT_FAMILY, 6)
            c.setFillColor(MUTED)
            c.drawString(left, base_y + 15 * mm, _slip_fit(c, note, FONT_FAMILY, 6, content_w))
            c.drawString(left, base_y + 11.5 * mm, f"Operador: {operator_label} · Tasa BCV: {bcv_rate:,.4f}" if bcv_rate > 0 else f"Operador: {operator_label}")

    if is_landscape:
        # 横向 A4 版心更宽：原件、副本各占一页，按整页宽度排版。
        for copy_label in ("COPIA — EMPRESA", "ORIGINAL — TRABAJADOR"):
            draw_copy(0, 200 * mm, copy_label, entries, True)
            c.showPage()
    elif len(entries) <= 14:
        draw_copy(0, 143 * mm, "COPIA — EMPRESA", entries, False)
        c.setStrokeColor(LINE)
        c.setDash(3, 3)
        c.setLineWidth(0.6)
        c.line(8 * mm, page_h / 2, page_w - 8 * mm, page_h / 2)
        c.setDash()
        c.setFont(f"{FONT_FAMILY}-Bold", 6)
        c.setFillColor(MUTED)
        c.drawCentredString(page_w / 2, page_h / 2 + 1.8 * mm, "LÍNEA DE CORTE")
        draw_copy(page_h / 2, page_h / 2 + 143 * mm, "ORIGINAL — TRABAJADOR", entries, False)
        c.showPage()
    else:
        # 组件过多时不再截断：原件、副本各占一页，仍为同一份 A4 工资条。
        for copy_label in ("ORIGINAL — TRABAJADOR", "COPIA — EMPRESA"):
            draw_copy(0, 285 * mm, copy_label, entries, True)
            c.setFont(FONT_FAMILY, 6)
            c.setFillColor(MUTED)
            c.drawString(10 * mm, 292 * mm, f"{copy_label} · Conceptos: {len(entries)}")
            c.showPage()
    c.save()
    apply_pdf_copies(pdf_path, layout)


def build_payroll_slip_80mm_pdf(
    *,
    pdf_path: str,
    period,
    item,
    components=None,
    settings=None,
    operator_label: str = "Operador",
) -> None:
    """80mm 热敏工资条：单份、窄版、金额逐项不截断；不是 A4 的缩放版。"""
    company = company_from_settings(settings)
    is_ve = (getattr(period, "calculation_mode", "") or "").upper() == "VE_LEGAL"
    bcv_rate = float(getattr(period, "bcv_rate", 0) or 0)
    components = list(components or [])

    entries = []
    for component in components:
        kind = (getattr(component, "kind", "") or "").upper()
        if kind == "EMPLOYER_CONTRIBUTION":
            continue
        amount_ves = float(getattr(component, "amount_ves", 0) or 0)
        amount_usd = float(getattr(component, "amount_usd", 0) or 0)
        if abs(amount_ves) < 0.005 and abs(amount_usd) < 0.005:
            continue
        entries.append(
            {
                "kind": kind,
                "code": (getattr(component, "code", "") or "").upper(),
                "name": getattr(component, "name", "") or getattr(component, "code", "") or "Concepto",
                "amount_ves": amount_ves,
                "amount_usd": amount_usd,
                "currency": (getattr(component, "currency", "VES") or "VES").upper(),
            }
        )

    if not any(row["kind"] == "EARNING" for row in entries):
        base = float(getattr(item, "base_salary", 0) or 0)
        bonus = float(getattr(item, "bonus", 0) or 0)
        if base:
            entries.append({"kind": "EARNING", "name": "Sueldo base", "amount_ves": base, "amount_usd": 0.0, "currency": "VES"})
        if bonus:
            entries.append({"kind": "EARNING", "name": "Bono", "amount_ves": bonus, "amount_usd": 0.0, "currency": "VES"})
    if not any("DEDUCTION" in row["kind"] for row in entries):
        deductions = float(getattr(item, "deductions", 0) or 0)
        manual = float(getattr(item, "manual_deductions", 0) or 0)
        if deductions:
            entries.append({"kind": "DEDUCTION", "name": "Deducciones legales", "amount_ves": deductions, "amount_usd": 0.0, "currency": "VES"})
        if manual:
            entries.append({"kind": "DEDUCTION", "name": "Otras deducciones", "amount_ves": manual, "amount_usd": 0.0, "currency": "VES"})
    advance_ves = float(getattr(item, "advance_deduction_ves", 0) or 0)
    advance_usd = float(getattr(item, "advance_deduction_usd", 0) or 0)
    has_advance_component = any("ANTICIPO" in row.get("code", "") or "ADVANCE" in row.get("code", "") for row in entries)
    if advance_ves and not has_advance_component:
        entries.append({"kind": "DEDUCTION", "code": "ANTICIPO", "name": "Anticipo", "amount_ves": advance_ves, "amount_usd": 0.0, "currency": "VES"})
    if advance_usd and not has_advance_component:
        entries.append({"kind": "DEDUCTION", "code": "ANTICIPO_USD", "name": "Anticipo USD", "amount_ves": 0.0, "amount_usd": advance_usd, "currency": "USD"})
    if not entries:
        entries = [{"kind": "EARNING", "name": "Sin conceptos registrados", "amount_ves": 0.0, "amount_usd": 0.0, "currency": "VES"}]

    line_h = 4.5 * mm
    page_h = max(150 * mm, 74 * mm + len(entries) * line_h + 44 * mm)
    page_w = 80 * mm
    c = _canvas.Canvas(pdf_path, pagesize=(page_w, page_h))
    c.setTitle(f"Recibo 80mm {getattr(item, 'employee_code', '-')} {getattr(period, 'period_start', '-')}")
    c.setAuthor(company.get("name") or "")

    left = 4 * mm
    right = page_w - 4 * mm
    width = right - left
    y = page_h - 6 * mm

    def text(value, *, size=6.5, bold=False, right_align=False, gap=4.2 * mm, color=INK):
        nonlocal y
        c.setFont(f"{FONT_FAMILY}-Bold" if bold else FONT_FAMILY, size)
        c.setFillColor(color)
        if right_align:
            c.drawRightString(right, y, _slip_fit(c, str(value), f"{FONT_FAMILY}-Bold" if bold else FONT_FAMILY, size, width))
        else:
            c.drawString(left, y, _slip_fit(c, str(value), f"{FONT_FAMILY}-Bold" if bold else FONT_FAMILY, size, width))
        y -= gap

    def rule(gap=3.0 * mm):
        nonlocal y
        c.setStrokeColor(LINE)
        c.setLineWidth(0.4)
        c.line(left, y, right, y)
        y -= gap

    company_name = company.get("name") or ""
    for line in _slip_wrap(c, company_name, f"{FONT_FAMILY}-Bold", 8.5, width, max_lines=2):
        text(line, size=8.5, bold=True, gap=4.8 * mm)
    text(f"RIF: {company.get('rif') or '-'}", size=6, color=INK_SOFT, gap=4.6 * mm)
    text("RECIBO DE PAGO", size=10, bold=True, right_align=True, gap=4.6 * mm)
    text(f"REC-{getattr(period, 'id', '-')}-{getattr(item, 'id', '-')}", size=6, right_align=True, color=MUTED, gap=4.6 * mm)
    text("ORIGINAL — TRABAJADOR", size=6, bold=True, color=MUTED, gap=4.4 * mm)
    rule()

    worker = (
        getattr(item, "employee_name", None)
        or getattr(item, "staff_full_name", None)
        or getattr(item, "employee_code", None)
        or getattr(item, "staff_username", "-")
    )
    code = getattr(item, "employee_code", None) or getattr(item, "staff_username", "-")
    text("TRABAJADOR", size=6, bold=True, color=MUTED, gap=4.2 * mm)
    text(worker, size=8, bold=True, gap=4.8 * mm)
    text(f"{code} · {getattr(period, 'period_start', '-')} → {getattr(period, 'period_end', '-')}", size=6, color=INK_SOFT, gap=4.6 * mm)
    rule()

    earnings = [row for row in entries if row["kind"] == "EARNING"]
    deductions = [row for row in entries if "DEDUCTION" in row["kind"]]
    total_income_ves = sum(row["amount_ves"] for row in earnings if row["currency"] == "VES")
    total_income_usd = sum(row["amount_usd"] for row in earnings if row["currency"] == "USD")
    total_deduct_ves = sum(row["amount_ves"] for row in deductions if row["currency"] == "VES")
    total_deduct_usd = sum(row["amount_usd"] for row in deductions if row["currency"] == "USD")

    def section(title, rows, sign=""):
        nonlocal y
        text(title, size=6.5, bold=True, gap=4.0 * mm)
        for row in rows:
            amount = row["amount_usd"] if row["currency"] == "USD" else row["amount_ves"]
            if abs(amount) < 0.005:
                continue
            symbol = "$" if row["currency"] == "USD" else "Bs"
            c.setFont(FONT_FAMILY, 6.3)
            c.setFillColor(INK)
            c.drawString(left, y, _slip_fit(c, row["name"], FONT_FAMILY, 6.3, width - 22 * mm))
            c.drawRightString(right, y, f"{sign}{symbol} {amount:,.2f}")
            y -= line_h

    section("ASIGNACIONES", earnings)
    total_income = " · ".join(
        part for part in (
            f"Bs {total_income_ves:,.2f}" if total_income_ves else "",
            f"$ {total_income_usd:,.2f}" if total_income_usd else "",
        ) if part
    ) or "Bs 0.00"
    text(f"Total asignaciones: {total_income}", size=6.5, bold=True, gap=4.8 * mm)
    rule(gap=2.6 * mm)

    section("DEDUCCIONES", deductions, sign="-")
    total_deduct = " · ".join(
        part for part in (
            f"Bs {total_deduct_ves:,.2f}" if total_deduct_ves else "",
            f"$ {total_deduct_usd:,.2f}" if total_deduct_usd else "",
        ) if part
    ) or "Bs 0.00"
    text(f"Total deducciones: {total_deduct}", size=6.5, bold=True, gap=5.2 * mm)
    rule(gap=2.6 * mm)

    net_ves = float(getattr(item, "net_ves", 0) or 0) if is_ve else (float(getattr(item, "net_salary", 0) or 0) if (getattr(item, "currency", "USD") or "USD").upper() == "VES" else 0.0)
    net_usd = float(getattr(item, "net_usd", 0) or 0) if is_ve else (float(getattr(item, "net_salary", 0) or 0) if (getattr(item, "currency", "USD") or "USD").upper() == "USD" else 0.0)
    text("NETO A PAGAR", size=7, bold=True, color=MUTED, gap=4.2 * mm)
    text(f"Bs {net_ves:,.2f}", size=11, bold=True, gap=6.0 * mm)
    if net_usd:
        text(f"$ {net_usd:,.2f}", size=10, bold=True, gap=5.8 * mm)

    employer = float(getattr(item, "employer_contributions", 0) or 0)
    if employer:
        text(f"Aportes patronales: Bs {employer:,.2f}", size=6, color=INK_SOFT, gap=4.4 * mm)
    payment_status = (getattr(item, "payment_status", "UNPAID") or "UNPAID").upper()
    status_label = {"PAID": "PAGADO", "PARTIAL": "PARCIAL"}.get(payment_status, "PENDIENTE")
    method = (getattr(item, "payment_method", "") or "").upper()
    method_label = {
        "TRANSFER": "TRANSFERENCIA",
        "CASH_USD": "EFECTIVO USD",
        "CASH_BS": "EFECTIVO BS",
        "PAGO_MOVIL": "PAGO MÓVIL",
        "CARD": "PUNTO DE VENTA",
        "ZELLE": "ZELLE",
        "USDT": "USDT",
    }.get(method, method or "—")
    text(f"Estado: {status_label} · Forma: {method_label}", size=6, color=INK_SOFT, gap=4.4 * mm)
    rule(gap=4.0 * mm)
    c.setFont(FONT_FAMILY, 6)
    c.setFillColor(MUTED)
    c.drawString(left, y, "Firma del trabajador")
    y -= 7 * mm

    note = (
        "Base legal congelada. No calcula ISLR; LOPCYMAT solo si la tasa está configurada. "
        "Confirmar con el contador antes de presentar."
    )
    c.setFont(FONT_FAMILY, 5.4)
    c.setFillColor(MUTED)
    for line in _slip_wrap(c, note, FONT_FAMILY, 5.4, width, max_lines=3):
        c.drawString(left, y, line)
        y -= 3.4 * mm
    c.drawString(
        left,
        y,
        f"Operador: {operator_label}" + (f" · BCV: {bcv_rate:,.4f}" if bcv_rate > 0 else ""),
    )
    c.save()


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
            amount(row["usd"], ""),
            amount(row["bs"], "Bs "),
        ]
        for row in flow.get("rows", [])
    ]
    totals_data = flow.get("totals", {})
    totals = [
        ("Tasa BCV", f"{float(flow.get('rate', 0) or 0):,.2f}", False),
        ("Ventas", f"{float(totals_data.get('sales_usd', 0) or 0):,.2f}", True),
        ("Cobros", f"{float(totals_data.get('payments_usd', 0) or 0):,.2f}", False),
        ("Gastos", f"{float(totals_data.get('expenses_usd', 0) or 0):,.2f}", False),
        ("Devoluciones", f"{float(totals_data.get('refunds_usd', 0) or 0):,.2f}", False),
        ("Entradas de caja", f"{float(totals_data.get('cash_in_usd', 0) or 0):,.2f}", False),
        ("Salidas de caja", f"{float(totals_data.get('cash_out_usd', 0) or 0):,.2f}", False),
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
            f"Fondo inicial: {float(getattr(record, 'opening_float_usd', 0) or 0):,.2f}",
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
        footer_note="Documento de control interno",
        rows_per_page=26,
    )
