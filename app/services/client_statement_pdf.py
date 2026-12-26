"""客户对账单 PDF 生成 (ReportLab) - 专业版+多语言+定制字体"""

from zoneinfo import ZoneInfo
from xml.sax.saxutils import escape as xml_escape
from typing import Optional
import io
from app.models import SystemSettings
from app.database import engine
from sqlmodel import Session, select
from datetime import datetime
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, landscape
from reportlab.pdfgen import canvas as _canvas
from reportlab.platypus import BaseDocTemplate, PageTemplate, Frame, NextPageTemplate, PageBreak
from app.services.pdf_theme import BLOCK_BG, BOX_WIDTH, GRID_WIDTH, HEAD_BG, INK, INK_SOFT, LINE, MUTED, ZEBRA
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
from reportlab.lib import colors as _rl_colors
from app.services.print_templates import (
    column_custom_label,
    column_entry,
    column_order,
    column_visible,
    layout_blocks,
    layout_orientation,
    layout_settings,
    ORIENTATION_LANDSCAPE,
)
from app.models import Client, SystemSettings, Order, ClientPaymentRecord, OrderRefundRecord
from app.services.quotation_pdf import register_fonts, FONT_FAMILY

register_fonts()
FONT_NAME = FONT_FAMILY

class _PagedCanvas(_canvas.Canvas):
    """两遍渲染，页脚写「Página x de y」。"""

    def __init__(self, *args, show_page_numbers: bool = True, **kwargs):
        super().__init__(*args, **kwargs)
        self._show_page_numbers = show_page_numbers
        self._pages = []

    def showPage(self):
        self._pages.append(dict(self.__dict__))
        self._startPage()

    def save(self):
        total = len(self._pages)
        for state in self._pages:
            self.__dict__.update(state)
            self._draw_page_no(total)
            super().showPage()
        super().save()

    def _draw_page_no(self, total: int):
        if not self._show_page_numbers:
            return
        self.saveState()
        self.setFont(FONT_FAMILY, 9)
        self.drawRightString(self._pagesize[0] - 30, 42, f"Página {self._pageNumber} de {total}")
        self.restoreState()




def _clean(value) -> str:
    """把占位符（-/N/A/None）当空值，避免单据上打印无意义的短横线。"""
    text = str(value or "").strip()
    return "" if text in ("-", "N/A", "None") else text


DATE_FORMATS = ("YYYY-MM-DD", "DD/MM/YYYY", "DD-MM-YYYY")


def _format_date(value, date_format: str) -> str:
    if not value:
        return ""
    try:
        if date_format == "DD/MM/YYYY":
            return value.strftime("%d/%m/%Y")
        if date_format == "DD-MM-YYYY":
            return value.strftime("%d-%m-%Y")
    except Exception:
        return ""
    return value.strftime("%Y-%m-%d")


def _format_issue_datetime(value, date_format: str) -> str:
    clock = value.strftime("%H:%M")
    return f"{_format_date(value, date_format)} {clock}"


def _refund_debt_by_order(session: Session, orders: list[Order]) -> dict[int, float]:
    """已退款冲减的欠款额（按订单汇总 reversed_debt_usd）。"""
    order_ids = [o.id for o in orders if o.id is not None]
    if not order_ids:
        return {}
    result: dict[int, float] = {}
    for record in session.exec(
        select(OrderRefundRecord).where(OrderRefundRecord.order_id.in_(order_ids))
    ).all():
        result[record.order_id] = result.get(record.order_id, 0.0) + float(
            record.reversed_debt_usd or 0.0
        )
    return result


