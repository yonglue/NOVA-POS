"""Control Interno：Mayor 批发订单 A4 预印纸套打 PDF。

纸张：COMERCIAL 88BQTO, C.A. 预印 ``Control Interno`` A4 单页纸。
本模块**只绘制可变打印数据**，抬头、红色预印编号、底部印刷厂信息、日期格、
编号区间等预印内容一律不绘制，坐标与定稿效果图保持一致，保证套打位置不变。

版式约束：
- 每页最多 18 行商品；
- 超过 18 行自动分页，客户资料/表头逐页重复，合计只打印在最后一页；
- 全部金额、客户资料来自订单与客户档案真实数据；
- 单张纸没有复写联，因此一份订单只生成一份（不复制多份）。
"""

from __future__ import annotations

import math
from datetime import datetime
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path
from typing import Optional, Sequence
from zoneinfo import ZoneInfo

from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfgen import canvas as _canvas

from app.services.print_templates import (
    column_custom_label,
    column_entry,
    column_order,
    column_visible,
    layout_blocks,
)
from app.services.quotation_pdf import FONT_FAMILY, register_fonts

register_fonts()

VE_TZ = ZoneInfo("America/Caracas")

PAGE_W, PAGE_H = A4
DESIGN_W, DESIGN_H = 794.0, 1123.0
SX = PAGE_W / DESIGN_W
SY = PAGE_H / DESIGN_H

MAX_ROWS_PER_PAGE = 18

# 预印纸底图（按客户实际 Carta 预印纸实测位置校准）：仅用于屏幕预览，实际打印默认不加载。
# 底图已擦除固定公司抬头，预览时按系统设置动态重绘公司名称 / RIF / 地址。
PREPRINT_IMAGE_PATH = Path(__file__).parent / "assets" / "control_interno_preprint.png"

PREPRINT_HEADER_CENTER_X = 255.0
PREPRINT_HEADER_RULE_Y = 85.0
PREPRINT_HEADER_RULE_X0 = 53.0
PREPRINT_HEADER_RULE_X1 = 458.0
DEFAULT_PREPRINT_COMPANY_NAME = "COMERCIAL 88BQTO, C.A."
DEFAULT_PREPRINT_RIF = "J-41054164-4"
DEFAULT_PREPRINT_ADDRESS = (
    "Cr. 21 entre Calles 28 y 29 Local Nro. 1 Zona Centro\n"
    "Barquisimeto Edo. Lara. Zona Postal 3001"
)

INK = (17 / 255, 17 / 255, 17 / 255)
INK_SOFT = (34 / 255, 34 / 255, 34 / 255)
LINE = (51 / 255, 51 / 255, 51 / 255)

REGULAR = FONT_FAMILY
BOLD = f"{FONT_FAMILY}-Bold"

# 定稿版式坐标（均按 794×1123 设计画布、左上角为原点）。
ORDER_NO_RIGHT = 766.0
ORDER_NO_TOP = 81.0
ORDER_NO_FONT = 16.5
ORDER_NO_LINE_H = 18.975

ORDER_DATE_RIGHT = 766.0
ORDER_DATE_TOP = 99.0
ORDER_DATE_FONT = 12.0
ORDER_DATE_LINE_H = 14.16

SELLER_RIGHT = 766.0
SELLER_TOP = 112.5
SELLER_FONT = 10.5
SELLER_LABEL_FONT = 8.5
SELLER_GAP = 5.0

INFO_X = 28.0
INFO_VALUE_X = 98.0
INFO_FIRST_TOP = 126.0
INFO_FIELD_STEP = 19.104
INFO_VALUE_FONT = 11.8
INFO_VALUE_LINE_H = 15.104
INFO_LABEL_FONT = 9.8

TABLE_LEFT = 26.0
TABLE_RIGHT = 768.0
TABLE_TOP = 210.38
HEADER_H = 32.03
ROW_H = 32.0
COL_WIDTHS = (50.0, 356.0, 34.0, 50.0, 60.0, 40.0, 68.0, 84.0)
COL_X = []
_acc = TABLE_LEFT
for _w in COL_WIDTHS:
    COL_X.append(_acc)
    _acc += _w
COL_X.append(_acc)


# (key, 默认表头, 默认宽度, 默认对齐, 默认字体加粗, 是否两行表头)
_INTERNO_COLUMN_DEFS = (
    ("code", "CÓDIGO", 50.0, "left", True, False),
    ("desc", "DESCRIPCIÓN", 356.0, "left", True, False),
    ("qty", "CANT.", 34.0, "right", False, False),
    ("unit", "UNIDAD", 50.0, "center", False, False),
    ("unit_price", "REF. c/IVA", 60.0, "center", False, False),
    ("iva", "IVA %", 40.0, "right", False, False),
    ("total_ref", "TOTAL REF. c/IVA", 68.0, "right", True, True),
    ("total_bs", "TOTAL BS c/IVA", 84.0, "right", True, True),
)
_INTERNO_SHOW_FLAGS = {
    "code": "show_code",
    "unit_price": "show_unit_price",
    "iva": "show_iva",
    "total_ref": "show_total_ref",
    "total_bs": "show_total_bs",
}
_INTERNO_TABLE_W = TABLE_RIGHT - TABLE_LEFT
_INTERNO_BASE_TOTAL = sum(c[2] for c in _INTERNO_COLUMN_DEFS) or 1.0


