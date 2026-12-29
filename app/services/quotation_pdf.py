"""报价单 PDF 生成（ReportLab）。"""
import logging

logger = logging.getLogger(__name__)

from zoneinfo import ZoneInfo

import os
import re
from datetime import datetime
from decimal import Decimal, ROUND_HALF_UP
from typing import Optional, Sequence
from xml.sax.saxutils import escape as xml_escape

from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from app.config import FONT_PATH, FONT_PATH_BOLD

FONT_FAMILY = "NotoSans"
_FONTS_READY = False


def register_fonts() -> bool:
    """注册 Noto Sans（SIL OFL 1.1，可商用可嵌入）Regular + Bold。

    必须在任何 ParagraphStyle / Paragraph 创建前调用一次。
    字体文件缺失时快速失败（绝不静默降级到中文 CID 字体）。
    """
    global _FONTS_READY
    if _FONTS_READY:
        return True

    regular_path = str(FONT_PATH)
    bold_path = str(FONT_PATH_BOLD)

    if not os.path.exists(regular_path):
        raise FileNotFoundError(
            f"Archivo de fuente PDF no encontrado: {regular_path}. "
            "Asegúrese de que assets/fonts/NotoSans-Regular.ttf exista."
        )
    if not os.path.exists(bold_path):
        raise FileNotFoundError(
            f"Archivo de fuente PDF negrita no encontrado: {bold_path}. "
            "Asegúrese de que assets/fonts/NotoSans-Bold.ttf exista."
        )

    # 两个字体文件内部的 PostScript 名都写着 NotoSansSC-Thin：
    # ReportLab 按 face.name 写入 PDF，结果 Regular/Bold 被当成同一字体，
    # 所有“加粗”实际都渲染成细体。注册前改成唯一名字，粗体才会真正生效。
    regular_font = TTFont(FONT_FAMILY, regular_path)
    bold_font = TTFont(f"{FONT_FAMILY}-Bold", bold_path)
    regular_font.face.name = FONT_FAMILY.encode("ascii")
    bold_font.face.name = f"{FONT_FAMILY}-Bold".encode("ascii")
    pdfmetrics.registerFont(regular_font)
    pdfmetrics.registerFont(bold_font)
    pdfmetrics.registerFontFamily(
        FONT_FAMILY,
        normal=FONT_FAMILY,
        bold=f"{FONT_FAMILY}-Bold",
        italic=FONT_FAMILY,
        boldItalic=f"{FONT_FAMILY}-Bold",
    )

    _FONTS_READY = True
    return True


register_fonts()

def normalize_lang(raw_lang: Optional[str]) -> str:
    # 单语部署：报价单恒西语
    return "es"