I18N = {
    "en": {
        "title": "Client Statement of Account",
        "date": "Date",
        "company_info": "[Company Info]",
        "company_desc": "Sales: Elias | Tel: +58 271-0000000 | Addr: Valera, Estado Trujillo, Venezuela",
        "client_info": "[Client Profile]",
        "c_name": "Client Name",
        "c_store": "Store / Note",
        "c_phone": "Phone",
        "c_rif": "ID / RIF",
        "current_debt": "Current Debt (USD)",
        "col_date": "Date",
        "col_type": "Type",
        "col_ref": "Ref / Note",
        "col_amount": "Amount (USD)",
        "type_order": "Purchase",
        "type_pay": "Payment",
        "summary": "Total",
        "footer": "Please contact us for any discrepancies."
    },
    "es": {
        "title": "Estado de Cuenta de Cliente",
        "date": "Fecha",
        "company_info": "[Información de la Empresa]",
        "company_desc": "Vendedor: Elias | Tel: +58 271-0000000 | Dir: Valera, Estado Trujillo, Venezuela",
        "client_info": "[Perfil del Cliente]",
        "c_name": "Nombre del Cliente",
        "c_store": "Tienda / Nota",
        "c_phone": "Teléfono",
        "c_rif": "Cédula / RIF",
        "current_debt": "Deuda Actual (USD)",
        "col_date": "Fecha",
        "col_type": "Tipo",
        "col_ref": "Ref / Nota",
        "col_amount": "Monto (USD)",
        "type_order": "Compra",
        "type_pay": "Pago",
        "summary": "Total",
        "footer": "Contáctenos para cualquier discrepancia."
    }
}