def _build_interno_columns(opts) -> list[dict]:
    """解析预印单列配置；旧模板（无 columns）保持原固定坐标。"""
    has_config = isinstance(opts, dict) and isinstance(opts.get("columns"), list) and len(opts.get("columns") or []) > 0
    if not has_config:
        plan = []
        for idx, (key, label, width, align, bold, two_line) in enumerate(_INTERNO_COLUMN_DEFS):
            visible = True
            flag = _INTERNO_SHOW_FLAGS.get(key)
            if isinstance(opts, dict) and flag:
                visible = bool(opts.get(flag, True))
            plan.append({
                "key": key,
                "label": label,
                "custom_label": "",
                "align": align,
                "bold": bold,
                "two_line": two_line,
                "visible": visible,
                "x0": COL_X[idx],
                "x1": COL_X[idx + 1],
            })
        return plan

    order = column_order(opts)
    resolved = []
    for idx, (key, label, base_width, align, bold, two_line) in enumerate(_INTERNO_COLUMN_DEFS):
        if not column_visible(opts, key):
            continue
        entry = column_entry(opts, key)
        custom_w = entry.get("width") if isinstance(entry, dict) else 0
        weight = float(custom_w) if isinstance(custom_w, int) and custom_w > 0 else base_width * 100.0 / _INTERNO_BASE_TOTAL
        entry_align = str(entry.get("align") or "auto") if isinstance(entry, dict) else "auto"
        col_align = entry_align if entry_align in ("left", "center", "right") else align
        custom_label = column_custom_label(opts, key)
        resolved.append((idx, key, label, custom_label, col_align, bold, two_line, weight))
    if order:
        resolved.sort(key=lambda it: (order.get(it[1], 10_000), it[0]))
    total_weight = sum(it[7] for it in resolved) or 1.0
    plan = []
    cursor = TABLE_LEFT
    for _, key, label, custom_label, col_align, bold, two_line, weight in resolved:
        width = _INTERNO_TABLE_W * weight / total_weight
        plan.append({
            "key": key,
            "label": label,
            "custom_label": custom_label,
            "align": col_align,
            "bold": bold,
            "two_line": two_line,
            "visible": True,
            "x0": cursor,
            "x1": cursor + width,
        })
        cursor += width
    return plan
HEADER_FONT = 9.8
HEADER_LINE_H = 11.27
TABLE_FONT = 12.0
FONT_SCALE_MAP = {"small": 0.88, "normal": 1.0, "large": 1.16}

# 客户预印纸实测为 Carta（216×279mm），打印机按 A4 PDF 1:1 出纸：
# 预印红字「COPIA · Sin derecho a Crédito Fiscal」约在 design y=968-981，
# 预印底栏框从 y≈988 开始。套打的可变内容整体上移 75px，最低墨迹停在
# y≈940（约 247mm），在红字上方留出约 7mm 安全间距。
BOTTOM_BLOCK_LIFT = 75.0

NOTES_X = 28.0
NOTES_RIGHT = 428.0
# 客户要求：在 OBSERVACIONES 上方只打印含 IVA 的 Total USD 数字（不带标签、不带 USD）。
NOTES_TOTAL_BASELINE = 873.0
NOTES_TOTAL_FONT = 16.0
NOTES_TITLE_TOP = 964.81 - BOTTOM_BLOCK_LIFT
NOTES_TITLE_LINE_H = 16.2
NOTES_TITLE_FONT = 10.8
NOTES_TITLE_LINE_Y = 985.0 - BOTTOM_BLOCK_LIFT
NOTES_LINE2_Y = 1015.0 - BOTTOM_BLOCK_LIFT

TOTALS_LEFT = 460.0
TOTALS_RIGHT = 766.0
TOTALS_TOP = 896.67 - BOTTOM_BLOCK_LIFT
TOTALS_ROWS = (
    # (top, height, label_font, value_font)
    (896.67 - BOTTOM_BLOCK_LIFT, 21.11, 12.6, 12.6),
    (917.78 - BOTTOM_BLOCK_LIFT, 21.61, 12.6, 12.6),
    (939.39 - BOTTOM_BLOCK_LIFT, 26.50, 14.8, 15.0),
    (965.89 - BOTTOM_BLOCK_LIFT, 21.61, 12.6, 12.6),
    (987.50 - BOTTOM_BLOCK_LIFT, 27.50, 14.8, 15.0),
)
TOTALS_RULE_YS = (939.39 - BOTTOM_BLOCK_LIFT, 987.50 - BOTTOM_BLOCK_LIFT)


def _x(px: float) -> float:
    return px * SX


def _y(px_from_top: float) -> float:
    return PAGE_H - px_from_top * SY


def _fs(px: float) -> float:
    return px * SX


def _line_baseline(top_px: float, line_h_px: float, font_px: float) -> float:
    return top_px + line_h_px / 2.0 + font_px * 0.35


