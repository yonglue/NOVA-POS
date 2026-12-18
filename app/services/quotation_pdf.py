"""报价单 PDF 生成（ReportLab）。"""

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

TEXTS = {
    "es": {
        "invoice_no": "Comprobante Nro", "date": "Fecha", "company_info": "[ Información de la Empresa ]",
        "vendor": "Vendedor", "company_phone": "Telf. Empresa", "email": "Email",
        "address": "Dirección", "client_info": "[ Datos del Cliente ]", "client": "Cliente",
        "phone": "Teléfono", "default_client": "Cliente General", "default_address": "Valera / Local",
        "sku": "Código", "desc": "Descripción", "unit_price": "P. Unit", "qty": "Cant.",
        "subtotal": "Subtotal", "total_usd": "Total USD", "total_ves": "Total VES (BCV)",
        # {company} 由系统设置实时填充，避免把公司名写死在模板里
        "thanks": "¡Gracias por su preferencia! - {company}",
    },
}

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
) -> None:
    """报价单 A4：版式统一走 app/services/doc_pdf.py，不再自带一套排版。"""
    # 局部导入，避免 doc_pdf 反向依赖本模块的字体注册时形成循环
    from app.services.doc_pdf import (
        ITEM_COLUMNS,
        _qty_label,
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
            print(f"Aviso: no se pudo leer la configuración de la empresa: {exc}")

    company = company_from_settings(settings)
    rate = (float(total_bs) / float(total_usd)) if float(total_usd or 0) > 0 else 0.0

    client_lines = [
        f"{client_name or 'Cliente General'}",
        f"RIF: {getattr(client_obj, 'rif', '') or '-'}" if client_obj else "",
        f"Teléfono: {getattr(client_obj, 'phone', '') or '-'}" if client_obj else "",
        f"Dirección: {getattr(client_obj, 'address', '') or '-'}" if client_obj else "",
    ]
    company_lines = [
        f"RIF: {company['rif'] or '-'}",
        f"Dirección: {company['address'] or '-'}",
        f"Teléfono: {company['phone'] or '-'}",
        f"Email: {company['email']}" if company.get("email") else "",
        f"Vendedor: {vendor_name}" if vendor_name else "",
    ]

    gross = float(gross_total_usd or 0)
    discount = float(discount_amount_usd or 0)
    discount_pct = float(client_discount_percent or 0)
    totals = []
    if discount > 0.009:
        totals.extend([
            ("IMPORTE BRUTO USD", money(gross), False),
            (f"DESCUENTO CLIENTE ({discount_pct:g}%)", f"- {money(discount)}", False),
        ])
    totals.extend([
        ("TOTAL USD", money(total_usd), True),
        ("Total Bs", money(total_bs, "Bs."), False),
        ("Tasa BCV", f"{rate:,.2f} Bs/USD" if rate else "-", False),
    ])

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
        columns=ITEM_COLUMNS,
        rows=[
            [
                getattr(item, "oem", "") or "",
                (getattr(item, "name", "") or "").strip(),
                money(getattr(item, "price", 0) or 0),
                _qty_label(item, Decimal(str(getattr(item, "quantity", 0) or 0))),
                money((float(getattr(item, "price", 0) or 0)) * float(getattr(item, "quantity", 0) or 0)),
            ]
            for item in items
        ],
        totals=totals,
        footer_note="Precios sujetos a disponibilidad",
    )
