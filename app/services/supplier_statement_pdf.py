"""供应商对账单 PDF 生成 (ReportLab) - 专业版+多语言+定制字体"""

from zoneinfo import ZoneInfo
import io
from app.database import engine
from sqlmodel import Session
from datetime import datetime, timedelta
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, landscape
from reportlab.pdfgen import canvas as _canvas
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, BaseDocTemplate, PageTemplate, Frame, NextPageTemplate, PageBreak
from app.models import Supplier, SystemSettings, PurchaseOrder, SupplierPaymentRecord
from app.services.quotation_pdf import register_fonts, FONT_FAMILY

# 🌟 复用报价单的完美字体加载逻辑
register_fonts()
FONT_NAME = FONT_FAMILY

class _PagedCanvas(_canvas.Canvas):
    """两遍渲染，页脚写「Página x de y」。"""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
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
        self.saveState()
        self.setFont(FONT_FAMILY, 9)
        self.drawRightString(self._pagesize[0] - 30, 25, f"Página {self._pageNumber} de {total}")
        self.restoreState()



# 多语言字典

def _clean(value) -> str:
    """把占位符（-/N/A/None）当空值，避免单据上打印无意义的短横线。"""
    text = str(value or "").strip()
    return "" if text in ("-", "N/A", "None") else text

I18N = {
    "zh": {
        "title": "供应商往来对账单",
        "date": "生成日期",
        "company_info": "[公司信息]",
        "company_desc": "销售员: Elias | 公司电话: +58 271-0000000 | 地址: Valera, Estado Trujillo, Venezuela",
        "supplier_info": "[供应商档案]",
        "sup_name": "供应商名称",
        "sup_contact": "联系人",
        "sup_phone": "联系电话",
        "current_debt": "当前欠款 (USD)",
        "col_date": "日期",
        "col_type": "类型",
        "col_ref": "单号 / 备注",
        "col_amount": "金额 (USD)",
        "type_po": "采购收货",
        "type_pay": "付款",
        "summary": "合计",
        "footer": "如有疑问请联系业务员核对。"
    },
    "en": {
        "title": "Supplier Statement of Account",
        "date": "Date",
        "company_info": "[Company Info]",
        "company_desc": "Sales: Elias | Tel: +58 271-0000000 | Addr: Valera, Estado Trujillo, Venezuela",
        "supplier_info": "[Supplier Profile]",
        "sup_name": "Supplier Name",
        "sup_contact": "Contact Person",
        "sup_phone": "Phone",
        "current_debt": "Current Debt (USD)",
        "col_date": "Date",
        "col_type": "Type",
        "col_ref": "Ref / Note",
        "col_amount": "Amount (USD)",
        "type_po": "Purchase",
        "type_pay": "Payment",
        "summary": "Total",
        "footer": "Please contact us for any discrepancies."
    },
    "es": {
        "title": "Estado de Cuenta de Proveedor",
        "date": "Fecha",
        "company_info": "[Información de la Empresa]",
        "company_desc": "Vendedor: Elias | Tel: +58 271-0000000 | Dir: Valera, Estado Trujillo, Venezuela",
        "supplier_info": "[Perfil del Proveedor]",
        "sup_name": "Nombre del Proveedor",
        "sup_contact": "Contacto",
        "sup_phone": "Teléfono",
        "current_debt": "Deuda Actual (USD)",
        "col_date": "Fecha",
        "col_type": "Tipo",
        "col_ref": "Ref / Nota",
        "col_amount": "Monto (USD)",
        "type_po": "Compra",
        "type_pay": "Pago",
        "summary": "Total",
        "footer": "Contáctenos para cualquier discrepancia."
    }
}