def _text_width(text: str, font: str, size_px: float) -> float:
    if not text:
        return 0.0
    return pdfmetrics.stringWidth(str(text), font, _fs(size_px)) / SX


def _fit_font(text: str, font: str, size_px: float, max_w: float, min_size_px: float = 7.5) -> float:
    width = _text_width(text, font, size_px)
    if width <= max_w or width <= 0:
        return size_px
    return max(min_size_px, size_px * max_w / width * 0.99)


def _truncate(text: str, font: str, size_px: float, max_w: float) -> str:
    text = "" if text is None else str(text)
    if _text_width(text, font, size_px) <= max_w:
        return text
    ellipsis = "…"
    if _text_width(ellipsis, font, size_px) > max_w:
        return ""
    lo, hi = 0, len(text)
    while lo < hi:
        mid = (lo + hi + 1) // 2
        if _text_width(text[:mid].rstrip() + ellipsis, font, size_px) <= max_w:
            lo = mid
        else:
            hi = mid - 1
    return text[:lo].rstrip() + ellipsis


def _draw_text(
    c: _canvas.Canvas,
    text: str,
    x_px: float,
    baseline_px: float,
    *,
    font: str,
    size_px: float,
    color=INK,
    align: str = "left",
) -> None:
    c.setFont(font, _fs(size_px))
    c.setFillColorRGB(*color)
    x = _x(x_px)
    y = _y(baseline_px)
    if align == "right":
        c.drawRightString(x, y, str(text))
    elif align == "center":
        c.drawCentredString(x, y, str(text))
    else:
        c.drawString(x, y, str(text))


def _draw_fitted(
    c: _canvas.Canvas,
    text: str,
    x_px: float,
    baseline_px: float,
    *,
    font: str,
    size_px: float,
    max_w: float,
    color=INK,
    align: str = "left",
    min_size_px: float = 7.5,
) -> None:
    text = "" if text is None else str(text)
    size = _fit_font(text, font, size_px, max_w, min_size_px)
    if _text_width(text, font, size) > max_w:
        text = _truncate(text, font, size, max_w)
    _draw_text(c, text, x_px, baseline_px, font=font, size_px=size, color=color, align=align)


def _preprint_address_lines(
    address: str,
    *,
    font: str,
    size_px: float,
    max_w: float,
    max_lines: int = 2,
) -> list[str]:
    """把系统设置里的公司地址按宽度折成最多两行（超出部分合并后由绘制阶段缩放/截断）。"""
    chunks = [ln.strip() for ln in str(address or "").replace("\r", "\n").split("\n") if ln.strip()]
    lines: list[str] = []
    for chunk in chunks:
        current = ""
        for word in chunk.split():
            candidate = f"{current} {word}".strip()
            if not current or _text_width(candidate, font, size_px) <= max_w:
                current = candidate
            else:
                lines.append(current)
                current = word
        if current:
            lines.append(current)
    if len(lines) > max_lines:
        lines = lines[: max_lines - 1] + [" ".join(lines[max_lines - 1 :])]
    return lines


def _draw_preprint_company_header(c: _canvas.Canvas, settings=None, store=None) -> None:
    """在复刻预印底图上重绘来自系统设置的公司抬头区域。

    底图只保留固定版式（红色 Control Interno 编号、页脚、日期格、联次等）；
    公司名称、RIF、地址从 ``SystemSettings`` 读取，所以后台设置一改，预览跟着变。
    """
    from app.services.store_header import store_company_overrides

    overrides = store_company_overrides(settings=settings, store=store) if store is not None else {}
    name = overrides.get("name") or str(getattr(settings, "company_name", "") or "").strip() or DEFAULT_PREPRINT_COMPANY_NAME
    rif = overrides.get("rif") or str(getattr(settings, "rif", "") or "").strip() or DEFAULT_PREPRINT_RIF
    address = overrides.get("address") or str(getattr(settings, "address", "") or "").strip() or DEFAULT_PREPRINT_ADDRESS

    # 预印底图已擦除固定公司抬头，这里直接按当前系统设置重画，不再铺白色补丁。
    # 公司名称：大号粗体居中，过长自动缩小/截断，避免压到右侧红色控制号。
    _draw_fitted(
        c,
        name,
        PREPRINT_HEADER_CENTER_X,
        58.0,
        font=BOLD,
        size_px=36.0,
        max_w=450.0,
        color=INK,
        align="center",
        min_size_px=16.0,
    )

    # RIF
    _draw_fitted(
        c,
        f"RIF.: {rif}",
        PREPRINT_HEADER_CENTER_X,
        83.0,
        font=BOLD,
        size_px=13.0,
        max_w=430.0,
        color=INK,
        align="center",
        min_size_px=8.0,
    )

    # 分隔线
    c.setStrokeColorRGB(*INK)
    c.setLineWidth(_fs(1.1))
    c.line(
        _x(PREPRINT_HEADER_RULE_X0),
        _y(PREPRINT_HEADER_RULE_Y),
        _x(PREPRINT_HEADER_RULE_X1),
        _y(PREPRINT_HEADER_RULE_Y),
    )

    # 地址：最多两行居中；单行时垂直居中放在原地址区。
    lines = _preprint_address_lines(
        address,
        font=BOLD,
        size_px=12.0,
        max_w=400.0,
        max_lines=2,
    )
    baselines = (100.0,) if len(lines) <= 1 else (99.0, 112.5)
    for line, baseline in zip(lines, baselines):
        _draw_fitted(
            c,
            line,
            PREPRINT_HEADER_CENTER_X,
            baseline,
            font=BOLD,
            size_px=12.0,
            max_w=400.0,
            color=INK,
            align="center",
            min_size_px=8.0,
        )