def generate_client_statement(
    client: Client,
    orders: list[Order],
    payments: list[ClientPaymentRecord],
    lang: str = "es",
    db_session=None,
    layout: Optional[dict] = None,
) -> bytes:
    register_fonts()
    
    # 优先复用调用方的 session（避免同事务内开新连接读到不一致的数据）
    if db_session is not None:
        settings = db_session.get(SystemSettings, 1)
        refund_debt = _refund_debt_by_order(db_session, orders)
    else:
        with Session(engine) as _s:
            settings = _s.get(SystemSettings, 1)
            refund_debt = _refund_debt_by_order(_s, orders)
    
    company_name = settings.company_name if settings else ""
    company_rif = _clean(settings.rif) if settings else ""
    company_address = _clean(settings.address) if settings else "Valera, Estado Trujillo"
    company_phone = _clean(settings.phone) if settings else "+58 271-0000000"
    
    t = I18N.get(lang, I18N["en"])
    buffer = io.BytesIO()

    # 模板（layout）生效时按模板开关与顺序出块；layout=None 走改造前的旧版式。
    blocks = layout_blocks(layout)
    items_opts = None
    show_total_debt = show_overdue = True
    show_page_numbers = True
    show_client_address = show_client_phone = True
    highlight_overdue = True
    title_text = ""
    date_format = "YYYY-MM-DD"
    if blocks is None:
        show_party_company = show_party_client = True
        show_totals_block = show_items_block = True
        show_footer_block = True
        show_title = show_date = True
        footer_text = t["footer"]
        title_color_hex = ""
        block_order = ["header", "parties", "totals", "items"]
    else:
        parties_opts = blocks.get("parties") or {}
        show_party_company = "parties" in blocks and bool(parties_opts.get("show_company", True))
        show_party_client = "parties" in blocks and bool(parties_opts.get("show_client", True))
        show_client_address = bool(parties_opts.get("show_client_address", True))
        show_client_phone = bool(parties_opts.get("show_client_phone", True))
        totals_opts = blocks.get("totals") or {}
        show_total_debt = "totals" in blocks and bool(totals_opts.get("show_total_debt", True))
        show_overdue = "totals" in blocks and bool(totals_opts.get("show_overdue", True))
        show_totals_block = "totals" in blocks and (show_total_debt or show_overdue)
        show_items_block = "items" in blocks
        if show_items_block:
            items_opts = blocks.get("items") or {}
            highlight_overdue = bool(items_opts.get("highlight_overdue", True))
        show_footer_block = "footer" in blocks
        footer_opts = blocks.get("footer") or {}
        footer_text = str(footer_opts.get("text") or "").strip() or t["footer"]
        show_page_numbers = "footer" in blocks and bool(footer_opts.get("show_page_numbers", True))
        header_opts = blocks.get("header") or {}
        show_title = "header" in blocks and bool(header_opts.get("show_title", True))
        show_date = "header" in blocks and bool(header_opts.get("show_date", True))
        title_color_hex = str(header_opts.get("title_color") or "").strip()
        title_text = str(header_opts.get("title_text") or "").strip()
        fmt = str(header_opts.get("date_format") or "YYYY-MM-DD").strip()
        date_format = fmt if fmt in DATE_FORMATS else "YYYY-MM-DD"
        block_order = [
            str(b.get("type") or "")
            for b in (layout or {}).get("blocks") or []
            if isinstance(b, dict) and b.get("enabled")
        ]
    
    is_landscape = layout_orientation(layout, "client_statement") == ORIENTATION_LANDSCAPE
    page_width, page_height = landscape(A4) if is_landscape else A4
    content_width = page_width - 60
    
    styles = getSampleStyleSheet()
    title_style = ParagraphStyle('Title', parent=styles['Heading1'], fontName=FONT_FAMILY, fontSize=18, alignment=1, spaceAfter=5)
    if title_color_hex:
        try:
            title_style = ParagraphStyle('Title', parent=title_style, textColor=_rl_colors.HexColor(title_color_hex))
        except Exception:
            pass
    normal_style = ParagraphStyle('Normal', parent=styles['Normal'], fontName=FONT_FAMILY, fontSize=9, leading=13)
    box_style = ParagraphStyle('BoxText', parent=normal_style, fontSize=9.5, leading=15, textColor=INK_SOFT)
    
    today_ve = datetime.now(ZoneInfo('America/Caracas')).date()
    total_overdue = 0.0
    unpaid_orders = []
    for o in orders:
        # 与账龄/未付单接口同口径：整单退款单关闭，部分退款先冲欠款。
        if (o.status or "").upper() in ("REFUNDED", "CANCELLED"):
            continue
        if (o.payment_status or "").upper() == "PAID":
            continue
        unpaid_amt = round(
            float(o.total_usd or 0.0)
            - float(o.paid_amount_usd or 0.0)
            - float(refund_debt.get(o.id, 0.0)),
            2,
        )
        if unpaid_amt <= 0.009:
            continue
        unpaid_orders.append((o, unpaid_amt))
        if o.due_date and o.due_date.date() < today_ve:
            total_overdue += unpaid_amt
                
    company_info_content = [
        Paragraph(f"<b>{company_name}</b>", ParagraphStyle('CName', parent=box_style, fontSize=11, textColor=INK)),
    ]
    if company_rif:
        company_info_content.append(Paragraph(f"RIF: {company_rif}", box_style))
    if company_address:
        company_info_content.append(Paragraph(f"Dir: {company_address}", box_style))
    if company_phone:
        company_info_content.append(Paragraph(f"Tel: {company_phone}", box_style))
    
    client_info_content = [
        Paragraph("<b>Datos del Cliente</b>", ParagraphStyle('CTitle', parent=box_style, fontSize=10, textColor=INK)),
        Paragraph(f"<b>Código:</b> {client.client_code or '-'}", box_style),
        Paragraph(f"<b>Cliente/Tienda:</b> {client.store_name or client.name}", box_style),
        Paragraph(f"<b>RIF:</b> {client.rif_or_cedula or '-'}", box_style),
    ]
    if show_client_address:
        client_info_content.append(Paragraph(f"<b>Dirección:</b> {client.address or '-'}", box_style))
    if show_client_phone:
        client_info_content.append(Paragraph(f"<b>Teléfono:</b> {client.phone or '-'}", box_style))
    
    t_info = Table(
        [[company_info_content if show_party_company else "", client_info_content if show_party_client else ""]],
        colWidths=[content_width / 2, content_width / 2],
    )
    t_info.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), HEAD_BG),
        ("BOX", (0, 0), (-1, -1), BOX_WIDTH, LINE),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("TOPPADDING", (0, 0), (-1, -1), 12),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 12),
        ("LEFTPADDING", (0, 0), (-1, -1), 15),
        ("RIGHTPADDING", (0, 0), (-1, -1), 15),
    ]))
    
    money_style = ParagraphStyle('Money', parent=normal_style, alignment=1, fontSize=14, leading=18)
    money_cells = []
    if show_total_debt:
        money_cells.append(Paragraph(f"<b>Deuda Total:</b> <font color='#dc2626'><b>{client.debt:,.2f}</b></font>", money_style))
    if show_overdue:
        money_cells.append(Paragraph(f"<b>Monto Vencido:</b> <font color='#dc2626'><b>{total_overdue:,.2f}</b></font>", money_style))
    money_widths = [content_width / max(len(money_cells), 1)] * max(len(money_cells), 1)
    t_money = Table([money_cells or [""]], colWidths=money_widths)
    t_money.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), BLOCK_BG),
        ("BOX", (0, 0), (-1, -1), BOX_WIDTH, LINE),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("TOPPADDING", (0, 0), (-1, -1), 12),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 12),
    ]))

    _, h_info = t_info.wrapOn(None, content_width, 200)
    _, h_money = t_money.wrapOn(None, content_width, 200)
    
    th_style = ParagraphStyle('TH', parent=normal_style, textColor=INK, fontSize=9.5, leading=13)
    row_style = ParagraphStyle('RowStyle', parent=normal_style, fontSize=9, leading=12)

    col_specs = [
        {"key": "order_no", "label": "Nro.<br/>Orden", "width": 115, "align": "left", "render": lambda o, unpaid, days: Paragraph(o.order_no, row_style)},
        {"key": "date", "label": "Fecha<br/>Emisión", "width": 100, "align": "left", "render": lambda o, unpaid, days: Paragraph(_format_date(o.created_at, date_format), row_style)},
        {"key": "due_date", "label": "Vencimiento", "width": 100, "align": "left", "render": lambda o, unpaid, days: Paragraph(_format_date(o.due_date, date_format) if o.due_date else "-", row_style)},
        {"key": "days_overdue", "label": "Días<br/>Vencidos", "width": 80, "align": "left", "render": lambda o, unpaid, days: Paragraph(days, row_style)},
        {"key": "total", "label": "Total", "width": 120, "align": "right", "render": lambda o, unpaid, days: Paragraph(f"{o.total_usd:,.2f}", row_style)},
        {"key": "paid", "label": "Pagado", "width": 120, "align": "right", "render": lambda o, unpaid, days: Paragraph(f"{o.paid_amount_usd:,.2f}", row_style)},
        {"key": "pending", "label": "Pendiente", "width": 147, "align": "right", "render": lambda o, unpaid, days: Paragraph(f"<font color='red'><b>{unpaid:,.2f}</b></font>", row_style)},
    ]
    opts_for_cols = items_opts or {}
    order = column_order(opts_for_cols)
    active_cols = []
    for spec in col_specs:
        if not column_visible(opts_for_cols, spec["key"]):
            continue
        entry = column_entry(opts_for_cols, spec["key"])
        custom_align = str(entry.get("align") or "auto")
        custom_width = entry.get("width") if isinstance(entry, dict) else 0
        custom_label = column_custom_label(opts_for_cols, spec["key"])
        label = xml_escape(custom_label) if custom_label else spec["label"]
        active_cols.append({
            **spec,
            "label": label,
            "align": custom_align if custom_align in ("left", "center", "right") else spec["align"],
            "width": float(custom_width) if isinstance(custom_width, int) and custom_width > 0 else spec["width"] * 100.0 / 782.0,
        })
    if order:
        active_cols.sort(key=lambda c: (order.get(c["key"], 10_000), col_specs.index(next(x for x in col_specs if x["key"] == c["key"]))))
    if not active_cols:
        active_cols = [{**spec, "width": spec["width"]} for spec in col_specs]
    total_ratio = sum(c["width"] for c in active_cols) or 1
    col_widths = [content_width * c["width"] / total_ratio for c in active_cols]
    table_data = [[Paragraph(c["label"], th_style) for c in active_cols]]
    for o, unpaid_amt in unpaid_orders:
        dias_vencidos_str = "0"
        if o.due_date:
            days = (today_ve - o.due_date.date()).days
            if days > 0:
                if highlight_overdue:
                    dias_vencidos_str = f"<font color='red'><b>{days}</b></font>"
                else:
                    dias_vencidos_str = str(days)
        table_data.append([c["render"](o, unpaid_amt, dias_vencidos_str) for c in active_cols])
    if not unpaid_orders:
        table_data.append([Paragraph("No hay facturas pendientes.", row_style)] + [""] * (len(active_cols) - 1))

    align_cmds = []
    for idx, c in enumerate(active_cols):
        if c["align"] in ("left", "center", "right"):
            align_cmds.append(("ALIGN", (idx, 0), (idx, -1), c["align"].upper()))
    t_items = Table(table_data, colWidths=col_widths, repeatRows=1)
    t_items.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), HEAD_BG),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
        ("TOPPADDING", (0, 0), (-1, -1), 8),
        ("GRID", (0, 0), (-1, -1), GRID_WIDTH, LINE),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, ZEBRA]),
        *align_cmds,
    ]))

    # 计算 Header 的总高度 (用于在第二页及以后留出空间)
    _, h_info = t_info.wrapOn(None, content_width, 200)
    _, h_money = t_money.wrapOn(None, content_width, 200) if show_totals_block else (0, 0)
    header_height = h_info + (h_money + 30 if show_totals_block else 10)

    doc = BaseDocTemplate(buffer, pagesize=(page_width, page_height), rightMargin=30, leftMargin=30, topMargin=30, bottomMargin=58)
    
    def draw_header_footer(canvas, doc):
        canvas.saveState()
        if show_footer_block:
            canvas.setFillColor(MUTED)
            canvas.setFont(FONT_FAMILY, 9)
            canvas.drawCentredString(page_width / 2.0, 42, footer_text)
        # 页码放在右下角
        
        if doc.page > 1:
            canvas.setStrokeColor(LINE)
            canvas.setLineWidth(0.5)
            canvas.line(30, page_height - 30, page_width - 30, page_height - 30)

            t_info.drawOn(canvas, 30, page_height - 30 - h_info - 10)
            t_money.drawOn(canvas, 30, page_height - 30 - h_info - h_money - 20)

        canvas.restoreState()

    frame_first = Frame(30, 58, page_width - 60, page_height - 88, id='first')
    frame_later = Frame(30, 58, page_width - 60, page_height - 88 - header_height - 20, id='later')

    doc.addPageTemplates([
        PageTemplate(id='First', frames=[frame_first], onPage=draw_header_footer),
        PageTemplate(id='Later', frames=[frame_later], onPage=draw_header_footer)
    ])
    
    elements = []
    issued_at = Paragraph(
        f"Fecha de Emisión: {_format_issue_datetime(datetime.now(ZoneInfo('America/Caracas')), date_format)}",
        ParagraphStyle('Center', parent=normal_style, alignment=1, textColor=MUTED),
    )
    for block_type in block_order:
        if block_type == "header":
            if show_title:
                elements.append(Paragraph(title_text or "Estado de Cuenta de Cobro", title_style))
            if show_date:
                elements.append(issued_at)
            if show_title or show_date:
                elements.append(Spacer(1, 15))
        elif block_type == "parties":
            elements.append(t_info)
            elements.append(Spacer(1, 10))
        elif block_type == "totals" and show_totals_block:
            if any(money_cells):
                elements.append(t_money)
                elements.append(Spacer(1, 20))
        elif block_type == "items" and show_items_block:
            elements.append(NextPageTemplate('Later'))
            elements.append(t_items)

    doc.build(elements, canvasmaker=lambda *a, **kw: _PagedCanvas(*a, show_page_numbers=show_page_numbers, **kw))
    data = buffer.getvalue()
    copies = layout_settings(layout)["copies"]
    if copies <= 1:
        return data
    import fitz

    src = fitz.open(stream=data, filetype="pdf")
    out = fitz.open()
    try:
        for _ in range(copies):
            out.insert_pdf(src)
        return out.tobytes()
    finally:
        src.close()
        out.close()