def generate_supplier_statement(
    supplier: Supplier,
    orders: list[PurchaseOrder],
    payments: list[SupplierPaymentRecord],
    lang: str = "es",
    db_session=None,
) -> bytes:
    register_fonts()
    
    # 优先复用调用方 session，避免同事务内开新连接读到不一致数据
    if db_session is not None:
        settings = db_session.get(SystemSettings, 1)
    else:
        with Session(engine) as _s:
            settings = _s.get(SystemSettings, 1)
    
    company_name = settings.company_name if settings else "MI EMPRESA C.A"
    company_rif = _clean(settings.rif) if settings else "J-00000000-0"
    company_address = _clean(settings.address) if settings else "Valera, Estado Trujillo"
    company_phone = _clean(settings.phone) if settings else "+58 271-0000000"
    
    t = I18N.get(lang, I18N["en"])
    buffer = io.BytesIO()
    page_width, page_height = landscape(A4)
    
    styles = getSampleStyleSheet()
    title_style = ParagraphStyle('Title', parent=styles['Heading1'], fontName=FONT_NAME, fontSize=18, alignment=1, spaceAfter=5)
    normal_style = ParagraphStyle('Normal', parent=styles['Normal'], fontName=FONT_NAME, fontSize=9, leading=13)
    box_style = ParagraphStyle('BoxText', parent=normal_style, fontSize=9.5, leading=15, textColor=colors.HexColor("#334155"))
    
    # 账期比较统一用日期，避免数据库 datetime 的 aware/naive 差异影响逾期判断。
    today_ve = datetime.now(ZoneInfo('America/Caracas')).date()
    total_overdue = 0.0
    unpaid_pos = []
    for o in orders:
        if o.payment_status != "PAID":
            unpaid_pos.append(o)
            if o.due_date and o.due_date.date() < today_ve:
                total_overdue += (o.payable_amount_usd - o.paid_amount_usd)
                
    company_info_content = [
        Paragraph(f"<b>{company_name}</b>", ParagraphStyle('CName', parent=box_style, fontSize=11, textColor=colors.HexColor("#0f172a"))),
    ]
    if company_rif:
        company_info_content.append(Paragraph(f"RIF: {company_rif}", box_style))
    if company_address:
        company_info_content.append(Paragraph(f"Dir: {company_address}", box_style))
    if company_phone:
        company_info_content.append(Paragraph(f"Tel: {company_phone}", box_style))
    
    client_info_content = [
        Paragraph("<b>Datos del Proveedor</b>", ParagraphStyle('CTitle', parent=box_style, fontSize=10, textColor=colors.HexColor("#1e40af"))),
        Paragraph(f"<b>{supplier.name}</b>", box_style),
        Paragraph(f"<b>Contacto:</b> {supplier.contact_person or '-'}", box_style),
        Paragraph(f"<b>Teléfono:</b> {supplier.phone or '-'}", box_style),
    ]
    
    t_info = Table([[company_info_content, client_info_content]], colWidths=[391, 391])
    t_info.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#f8fafc")),
        ("BOX", (0, 0), (-1, -1), 0.75, colors.HexColor("#cbd5e1")),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("TOPPADDING", (0, 0), (-1, -1), 12),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 12),
        ("LEFTPADDING", (0, 0), (-1, -1), 15),
        ("RIGHTPADDING", (0, 0), (-1, -1), 15),
    ]))
    
    money_style = ParagraphStyle('Money', parent=normal_style, alignment=1, fontSize=14, leading=18)
    money_data = [
        [Paragraph(f"<b>Deuda Total:</b> <font color='#dc2626'><b>${supplier.debt_usd:,.2f}</b></font>", money_style),
         Paragraph(f"<b>Monto Vencido:</b> <font color='#dc2626'><b>${total_overdue:,.2f}</b></font>", money_style)]
    ]
    t_money = Table(money_data, colWidths=[391, 391])
    t_money.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#fef2f2")),
        ("BOX", (0, 0), (-1, -1), 1, colors.HexColor("#fecaca")),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("TOPPADDING", (0, 0), (-1, -1), 12),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 12),
    ]))

    _, h_info = t_info.wrapOn(None, 782, 200)
    _, h_money = t_money.wrapOn(None, 782, 200)
    header_height = h_info + h_money + 30
    
    th_style = ParagraphStyle('TH', parent=normal_style, textColor=colors.HexColor("#1e40af"), fontSize=9.5, leading=13)
    table_data = [[
        Paragraph("Nro. Orden", th_style),
        Paragraph("Fecha Emisión", th_style),
        Paragraph("Fecha Entrega", th_style),
        Paragraph("Vencimiento", th_style),
        Paragraph("Días Venc.", th_style),
        Paragraph("Total", th_style),
        Paragraph("Pagado", th_style),
        Paragraph("Pendiente", th_style)
    ]]
    
    row_style = ParagraphStyle('RowStyle', parent=normal_style, fontSize=9, leading=12)
    
    for o in unpaid_pos:
        payable_amt = o.payable_amount_usd
        unpaid_amt = payable_amt - o.paid_amount_usd
        due_date_str = o.due_date.strftime("%Y-%m-%d") if o.due_date else "-"
        created_str = o.created_at.strftime("%Y-%m-%d")
        received_str = o.received_at.strftime("%Y-%m-%d") if o.received_at else created_str
        
        dias_vencidos_str = "0"
        if o.due_date:
            days = (today_ve - o.due_date.date()).days
            if days > 0:
                dias_vencidos_str = f"<font color='red'><b>{days}</b></font>"
                
        table_data.append([
            Paragraph(o.po_no, row_style),
            Paragraph(created_str, row_style),
            Paragraph(received_str, row_style), 
            Paragraph(due_date_str, row_style),
            Paragraph(dias_vencidos_str, row_style),
            Paragraph(f"${payable_amt:,.2f}", row_style),
            Paragraph(f"${o.paid_amount_usd:,.2f}", row_style),
            Paragraph(f"<font color='red'><b>${unpaid_amt:,.2f}</b></font>", row_style)
        ])
        
    if not unpaid_pos:
        table_data.append([Paragraph("No hay facturas pendientes.", row_style), "", "", "", "", "", "", ""])
        
    t_items = Table(table_data, colWidths=[106, 95, 95, 100, 73, 95, 95, 123], repeatRows=1)
    t_items.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#eff6ff")),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
        ("TOPPADDING", (0, 0), (-1, -1), 8),
        ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#cbd5e1")),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f8fafc")]),
        ("ALIGN", (4, 0), (7, -1), "RIGHT"),
        ("ALIGN", (4, 1), (4, -1), "CENTER"),
    ]))

    doc = BaseDocTemplate(buffer, pagesize=landscape(A4), rightMargin=30, leftMargin=30, topMargin=30, bottomMargin=40)
    
    def draw_header_footer(canvas, doc):
        canvas.saveState()
        canvas.setFillColor(colors.gray)
        canvas.setFont(FONT_FAMILY, 9)
        canvas.drawCentredString(page_width / 2.0, 25, t["footer"])
        
        if doc.page > 1:
            canvas.setStrokeColor(colors.HexColor("#cbd5e1"))
            canvas.setLineWidth(0.5)
            canvas.line(30, page_height - 30, page_width - 30, page_height - 30)
            t_info.drawOn(canvas, 30, page_height - 30 - h_info - 10)
            t_money.drawOn(canvas, 30, page_height - 30 - h_info - h_money - 20)
        canvas.restoreState()

    frame_first = Frame(30, 40, page_width - 60, page_height - 70, id='first')
    frame_later = Frame(30, 40, page_width - 60, page_height - 70 - header_height - 20, id='later')

    doc.addPageTemplates([
        PageTemplate(id='First', frames=[frame_first], onPage=draw_header_footer),
        PageTemplate(id='Later', frames=[frame_later], onPage=draw_header_footer)
    ])
    
    elements = []
    elements.append(Paragraph("Estado de Cuenta de Proveedor", title_style))
    elements.append(Paragraph(f"Fecha de Emisión: {datetime.now(ZoneInfo('America/Caracas')).strftime('%Y-%m-%d %H:%M')}", ParagraphStyle('Center', parent=normal_style, alignment=1, textColor=colors.gray)))
    elements.append(Spacer(1, 15))
    elements.append(t_info)
    elements.append(Spacer(1, 10))
    elements.append(t_money)
    elements.append(Spacer(1, 20))
    elements.append(NextPageTemplate('Later'))
    elements.append(t_items)
    
    doc.build(elements, canvasmaker=_PagedCanvas)
    return buffer.getvalue()