_VE_NUMBER_TRANS = str.maketrans({",": ".", ".": ","})


def _ve_number(text: str) -> str:
    """美式数字文本（1,234.56）转委内瑞拉习惯（1.234,56）。"""
    return (text or "").translate(_VE_NUMBER_TRANS)


def _fmt_money(value) -> str:
    try:
        amount = Decimal(str(value if value is not None else 0)).quantize(
            Decimal("0.01"), rounding=ROUND_HALF_UP
        )
    except Exception:
        amount = Decimal("0.00")
    return _ve_number(f"{amount:,.2f}")


def _fmt_qty(value) -> str:
    try:
        d = Decimal(str(value if value is not None else 0))
    except Exception:
        return str(value or "")
    if d == d.to_integral_value():
        return _ve_number(f"{int(d):,}")
    text = format(d.normalize(), "f")
    if "." in text:
        text = text.rstrip("0").rstrip(".")
    whole, _, frac = text.partition(".")
    whole_fmt = _ve_number(f"{int(whole):,}") if whole not in ("", "-") else whole
    if frac:
        return f"{whole_fmt},{frac}"
    return whole_fmt or "0"


def _fmt_rate(value) -> str:
    try:
        rate = Decimal(str(value if value is not None else 0))
    except Exception:
        rate = Decimal("0")
    return _ve_number(f"{rate:,.4f}")


def _fmt_iva(rate_value) -> str:
    try:
        pct = Decimal(str(rate_value if rate_value is not None else 0)) * Decimal("100")
    except Exception:
        pct = Decimal("0")
    if pct == pct.to_integral_value():
        return f"{int(pct)}%"
    text = format(pct.normalize(), "f")
    if "." in text:
        text = text.rstrip("0").rstrip(".")
    return f"{_ve_number(text or '0')}%"


def _line_bs(amount, rate) -> Decimal:
    try:
        total = Decimal(str(amount if amount is not None else 0)) * Decimal(
            str(rate if rate is not None else 0)
        )
    except Exception:
        total = Decimal("0")
    return total.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def _draw_header_block(
    c: _canvas.Canvas,
    *,
    order_no: str,
    printed_at: datetime,
    seller: str,
    show_doc_no: bool = True,
    show_date: bool = True,
) -> None:
    # 订单号
    if show_doc_no:
        _draw_fitted(
            c,
            order_no,
            ORDER_NO_RIGHT,
            _line_baseline(ORDER_NO_TOP, ORDER_NO_LINE_H, ORDER_NO_FONT),
            font=BOLD,
            size_px=ORDER_NO_FONT,
            max_w=286.0,
            align="right",
            min_size_px=12.0,
        )
    # 日期 + 打印时间（合并一行，无 Impreso 标签）
    if show_date:
        stamp = printed_at.strftime("%d/%m/%Y %H:%M")
        _draw_fitted(
            c,
            stamp,
            ORDER_DATE_RIGHT,
            _line_baseline(ORDER_DATE_TOP, ORDER_DATE_LINE_H, ORDER_DATE_FONT),
            font=BOLD,
            size_px=ORDER_DATE_FONT,
            max_w=286.0,
            align="right",
            min_size_px=10.5,
        )
    # Vendedor:
    seller_text = (seller or "—").strip() or "—"
    val_w = _text_width(seller_text, BOLD, SELLER_FONT)
    max_val_w = 225.0
    val_size = _fit_font(seller_text, BOLD, SELLER_FONT, max_val_w, 9.5)
    if _text_width(seller_text, BOLD, val_size) > max_val_w:
        seller_text = _truncate(seller_text, BOLD, val_size, max_val_w)
        val_w = _text_width(seller_text, BOLD, val_size)
    else:
        val_w = _text_width(seller_text, BOLD, val_size)
    seller_baseline = SELLER_TOP + 8.0 + SELLER_FONT * 0.35
    _draw_text(
        c,
        seller_text,
        SELLER_RIGHT,
        seller_baseline,
        font=BOLD,
        size_px=val_size,
        align="right",
    )
    lbl_right = SELLER_RIGHT - val_w - SELLER_GAP
    _draw_text(
        c,
        "VENDEDOR:",
        lbl_right,
        seller_baseline,
        font=BOLD,
        size_px=SELLER_LABEL_FONT,
        color=INK_SOFT,
        align="right",
    )


