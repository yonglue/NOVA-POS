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

    pdfmetrics.registerFont(TTFont(FONT_FAMILY, regular_path))
    pdfmetrics.registerFont(TTFont(f"{FONT_FAMILY}-Bold", bold_path))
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
        "sku": "SKU / OEM", "desc": "Descripción", "unit_price": "P. Unit", "qty": "Cant.",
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
) -> None:
    
    t = TEXTS.get(lang, TEXTS["es"])

    # ─────────── 公司抬头：实时读取系统设置，绝不写死 ───────────
    # 调用方（routers/quotations.py）会传入当前 session 读到的 settings；
    # 未传入时兜底实时读库，保证“系统设置”改完立即反映到 A4 抬头。
    if settings is None:
        try:
            from app.services.config_service import read_system_settings
            settings = read_system_settings()  # 只读，绝不建行/下单
        except Exception as exc:  # 读库失败也不能阻断 PDF 生成
            print(f"Aviso: no se pudo leer la configuración de la empresa: {exc}")

    company_name = (getattr(settings, "company_name", "") or "TOS ERP").strip()
    company_rif = (getattr(settings, "rif", "") or "").strip()
    company_address = (getattr(settings, "address", "") or "").strip()
    company_phone = (getattr(settings, "phone", "") or "").strip()
    company_email = (getattr(settings, "email", "") or "").strip()
    
    # 🌟 4. 根据注册状态智能选择字体，若有自定义用自定义，否则用自带的 STSong-Light
    # 单语部署：一律使用 Noto Sans（Phase 0 注册，支持西语重音）
    active_font = FONT_FAMILY
    
    try:
        doc = SimpleDocTemplate(
            pdf_path, pagesize=letter, leftMargin=36, rightMargin=36, topMargin=36, bottomMargin=100,
        )
        story = []

        # 抬头一律取系统设置里的最新公司资料，不再使用任何写死的公司名
        comp_title = company_name
        comp_subtitle = " · ".join(
            part for part in (
                f"RIF: {company_rif}" if company_rif else "",
                company_address,
            ) if part
        )
        
        # ─────────── 样式定义 ───────────
        title_style = ParagraphStyle(
            "TopTitle", fontSize=14, leading=18,
            textColor=colors.HexColor("#0f172a"), fontName=f"{FONT_FAMILY}-Bold",
        )
        right_meta_style = ParagraphStyle(
            "TopRight", fontSize=9.5, leading=13,
            alignment=2, textColor=colors.HexColor("#1e293b"), fontName=active_font,
        )
        box_style = ParagraphStyle(
            "BoxStyle", fontSize=9.5, leading=15,
            textColor=colors.HexColor("#1e293b"), fontName=active_font,
        )
        
        # 🌟 5. 关键修复：顶部副标题不再使用 Paragraph，彻底避免解析报错
        subtitle_table_data = [
            [Paragraph(xml_escape(comp_title), title_style), Paragraph(f"{t['invoice_no']}: {quotation_no}", right_meta_style)],
            [comp_subtitle, f"{t['date']}: {datetime.now(ZoneInfo('America/Caracas')).strftime('%Y/%m/%d %H:%M:%S')}"]
        ]
        t_top = Table(subtitle_table_data, colWidths=[310, 230])
        t_top.setStyle(TableStyle([
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
            ("FONTNAME", (0, 1), (0, 1), active_font), # 副标题直接使用表格原生渲染
            ("FONTNAME", (1, 0), (1, 1), active_font),
            ("FONTSIZE", (0, 1), (0, 1), 8.5),
            ("TEXTCOLOR", (0, 1), (0, 1), colors.HexColor("#64748b")),
            ("ALIGN", (1, 0), (1, 1), "RIGHT"),
        ]))
        story.append(t_top)
        story.append(Spacer(1, 12))

        # ─────────── 客户与公司信息 ───────────
        company_info_content = [
            Paragraph(t['company_info'], box_style),
            Paragraph(f"• {xml_escape(company_name)}", box_style),
            Paragraph(f"• RIF: {xml_escape(company_rif or '-')}", box_style),
            Paragraph(f"• {t['company_phone']}: {xml_escape(company_phone or '-')}", box_style),
            Paragraph(f"• {t['address']}: {xml_escape(company_address or '-')}", box_style),
        ]
        if company_email:
            company_info_content.append(
                Paragraph(f"• {t['email']}: {xml_escape(company_email)}", box_style)
            )
        if vendor_name:
            company_info_content.append(
                Paragraph(f"• {t['vendor']}: {xml_escape(vendor_name)}", box_style)
            )

        actual_client_name = client_name if client_name != "Cliente General" else t["default_client"]
        actual_client_addr = client_obj.address if client_obj and client_obj.address else t["default_address"]
        
        client_info_content = [
            Paragraph(t['client_info'], box_style),
            Paragraph(f"• {t['client']}: {actual_client_name}", box_style),
            Paragraph(f"• {t['phone']}: {client_obj.phone if client_obj and client_obj.phone else 'N/A'}", box_style),
            Paragraph(f"• {t['address']}: {actual_client_addr}", box_style),
        ]

        t_info = Table([[company_info_content, client_info_content]], colWidths=[270, 270])
        t_info.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#f8fafc")),
            ("BOX", (0, 0), (-1, -1), 0.75, colors.HexColor("#cbd5e1")),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("TOPPADDING", (0, 0), (-1, -1), 10),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 10),
            ("LEFTPADDING", (0, 0), (-1, -1), 12),
            ("RIGHTPADDING", (0, 0), (-1, -1), 12),
        ]))
        story.append(t_info)
        story.append(Spacer(1, 16))

        # ─────────── 商品明细表 ───────────
        th_style = ParagraphStyle(
            "THStyle", fontSize=9.5, leading=12,
            textColor=colors.HexColor("#0f172a"), fontName=active_font,
        )
        th_right_style = ParagraphStyle(
            "THRightStyle", fontSize=9.5, leading=12,
            alignment=2, textColor=colors.HexColor("#0f172a"), fontName=active_font,
        )

        table_data = [[
            Paragraph(t["sku"], th_style),
            Paragraph(t["desc"], th_style),
            Paragraph(t["unit_price"], th_right_style),
            Paragraph(t["qty"], th_right_style),
            Paragraph(t["subtotal"], th_right_style),
            Paragraph(t["total_usd"], th_right_style),
        ]]

        td_style = ParagraphStyle(
            "TDStyle", fontSize=9.5, leading=13,
            textColor=colors.HexColor("#1e293b"), fontName=active_font,
        )
        td_right_style = ParagraphStyle(
            "TDRightStyle", fontSize=9.5, leading=13,
            alignment=2, textColor=colors.HexColor("#1e293b"), fontName=active_font,
        )

        for item in items:
            d_price = Decimal(str(item.price))
            d_qty = Decimal(str(item.quantity))
            subtotal = (d_price * d_qty).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)

            # 单语部署：商品名原样保留（历史中文名如存在，按原文打印，不静默截断）
            clean_name = item.name.strip() or f"Producto OEM {item.oem}"

            table_data.append([
                Paragraph(str(item.oem), td_style),
                Paragraph(clean_name, td_style),
                Paragraph(f"${d_price:.2f}", td_right_style),
                Paragraph(str(d_qty), td_right_style),
                Paragraph(f"${subtotal:.2f}", td_right_style),
                Paragraph(f"${subtotal:.2f}", td_right_style),
            ])

        t_items = Table(table_data, colWidths=[100, 170, 65, 45, 80, 80])
        t_items.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#eff6ff")),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
            ("TOPPADDING", (0, 0), (-1, -1), 8),
            ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#cbd5e1")),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f8fafc")]),
        ]))
        story.append(t_items)

        # ─────────── 底部合计 ───────────
        def draw_fixed_footer(canvas, document):
            canvas.saveState()
            total_left_style = ParagraphStyle(
                "TotalLeft", fontSize=11, leading=15,
                textColor=colors.HexColor("#0f172a"), fontName=active_font,
            )
            total_right_style = ParagraphStyle(
                "TotalRight", fontSize=11, leading=15,
                alignment=2, textColor=colors.HexColor("#059669"), fontName=active_font,
            )

            d_total_usd = Decimal(str(total_usd)).quantize(Decimal("0.01"))
            d_total_bs = Decimal(str(total_bs)).quantize(Decimal("0.01"))

            t_total = Table(
                [[
                    Paragraph(f"{t['total_usd']}: ${d_total_usd:.2f}", total_left_style),
                    Paragraph(f"{t['total_ves']}: Bs. {d_total_bs:,.2f}", total_right_style),
                ]],
                colWidths=[270, 270],
            )
            t_total.setStyle(TableStyle([
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("TOPPADDING", (0, 0), (-1, -1), 8),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
                ("LINEABOVE", (0, 0), (-1, -1), 1, colors.HexColor("#94a3b8")),
            ]))

            t_total.wrap(540, 100)
            t_total.drawOn(canvas, 36, 75)

            canvas.setFont(active_font, 8.5)
            canvas.setFillColor(colors.HexColor("#64748b"))
            canvas.drawCentredString(
                612 / 2.0, 50, t["thanks"].replace("{company}", company_name)
            )
            canvas.restoreState()

        doc.build(story, onFirstPage=draw_fixed_footer, onLaterPages=draw_fixed_footer)
    except Exception as e:
        print(f"Error al generar PDF: {e}")