def build_quotation_pdf(
    *,
    pdf_path: str,
    quotation_no: str,
    client_name: str,
    client_obj,
    items: Sequence,
    total_usd: float,
    total_bs: float,
    lang: str,
    settings=None,
    vendor_name: Optional[str] = None,
    gross_total_usd: Optional[float] = None,
    discount_amount_usd: Optional[float] = None,
    client_discount_percent: Optional[float] = None,
    include_client_pii: bool = True,
    layout: Optional[dict] = None,
    paper: str = "a4",
) -> None:
    """报价单 A4：版式统一走 app/services/doc_pdf.py，不再自带一套排版。"""
    # 局部导入，避免 doc_pdf 反向依赖本模块的字体注册时形成循环
    from app.services.doc_pdf import (
        _item_rows,
        build_a4_document,
        company_from_settings,
        money,
        ve_now,
    )

    if settings is None:
        try:
            from app.services.config_service import read_system_settings

            settings = read_system_settings()
        except Exception as exc:  # 读库失败不能阻断 PDF 生成
            logger.warning(f"Aviso: no se pudo leer la configuración de la empresa: {exc}")

    company = company_from_settings(settings)
    rate = (float(total_bs) / float(total_usd)) if float(total_usd or 0) > 0 else 0.0

    # 抬头、客户信息与订单 FORMA LIBRE 保持同一结构；标题区维持报价单现状。
    client_rif = (
        getattr(client_obj, 'rif_or_cedula', '') or getattr(client_obj, 'rif', '') or '-'
        if include_client_pii
        else '***'
    )
    client_addr = (getattr(client_obj, 'address', '') or '-') if include_client_pii else '***'
    client_phone = (getattr(client_obj, 'phone', '') or '-') if include_client_pii else '***'
    client_lines = [
        f"Código: {getattr(client_obj, 'client_code', '') or '-'}",
        f"Nombre: {client_name or getattr(client_obj, 'name', '') or 'Cliente General'}",
        f"RIF: {client_rif}",
        f"Dirección: {client_addr}",
        f"Teléfono: {client_phone}",
    ]
    company_lines = [
        f"RIF: {company['rif'] or '-'}",
        f"Dirección: {company['address'] or '-'}",
        f"Vendedor: {vendor_name or '-'}",
        f"Tel. vendedor: {company.get('issuer_phone') or '-'}",
        f"Tel. empresa: {company['phone'] or '-'}",
    ]

    from app.services.print_templates import layout_blocks

    blocks = layout_blocks(layout)

    def bopt(block: str, key: str, default):
        if blocks is None:
            return default
        return blocks.get(block, {}).get(key, default)

    gross = float(gross_total_usd or 0)
    discount = float(discount_amount_usd or 0)
    discount_pct = float(client_discount_percent or 0)
    totals = []
    # _totals_table 约定每行是 (label, value, emphasize) 三元组；自由排版（positions）
    # 路径会直接把 totals 交给 _totals_table，缺第三项会抛 ValueError。
    if discount > 0.009 and bopt("totals", "show_discount", True):
        totals.extend([
            ("Importe bruto USD", money(gross), False),
            (f"Descuento cliente ({discount_pct:g}%)", f"- {money(discount)}", False),
        ])
    if bopt("totals", "show_subtotal", True):
        totals.extend([
            ("Subtotal USD", money(total_usd), False),
            ("Subtotal Bs", money(total_bs, "Bs."), False),
        ])
    if bopt("totals", "show_bcv_rate", True):
        totals.append(("Tasa BCV", f"{rate:,.2f} Bs/USD" if rate else "-", False))

    columns = (
        ("Item", 0.06, "center"),
        ("Código", 0.11, "left"),
        ("Descripción", 0.37, "left"),
        ("P. Unit.", 0.14, "center"),
        ("Cant.", 0.17, "center"),
        ("Total", 0.15, "center"),
    )
    rows = [
        [str(index)] + list(row)
        for index, row in enumerate(_item_rows(items, lang="es"), start=1)
    ]

    build_a4_document(
        pdf_path=pdf_path,
        title="COTIZACIÓN",
        doc_no=f"Nro: {quotation_no}",
        meta_lines=[f"Fecha: {ve_now()}"],
        company=company,
        left_title="EMPRESA",
        left_lines=company_lines,
        right_title="CLIENTE",
        right_lines=client_lines,
        columns=columns,
        rows=rows,
        totals=totals,
        currency_totals=(
            ("TOTAL USD:", f"{float(total_usd):,.2f}"),
            ("TOTAL BS:", money(total_bs, "Bs.")),
        ),
        notes=None,
        payment_lines=[("Condiciones", "Precios sujetos a disponibilidad")],
        signatures=(
            ["Recibido por", "Entregado por"]
            if blocks is not None and "signatures" in blocks
            else None
        ),
        footer_note="",
        show_page_numbers=False,
        pin_currency_totals=True,
        pin_totals_every_page=True,
        pinned_payments=[("Precios sujetos a disponibilidad", "")],
        payments_title="CONDICIONES",
        rows_per_page=25,
        compact_rows=True,
        page_border=True,
        layout=layout,
        paper=paper,
    )