def _draw_info_block(
    c: _canvas.Canvas,
    *,
    client: str,
    rif: str,
    phone: str,
    address: str,
    show_client: bool = True,
    show_client_rif: bool = True,
    show_client_phone: bool = True,
    show_client_address: bool = True,
) -> None:
    fields = (
        ("CLIENTE:", client, True, show_client),
        ("RIF / C.I.:", rif, False, show_client_rif),
        ("TELÉFONO:", phone, False, show_client_phone),
        ("DIRECCIÓN:", address, False, show_client_address),
    )
    max_val_w = TABLE_RIGHT - INFO_VALUE_X - 2.0
    for idx, (label, value, strong, visible) in enumerate(fields):
        if not visible:
            continue
        top = INFO_FIRST_TOP + idx * INFO_FIELD_STEP
        baseline = _line_baseline(top, INFO_VALUE_LINE_H, INFO_VALUE_FONT)
        _draw_text(
            c,
            label,
            INFO_X,
            baseline,
            font=BOLD,
            size_px=INFO_LABEL_FONT,
            color=INK_SOFT,
        )
        _draw_fitted(
            c,
            value if value not in (None, "") else "—",
            INFO_VALUE_X,
            baseline,
            font=BOLD if strong else REGULAR,
            size_px=INFO_VALUE_FONT,
            max_w=max_val_w,
            min_size_px=8.0,
        )


def _draw_table_header(
    c: _canvas.Canvas,
    *,
    show_code: bool = True,
    show_unit_price: bool = True,
    show_iva: bool = True,
    show_total_ref: bool = True,
    show_total_bs: bool = True,
    column_plan: Optional[list[dict]] = None,
    header_font_px: float = HEADER_FONT,
) -> None:
    if column_plan is None:
        column_plan = _build_interno_columns({
            "show_code": show_code,
            "show_unit_price": show_unit_price,
            "show_iva": show_iva,
            "show_total_ref": show_total_ref,
            "show_total_bs": show_total_bs,
        })
    font_px = float(header_font_px or HEADER_FONT)
    line_h = HEADER_LINE_H * (font_px / HEADER_FONT)
    center_y = TABLE_TOP + HEADER_H / 2.0
    baseline_single = center_y + font_px * 0.35
    for col in column_plan:
        if not col.get("visible", True):
            continue
        x0, x1 = col["x0"], col["x1"]
        align = col.get("align") or "left"
        key = col["key"]
        custom = col.get("custom_label") or ""
        if key in ("total_ref", "total_bs") and not custom:
            # 明细金额均为含 IVA 口径，表头明确标出避免与底部税前 Subtotal 混淆。
            lines = (
                "TOTAL REF." if key == "total_ref" else "TOTAL BS",
                "IVA incl.",
            )
            x = x1 - 4.0 if align == "right" else ((x0 + x1) / 2.0 if align == "center" else x0 + 4.0)
            max_w = max(x1 - x0 - 8.0, 4.0)
            base1 = center_y - line_h / 2.0 + font_px * 0.35
            base2 = center_y + line_h / 2.0 + font_px * 0.35
            for line, baseline in zip(lines, (base1, base2)):
                _draw_fitted(
                    c, line, x, baseline, font=BOLD, size_px=font_px,
                    max_w=max_w, color=INK, align=align, min_size_px=7.5,
                )
            continue
        label = custom or col.get("label") or ""
        pad = 4.0 if align != "center" else 0.0
        if align == "left":
            x, max_w = x0 + pad, max(x1 - x0 - 2 * pad, 4.0)
        elif align == "right":
            x, max_w = x1 - pad, max(x1 - x0 - 2 * pad, 4.0)
        else:
            x, max_w = (x0 + x1) / 2.0, max(x1 - x0 - 2.0, 4.0)
        _draw_fitted(
            c, label, x, baseline_single, font=BOLD, size_px=font_px,
            max_w=max_w, color=INK, align=align, min_size_px=7.5,
        )

    c.setStrokeColorRGB(*INK)
    c.setLineWidth(_fs(1.0))
    c.line(_x(TABLE_LEFT), _y(TABLE_TOP + HEADER_H), _x(TABLE_RIGHT), _y(TABLE_TOP + HEADER_H))


def _draw_item_row(
    c: _canvas.Canvas,
    row_idx: int,
    *,
    code: str,
    desc: str,
    qty: str,
    unit: str,
    ref: str,
    iva: str,
    total_ref: str,
    total_bs: str,
    show_code: bool = True,
    show_unit_price: bool = True,
    show_iva: bool = True,
    show_total_ref: bool = True,
    show_total_bs: bool = True,
    column_plan: Optional[list[dict]] = None,
    table_font_px: float = TABLE_FONT,
) -> None:
    if column_plan is None:
        column_plan = _build_interno_columns({
            "show_code": show_code,
            "show_unit_price": show_unit_price,
            "show_iva": show_iva,
            "show_total_ref": show_total_ref,
            "show_total_bs": show_total_bs,
        })
    font_px = float(table_font_px or TABLE_FONT)
    top = TABLE_TOP + HEADER_H + row_idx * ROW_H
    baseline = top + ROW_H / 2.0 + font_px * 0.35
    values = {
        "code": code,
        "desc": desc,
        "qty": qty,
        "unit": unit,
        "unit_price": ref,
        "iva": iva,
        "total_ref": total_ref,
        "total_bs": total_bs,
    }

    for col in column_plan:
        if not col.get("visible", True):
            continue
        key = col["key"]
        text = values.get(key, "")
        if text in (None, ""):
            continue
        x0, x1 = col["x0"], col["x1"]
        align = col.get("align") or "left"
        pad = 4.0
        if align == "left":
            x, max_w = x0 + pad, max(x1 - x0 - 2 * pad, 4.0)
        elif align == "right":
            x, max_w = x1 - pad, max(x1 - x0 - 2 * pad, 4.0)
        else:
            x, max_w = (x0 + x1) / 2.0, max(x1 - x0 - 2 * pad, 4.0)
        _draw_fitted(
            c,
            str(text),
            x,
            baseline,
            font=BOLD if col.get("bold") else REGULAR,
            size_px=font_px,
            max_w=max_w,
            color=INK,
            align=align,
            min_size_px=7.5,
        )


def _draw_preprint_footer_note(c: _canvas.Canvas) -> None:
    """仅预览：补画预印纸底栏上方那行红字，便于核对套打内容与预印底栏的间距。"""
    to = c.beginText(_x(66.0), _y(977.0))
    to.setFont(BOLD, _fs(12.6))
    to.setFillColorRGB(0.72, 0.13, 0.15)
    to.textOut("COPIA  ·  Sin derecho a Crédito Fiscal")
    c.drawText(to)


def _draw_notes_total(c: _canvas.Canvas, total_text: str) -> None:
    """客户要求：在 OBSERVACIONES 上方只打印含 IVA 的 Total USD 数字。"""
    _draw_text(
        c,
        total_text,
        NOTES_X,
        NOTES_TOTAL_BASELINE,
        font=BOLD,
        size_px=NOTES_TOTAL_FONT,
    )


def _draw_notes(c: _canvas.Canvas) -> None:
    baseline = _line_baseline(NOTES_TITLE_TOP, NOTES_TITLE_LINE_H, NOTES_TITLE_FONT)
    to = c.beginText(_x(NOTES_X), _y(baseline))
    to.setFont(BOLD, _fs(NOTES_TITLE_FONT))
    to.setFillColorRGB(*INK)
    to.setCharSpace(_fs(0.8))
    to.textOut("OBSERVACIONES:")
    c.drawText(to)
    c.setStrokeColorRGB(*LINE)
    c.setLineWidth(_fs(0.8))
    c.line(_x(NOTES_X), _y(NOTES_TITLE_LINE_Y), _x(NOTES_RIGHT), _y(NOTES_TITLE_LINE_Y))
    c.line(_x(NOTES_X), _y(NOTES_LINE2_Y), _x(NOTES_RIGHT), _y(NOTES_LINE2_Y))


def _draw_totals(
    c: _canvas.Canvas,
    *,
    subtotal_text: str,
    iva_label: str,
    iva_amount_text: str,
    total_usd_text: str,
    rate_text: str,
    total_bs_text: str,
    show_rate: bool = True,
    show_bs: bool = True,
) -> None:
    rows = (
        ("Subtotal USD (sin IVA)", f"USD {subtotal_text}", BOLD, BOLD),
        (f"{iva_label} (incluido)", f"USD {iva_amount_text}", BOLD, BOLD),
        ("Total USD (con IVA)", f"USD {total_usd_text}", BOLD, BOLD),
        ("Tasa de cambio BCV", f"{rate_text} Bs/USD", BOLD, BOLD),
        ("Total Bs", f"Bs {total_bs_text}", BOLD, BOLD),
    )
    max_label_w = TOTALS_RIGHT - TOTALS_LEFT - 130.0
    hidden_rows = set()
    if not show_rate:
        hidden_rows.add(3)
    if not show_bs:
        hidden_rows.add(4)
    for idx, (top, height, label_font, value_font) in enumerate(TOTALS_ROWS):
        if idx in hidden_rows:
            continue
        label, value, label_weight, value_weight = rows[idx]
        baseline = top + height / 2.0 + label_font * 0.35
        _draw_fitted(
            c,
            label,
            TOTALS_LEFT,
            baseline,
            font=label_weight,
            size_px=label_font,
            max_w=max_label_w,
            color=INK_SOFT,
            align="left",
            min_size_px=8.5,
        )
        _draw_fitted(
            c,
            value,
            TOTALS_RIGHT,
            baseline,
            font=value_weight,
            size_px=value_font,
            max_w=152.0,
            color=INK,
            align="right",
            min_size_px=8.5,
        )

    c.setStrokeColorRGB(*INK_SOFT)
    c.setLineWidth(_fs(1.0))
    for rule_y in TOTALS_RULE_YS:
        c.line(_x(TOTALS_LEFT), _y(rule_y), _x(TOTALS_RIGHT), _y(rule_y))


def _item_tax_rate(item):
    value = getattr(item, "tax_rate", None)
    if value is None and isinstance(item, dict):
        value = item.get("tax_rate")
    return value


def _layout_offsets(layout) -> tuple[float, float]:
    """套打 X/Y 校准（mm）：读取 meta 区块保存的选项，即使 meta 区块被隐藏也生效。"""
    if not isinstance(layout, dict):
        return 0.0, 0.0
    for block in layout.get("blocks") or []:
        if isinstance(block, dict) and block.get("type") == "meta":
            opts = block.get("options") or {}
            values = []
            for key in ("offset_x_mm", "offset_y_mm"):
                try:
                    value = float(opts.get(key) or 0)
                except (TypeError, ValueError):
                    value = 0.0
                values.append(max(-10.0, min(10.0, value)))
            return values[0], values[1]
    return 0.0, 0.0


def _iva_label(items: Sequence) -> str:
    rates = set()
    for item in items:
        raw = _item_tax_rate(item)
        try:
            rate = Decimal(str(raw if raw is not None else 0))
        except Exception:
            continue
        if rate > 0:
            rates.add(rate.normalize())
    if len(rates) == 1:
        return f"IVA {_fmt_iva(next(iter(rates)))}"
    if len(rates) > 1:
        return "IVA"
    if items:
        return "IVA 0%"
    return "IVA"


def build_control_interno_pdf(
    *,
    pdf_path: str,
    order,
    items: Sequence,
    client_obj=None,
    vendor_name: Optional[str] = None,
    include_client_pii: bool = True,
    include_preprint: bool = False,
    preprint_settings=None,
    printed_at: Optional[datetime] = None,
    layout: Optional[dict] = None,
    store=None,
) -> None:
    """生成 Mayor 订单的 Control Interno PDF。

    默认只输出可变打印层（``include_preprint=False``，用于实体预印纸套打）；
    ``include_preprint=True`` 时把复刻预印底图垫在最底层，仅用于屏幕预览。
    预览时公司抬头（名称 / RIF / 地址）来自 ``preprint_settings``（系统设置），
    实际打印层不绘制任何预印内容。
    """
    order_no = str(getattr(order, "order_no", "") or "—")
    when = printed_at or datetime.now(VE_TZ)
    if when.tzinfo is not None:
        when = when.astimezone(VE_TZ)

    if include_client_pii:
        client_name = (
            getattr(client_obj, "name", None)
            or getattr(order, "client_name", None)
            or "—"
        )
        client_rif = (
            getattr(client_obj, "rif_or_cedula", None)
            or getattr(order, "client_rif", None)
            or "—"
        )
        client_phone = getattr(client_obj, "phone", None) or "—"
        client_address = (
            getattr(client_obj, "address", None)
            or getattr(order, "delivery_address", None)
            or "—"
        )
    else:
        client_name = getattr(order, "client_name", None) or "—"
        client_rif = "***"
        client_phone = "***"
        client_address = "***"

    seller = (
        str(getattr(order, "salesperson", "") or "").strip()
        or str(vendor_name or "").strip()
        or str(getattr(order, "operator", "") or "").strip()
        or "—"
    )

    rate = getattr(order, "bcv_rate", 0) or 0
    try:
        subtotal_dec = Decimal(str(getattr(order, "base_amount_usd", 0) or 0))
    except Exception:
        subtotal_dec = Decimal("0")
    try:
        iva_dec = Decimal(str(getattr(order, "tax_amount_usd", 0) or 0))
    except Exception:
        iva_dec = Decimal("0")
    try:
        total_dec = Decimal(str(getattr(order, "total_usd", 0) or 0))
    except Exception:
        total_dec = Decimal("0")
    try:
        total_bs_dec = Decimal(str(getattr(order, "total_bs", 0) or 0))
    except Exception:
        total_bs_dec = Decimal("0")
    if total_bs_dec <= 0 and total_dec > 0 and Decimal(str(rate or 0)) > 0:
        total_bs_dec = _line_bs(total_dec, rate)

    item_list = list(items or [])

    # 模板（layout）控制各区块内容与列/合计开关；坐标与预印层不动。
    blocks = layout_blocks(layout)
    rows_per_page = MAX_ROWS_PER_PAGE
    show_notes = True
    show_company = True
    show_client = show_client_rif = show_client_phone = show_client_address = True
    show_doc_no = show_date = True
    show_code = show_unit_price = True
    show_iva = show_total_ref = show_total_bs = True
    show_totals_block = True
    show_rate = show_bs = True
    header_font_px = HEADER_FONT
    table_font_px = TABLE_FONT
    offset_x_mm, offset_y_mm = 0.0, 0.0
    if blocks is not None:
        offset_x_mm, offset_y_mm = _layout_offsets(layout)
        items_opts = blocks.get("items")
        if items_opts is not None and "rows_per_page" in items_opts:
            try:
                rows_per_page = int(items_opts.get("rows_per_page") or MAX_ROWS_PER_PAGE)
            except (TypeError, ValueError):
                rows_per_page = MAX_ROWS_PER_PAGE
            rows_per_page = max(1, min(MAX_ROWS_PER_PAGE, rows_per_page))
        if items_opts is not None:
            show_code = bool(items_opts.get("show_code", True))
            show_unit_price = bool(items_opts.get("show_unit_price", True))
            show_iva = bool(items_opts.get("show_iva", True))
            show_total_ref = bool(items_opts.get("show_total_ref", True))
            show_total_bs = bool(items_opts.get("show_total_bs", True))
            header_scale = FONT_SCALE_MAP.get(str(items_opts.get("header_font_size") or "auto"), 1.0)
            body_scale = FONT_SCALE_MAP.get(str(items_opts.get("body_font_size") or "auto"), 1.0)
            header_font_px = HEADER_FONT * header_scale
            table_font_px = TABLE_FONT * body_scale
        show_notes = "notes" in blocks
        show_company = "header" in blocks and bool((blocks.get("header") or {}).get("show_company", True))
        if "client_block" in blocks:
            cbo = blocks.get("client_block") or {}
            show_client = bool(cbo.get("show_client", True))
            show_client_rif = bool(cbo.get("show_client_rif", True))
            show_client_phone = bool(cbo.get("show_client_phone", True))
            show_client_address = bool(cbo.get("show_client_address", True))
        else:
            show_client = show_client_rif = show_client_phone = show_client_address = False
        if "meta" in blocks:
            mo = blocks.get("meta") or {}
            show_doc_no = bool(mo.get("show_doc_no", True))
            show_date = bool(mo.get("show_date", True))
        else:
            show_doc_no = show_date = False
        show_totals_block = "totals" in blocks
        if show_totals_block:
            tot = blocks.get("totals") or {}
            show_bs = bool(tot.get("dual_currency", True))
            show_rate = bool(tot.get("show_rate", True))
    items_opts_for_cols = blocks.get("items") if blocks is not None else None
    if blocks is not None and items_opts_for_cols is None:
        column_plan = _build_interno_columns({
            "show_code": False, "show_unit_price": False, "show_iva": False,
            "show_total_ref": False, "show_total_bs": False,
        })
    else:
        column_plan = _build_interno_columns(items_opts_for_cols)
    pages = max(1, math.ceil(len(item_list) / rows_per_page))

    c = _canvas.Canvas(pdf_path, pagesize=A4)
    c.setTitle(f"Control Interno {order_no}")
    c.setSubject("Control Interno - documento de control interno")

    for page_index in range(pages):
        if page_index > 0:
            c.showPage()
        if include_preprint and PREPRINT_IMAGE_PATH.exists():
            c.drawImage(
                str(PREPRINT_IMAGE_PATH),
                0,
                0,
                width=PAGE_W,
                height=PAGE_H,
                preserveAspectRatio=False,
                mask="auto",
            )
            if show_company:
                _draw_preprint_company_header(c, settings=preprint_settings, store=store)
            _draw_preprint_footer_note(c)
        start = page_index * rows_per_page
        page_items = item_list[start : start + rows_per_page]

        c.saveState()
        if offset_x_mm or offset_y_mm:
            c.translate(offset_x_mm * mm, -offset_y_mm * mm)
        _draw_header_block(
            c,
            order_no=order_no,
            printed_at=when,
            seller=seller,
            show_doc_no=show_doc_no,
            show_date=show_date,
        )
        _draw_info_block(
            c,
            client=client_name,
            rif=client_rif,
            phone=client_phone,
            address=client_address,
            show_client=show_client,
            show_client_rif=show_client_rif,
            show_client_phone=show_client_phone,
            show_client_address=show_client_address,
        )
        _draw_table_header(
            c,
            show_code=show_code,
            show_unit_price=show_unit_price,
            show_iva=show_iva,
            show_total_ref=show_total_ref,
            show_total_bs=show_total_bs,
            column_plan=column_plan,
            header_font_px=header_font_px,
        )
        for row_idx, item in enumerate(page_items):
            code = getattr(item, "code", "") or ""
            desc = getattr(item, "name", "") or ""
            qty = _fmt_qty(getattr(item, "quantity", 0))
            unit = getattr(item, "unit_label", None) or "Unidad"
            price = getattr(item, "price", None)
            if price is None:
                price = getattr(item, "price_usd", 0)
            subtotal = getattr(item, "subtotal", None)
            if subtotal is None:
                subtotal = getattr(item, "subtotal_usd", 0)
            iva = _fmt_iva(_item_tax_rate(item))
            _draw_item_row(
                c,
                row_idx,
                code=str(code),
                desc=str(desc),
                qty=qty,
                unit=str(unit),
                ref=_fmt_money(price),
                iva=iva,
                total_ref=_fmt_money(subtotal),
                total_bs=_fmt_money(_line_bs(subtotal, rate)),
                show_code=show_code,
                show_unit_price=show_unit_price,
                show_iva=show_iva,
                show_total_ref=show_total_ref,
                show_total_bs=show_total_bs,
                column_plan=column_plan,
                table_font_px=table_font_px,
            )

        if show_notes and page_index == pages - 1:
            _draw_notes_total(c, total_text=_fmt_money(total_dec))
        if show_notes:
            _draw_notes(c)
        if page_index == pages - 1 and show_totals_block:
            _draw_totals(
                c,
                subtotal_text=_fmt_money(subtotal_dec),
                iva_label=_iva_label(item_list),
                iva_amount_text=_fmt_money(iva_dec),
                total_usd_text=_fmt_money(total_dec),
                rate_text=_fmt_rate(rate),
                total_bs_text=_fmt_money(total_bs_dec),
                show_rate=show_rate,
                show_bs=show_bs,
            )
        c.restoreState()
    c.showPage()
    c.save()
    from app.services.print_templates import apply_pdf_copies
    apply_pdf_copies(pdf_path, layout)