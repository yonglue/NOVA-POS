"""统一导出规格：字段、三语表头、CSV / XLSX 渲染。

设计原则：
- 一份 SPEC 定义实体字段，表头随导出语言切换；
- Código / 电话 / RIF 等识别码强制文本格式，避免 Excel 吃掉前导零；
- 空数据也返回只带表头的文件，不抛 400；
- XLSX 带表头样式、冻结首行、自动筛选、列宽、金额/整数格式。
"""

from __future__ import annotations

import csv
import io
from datetime import date, datetime
from typing import Iterable, Sequence
from xml.sax.saxutils import escape as xml_escape

from fastapi.responses import StreamingResponse
from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

SUPPORTED_LANGS = ("es", "zh", "en")
LANG_TAG = {"es": "ES", "zh": "ZH", "en": "EN"}


def normalize_lang(lang: str | None) -> str:
    value = (lang or "es").strip().lower()[:2]
    return value if value in SUPPORTED_LANGS else "es"


# key, es, zh, en, kind, width
SPEC: dict[str, list[tuple[str, str, str, str, str, int]]] = {
    "parts": [
        ("oem", "Código", "编码", "Code", "code", 20),
        ("internal_code", "Código interno", "内部编码", "Internal Code", "code", 18),
        ("name", "Nombre", "商品名称", "Name", "text", 32),
        ("brand", "Marca", "品牌", "Brand", "text", 16),
        ("category", "Categoría", "分类", "Category", "text", 16),
        ("stock", "Stock", "库存", "Stock", "int", 10),
        ("price", "Precio Venta (USD)", "零售价 (USD)", "Retail Price (USD)", "money", 16),
        ("cost_price", "Precio Compra (USD)", "成本价 (USD)", "Cost Price (USD)", "money", 16),
        ("mayorista_price", "Precio Mayor 1 (USD)", "批发价 1 (USD)", "Wholesale 1 Price (USD)", "money", 18),
        ("taller_price", "Precio Mayor 2 (USD)", "批发价 2 (USD)", "Wholesale 2 Price (USD)", "money", 18),
        ("mayor3_price", "Precio Mayor 3 (USD)", "批发价 3 (USD)", "Wholesale 3 Price (USD)", "money", 18),
        ("tax_rate", "IVA (%)", "税率 (%)", "Tax Rate (%)", "pct", 12),
        ("base_unit", "Unidad de venta", "销售单位", "Sale Unit", "text", 16),
        ("packaging_unit", "Empaque", "包装", "Packaging", "text", 14),
        ("packaging_qty", "Unidades por empaque", "每包装数量", "Units per Package", "int", 18),
        ("bin_location", "Ubicación", "货位", "Location", "text", 14),
        ("cross_references", "Referencia cruzada", "交叉参考", "Cross References", "text", 28),
        ("min_stock", "Punto de reposición", "补货线", "Reorder Point", "int", 18),
        ("max_stock", "Stock máximo", "最大库存", "Max Stock", "int", 14),
        ("is_active", "Activo", "启用", "Active", "bool", 10),
    ],
    "low_stock": [
        ("oem", "Código", "编码", "Code", "code", 20),
        ("name", "Nombre", "商品名称", "Name", "text", 34),
        ("brand", "Marca", "品牌", "Brand", "text", 16),
        ("category", "Categoría", "分类", "Category", "text", 16),
        ("stock", "Stock actual", "当前库存", "Current Stock", "int", 12),
        ("min_stock", "Punto de reposición", "补货线", "Reorder Point", "int", 18),
        ("suggested_qty", "Cant. sugerida", "建议补货量", "Suggested Qty", "int", 16),
        ("bin_location", "Ubicación", "货位", "Location", "text", 14),
    ],
    "low_stock_cost": [
        ("oem", "Código", "编码", "Code", "code", 20),
        ("name", "Nombre", "商品名称", "Name", "text", 34),
        ("brand", "Marca", "品牌", "Brand", "text", 16),
        ("category", "Categoría", "分类", "Category", "text", 16),
        ("stock", "Stock actual", "当前库存", "Current Stock", "int", 12),
        ("min_stock", "Punto de reposición", "补货线", "Reorder Point", "int", 18),
        ("suggested_qty", "Cant. sugerida", "建议补货量", "Suggested Qty", "int", 16),
        ("cost_price", "Último costo (USD)", "最近成本 (USD)", "Last Cost (USD)", "money", 16),
        ("estimated_cost", "Costo estimado (USD)", "预估采购成本 (USD)", "Estimated Cost (USD)", "money", 18),
        ("bin_location", "Ubicación", "货位", "Location", "text", 14),
    ],
    "clients": [
        ("client_code", "Código", "客户编号", "Code", "code", 14),
        ("name", "Nombre", "客户名称", "Name", "text", 30),
        ("store_name", "Tienda", "门店", "Store", "text", 24),
        ("phone", "Teléfono", "电话", "Phone", "code", 18),
        ("address", "Dirección", "地址", "Address", "text", 34),
        ("rif_or_cedula", "RIF/Cédula", "RIF/证件号", "RIF/ID", "code", 18),
        ("client_type", "Tipo", "类型", "Type", "client_type", 14),
        ("discount_percent", "Descuento (%)", "客户折扣 (%)", "Discount (%)", "number", 14),
        ("debt", "Deuda (USD)", "欠款 (USD)", "Debt (USD)", "money", 16),
        ("credit_limit", "Límite de crédito (USD)", "信用额度 (USD)", "Credit Limit (USD)", "money", 20),
        ("is_special_taxpayer", "Contribuyente especial", "特殊纳税人", "Special Taxpayer", "bool", 20),
        ("tax_agent_type", "Condición fiscal", "税务身份", "Tax Status", "text", 20),
        ("spe_valid_until", "Vigencia SPE", "SPE 有效期", "SPE Valid Until", "date", 16),
        ("notes", "Notas", "备注", "Notes", "text", 28),
    ],
    "transactions": [
        ("id", "N° Documento", "单据号", "Document No.", "int", 14),
        ("timestamp", "Fecha", "时间", "Date", "date", 20),
        ("part_oem", "Código", "编码", "Code", "code", 18),
        ("part_name", "Nombre", "商品名称", "Name", "text", 28),
        ("type", "Tipo Operación", "操作类型", "Operation", "tx_type", 16),
        ("quantity", "Cantidad", "数量", "Quantity", "int", 10),
        ("unit_price", "Precio Unit. (USD)", "单价 (USD)", "Unit Price (USD)", "money", 16),
        ("total_amount", "Total (USD)", "总额 (USD)", "Total (USD)", "money", 16),
        ("customer_or_supplier", "Cliente/Proveedor", "客户/供应商", "Customer/Supplier", "text", 26),
        ("reason", "Nota", "备注", "Note", "text", 26),
        ("operator", "Operador", "操作员", "Operator", "text", 16),
    ],
    "transactions_in": [
        ("id", "N° Documento", "单据号", "Document No.", "int", 14),
        ("timestamp", "Fecha", "时间", "Date", "date", 20),
        ("part_oem", "Código", "编码", "Code", "code", 18),
        ("part_name", "Nombre", "商品名称", "Name", "text", 28),
        ("quantity", "Cantidad", "数量", "Quantity", "int", 10),
        ("unit_price", "Precio Unit. (USD)", "单价 (USD)", "Unit Price (USD)", "money", 16),
        ("total_amount", "Total (USD)", "总额 (USD)", "Total (USD)", "money", 16),
        ("customer_or_supplier", "Cliente/Proveedor", "客户/供应商", "Customer/Supplier", "text", 26),
        ("reason", "Nota", "备注", "Note", "text", 26),
        ("operator", "Operador", "操作员", "Operator", "text", 16),
    ],
    "transactions_out": [
        ("id", "N° Documento", "单据号", "Document No.", "int", 14),
        ("timestamp", "Fecha", "时间", "Date", "date", 20),
        ("part_oem", "Código", "编码", "Code", "code", 18),
        ("part_name", "Nombre", "商品名称", "Name", "text", 28),
        ("quantity", "Cantidad", "数量", "Quantity", "int", 10),
        ("unit_price", "Precio Unit. (USD)", "单价 (USD)", "Unit Price (USD)", "money", 16),
        ("total_amount", "Total (USD)", "总额 (USD)", "Total (USD)", "money", 16),
        ("customer_or_supplier", "Cliente/Proveedor", "客户/供应商", "Customer/Supplier", "text", 26),
        ("reason", "Nota", "备注", "Note", "text", 26),
        ("operator", "Operador", "操作员", "Operator", "text", 16),
    ],
    "audit_logs": [
        ("id", "ID", "ID", "ID", "int", 8),
        ("username", "Usuario", "用户", "User", "text", 18),
        ("role", "Rol", "角色", "Role", "text", 14),
        ("action", "Acción", "动作", "Action", "text", 26),
        ("ip_address", "IP", "IP", "IP", "text", 16),
        ("details", "Detalle", "详情", "Details", "text", 60),
        ("created_at", "Fecha", "时间", "Date", "date", 20),
    ],
    "quotations": [
        ("quotation_no", "N° Cotización", "报价单号", "Quotation No.", "code", 18),
        ("timestamp", "Fecha", "日期", "Date", "date", 20),
        ("client_name", "Cliente", "客户", "Client", "text", 28),
        ("total_usd", "Total (USD)", "总额 (USD)", "Total (USD)", "money", 16),
        ("total_bs", "Total (Bs.)", "总额 (Bs.)", "Total (Bs.)", "money", 18),
        ("bcv_rate", "Tasa BCV", "BCV 汇率", "BCV Rate", "money", 14),
    ],
    "client_movements": [
        ("date", "Fecha", "日期", "Date", "date", 12),
        ("client_name", "Cliente", "客户", "Client", "text", 28),
        ("type", "Tipo", "类型", "Type", "movement_type", 17),
        ("status", "Estado", "状态", "Status", "movement_status", 12),
        ("reference", "Documento", "单据", "Document", "code", 18),
        ("amount_usd", "Monto (USD)", "金额（USD）", "Amount (USD)", "money", 15),
        ("bcv_rate", "Tasa", "汇率", "Rate", "number", 12),
        ("method", "Método", "方式", "Method", "text", 16),
        ("operator", "Operador", "操作员", "Operator", "text", 14),
        ("received", "Recibido", "实收", "Received", "text", 18),
        ("change_usd", "Vuelto (USD)", "找零（USD）", "Change (USD)", "money", 13),
        ("applied_invoices", "Facturas aplicadas", "冲抵单据", "Applied Invoices", "text", 28),
        ("void_detail", "Anulación", "作废信息", "Void Details", "text", 24),
        ("notes", "Notas", "备注", "Notes", "text", 26),
    ],
}

TITLE = {
    "parts": {"es": "Catálogo de Productos", "zh": "商品目录", "en": "Product Catalog"},
    "low_stock": {"es": "Productos bajo stock", "zh": "低库存商品", "en": "Low Stock Items"},
    "low_stock_cost": {
        "es": "Productos bajo stock (con costo)",
        "zh": "低库存商品（含成本）",
        "en": "Low Stock Items (with cost)",
    },
    "clients": {"es": "Directorio de Clientes", "zh": "客户名录", "en": "Client Directory"},
    "transactions": {"es": "Movimientos de Inventario", "zh": "库存流水", "en": "Inventory Movements"},
    "transactions_in": {"es": "Entradas de Inventario", "zh": "入库流水", "en": "Inventory Receipts"},
    "transactions_out": {"es": "Salidas de Inventario", "zh": "出库流水", "en": "Inventory Issues"},
    "audit_logs": {"es": "Registro de Auditoría", "zh": "审计日志", "en": "Audit Log"},
    "quotations": {"es": "Cotizaciones", "zh": "报价单", "en": "Quotations"},
    "client_movements": {
        "es": "Movimientos de Cuentas por Cobrar",
        "zh": "客户收款流水",
        "en": "Accounts Receivable Movements",
    },
}
FILE_BASE = {
    "parts": "TOS_Parts",
    "low_stock": "TOS_LowStock",
    "low_stock_cost": "TOS_LowStockCost",
    "clients": "TOS_Clients",
    "transactions": "TOS_Transactions",
    "transactions_in": "TOS_InventoryIn",
    "transactions_out": "TOS_InventoryOut",
    "audit_logs": "TOS_AuditLogs",
    "quotations": "TOS_Quotations",
    "client_movements": "TOS_ClientMovements",
}

TX_TYPE_LABEL = {
    "IN": {"es": "Entrada", "zh": "入库", "en": "In"},
    "OUT": {"es": "Salida", "zh": "出库", "en": "Out"},
    "PURCHASE_RECEIVE": {"es": "Recepción de compra", "zh": "采购入库", "en": "Purchase Receipt"},
}
CLIENT_TYPE_LABEL = {
    "Normal": {"es": "Normal", "zh": "正常", "en": "Normal"},
    "Regular": {"es": "Normal", "zh": "正常", "en": "Normal"},
    "Mayor 1": {"es": "Mayor 1", "zh": "批发 1", "en": "Wholesale 1"},
    "Mayorista": {"es": "Mayor 1", "zh": "批发 1", "en": "Wholesale 1"},
    "Mayor 2": {"es": "Mayor 2", "zh": "批发 2", "en": "Wholesale 2"},
    "Especial": {"es": "Mayor 2", "zh": "批发 2", "en": "Wholesale 2"},
    "Taller": {"es": "Mayor 2", "zh": "批发 2", "en": "Wholesale 2"},
    "Mayor 3": {"es": "Mayor 3", "zh": "批发 3", "en": "Wholesale 3"},
}
MOVEMENT_TYPE_LABEL = {
    "ORDER_CHARGE": {"es": "Factura fiada", "zh": "赊账开票", "en": "Credit invoice"},
    "POS_PAYMENT": {"es": "Pago al vender", "zh": "下单已付", "en": "Paid at sale"},
    "CLIENT_REPAYMENT": {"es": "Cobro", "zh": "收款", "en": "Collection"},
    "ORDER_REFUND": {"es": "Devolución", "zh": "退款", "en": "Refund"},
}
MOVEMENT_STATUS_LABEL = {
    "ACTIVE": {"es": "Activo", "zh": "有效", "en": "Active"},
    "VOIDED": {"es": "Anulado", "zh": "已作废", "en": "Voided"},
}


def _headers(entity: str, lang: str) -> list[str]:
    return [col[1 + SUPPORTED_LANGS.index(lang)] for col in SPEC[entity]]


def _kinds(entity: str) -> list[str]:
    return [col[4] for col in SPEC[entity]]


def _widths(entity: str) -> list[int]:
    return [col[5] for col in SPEC[entity]]


def _fmt_value(kind: str, value, lang: str):
    if value is None:
        return ""
    if kind == "bool":
        yes = {"es": "Sí", "zh": "是", "en": "Yes"}[lang]
        no = {"es": "No", "zh": "否", "en": "No"}[lang]
        return yes if value else no
    if kind == "tx_type":
        return TX_TYPE_LABEL.get(str(value), {}).get(lang, str(value))
    if kind == "client_type":
        return CLIENT_TYPE_LABEL.get(str(value), {}).get(lang, str(value))
    if kind == "movement_type":
        return MOVEMENT_TYPE_LABEL.get(str(value), {}).get(lang, str(value))
    if kind == "movement_status":
        return MOVEMENT_STATUS_LABEL.get(str(value), {}).get(lang, str(value))
    if kind == "pct":
        try:
            return round(float(value) * 100, 2)
        except (TypeError, ValueError):
            return ""
    if kind == "date" and hasattr(value, "strftime"):
        return value.strftime("%Y-%m-%d %H:%M")
    return value


def _filename(entity: str, lang: str, fmt: str) -> str:
    suffix = fmt if fmt in {"xlsx", "csv", "pdf"} else "csv"
    return f"{FILE_BASE[entity]}_{date.today().isoformat()}_{LANG_TAG[lang]}.{suffix}"


def _csv_bytes(headers: Sequence[str], rows: Iterable[Sequence]) -> bytes:
    output = io.StringIO()
    output.write("\ufeff")  # UTF-8 BOM：Windows Excel 打开不乱码
    writer = csv.writer(output)
    writer.writerow(headers)
    for row in rows:
        safe = []
        for cell in row:
            if isinstance(cell, str) and cell.startswith(("=", "+", "-", "@")):
                safe.append("'" + cell)  # 防 CSV 公式注入
            else:
                safe.append(cell)
        writer.writerow(safe)
    return output.getvalue().encode("utf-8")


def _xlsx_bytes(entity: str, lang: str, headers: Sequence[str], rows: Sequence[Sequence],
                 summary: Sequence[tuple[str, str, object]] | None = None) -> bytes:
    wb = Workbook()
    ws = wb.active
    ws.title = TITLE[entity][lang][:31]

    header_fill = PatternFill(start_color="1E293B", end_color="1E293B", fill_type="solid")
    header_font = Font(color="FFFFFF", bold=True)
    center = Alignment(horizontal="center", vertical="center")

    ws.append(list(headers))
    for cell in ws[1]:
        cell.fill = header_fill
        cell.font = header_font
        cell.alignment = center

    kinds = _kinds(entity)
    for idx, width in enumerate(_widths(entity), 1):
        ws.column_dimensions[get_column_letter(idx)].width = width

    for row in rows:
        ws.append(list(row))

    # 单元格格式与对齐：识别码强制文本、金额两位小数右对齐、整数/日期/状态居中、文本左对齐
    money_fmt = '#,##0.00'
    left_align = Alignment(horizontal="left", vertical="center")
    right_align = Alignment(horizontal="right", vertical="center")
    center_align = Alignment(horizontal="center", vertical="center")
    for col_idx, kind in enumerate(kinds, 1):
        letter = get_column_letter(col_idx)
        if kind in ("money", "pct", "number"):
            align = right_align
        elif kind in ("code", "int", "date", "bool", "tx_type", "client_type", "movement_type", "movement_status"):
            align = center_align
        else:
            align = left_align
        for row_idx in range(2, ws.max_row + 1):
            cell = ws[f"{letter}{row_idx}"]
            cell.alignment = align
            if kind == "code":
                cell.number_format = "@"
            elif kind == "money":
                cell.number_format = money_fmt
            elif kind in ("int", "pct"):
                cell.number_format = "0" if kind == "int" else '0.00"%"'


    ws.freeze_panes = "A2"
    ws.auto_filter.ref = f"A1:{get_column_letter(len(headers))}{max(ws.max_row, 1)}"

    if summary:
        sh = wb.create_sheet({"es": "Resumen", "zh": "汇总", "en": "Summary"}[lang])
        sh.column_dimensions["A"].width = 34
        sh.column_dimensions["B"].width = 22
        for label, fmt, value in summary:
            sh.append([label, value])
            cell = sh.cell(row=sh.max_row, column=2)
            cell.number_format = fmt
        for cell in sh["A"]:
            cell.font = Font(bold=True)

    stream = io.BytesIO()
    wb.save(stream)
    stream.seek(0)
    return stream.getvalue()


def _pdf_cell(kind: str, value) -> str:
    if value is None or value == "":
        return ""
    if kind == "money":
        try:
            return f"{float(value):,.2f}"
        except (TypeError, ValueError):
            return str(value)
    if kind == "int":
        try:
            return f"{int(value):,}"
        except (TypeError, ValueError):
            return str(value)
    if kind == "pct":
        try:
            return f"{float(value):.2f}%"
        except (TypeError, ValueError):
            return str(value)
    return str(value)


def _pdf_bytes(entity: str, lang: str, headers: Sequence[str], matrix: Sequence[Sequence],
               summary: Sequence[tuple[str, str, object]] | None = None,
               company_name: str = "") -> bytes:
    """通用表格 PDF：自动横版、表头重复、按列宽缩放、三语字体。"""
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4, landscape
    from reportlab.lib.styles import ParagraphStyle
    from reportlab.lib.units import mm
    from reportlab.pdfgen import canvas as pdf_canvas
    from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle

    from app.services.quotation_pdf import FONT_FAMILY
    from app.services.pdf_theme import (
        HEAD_BG, INK, INK_SOFT, LINE, LINE_SOFT, MUTED, ZEBRA,
        GRID_WIDTH, HEAD_UNDERLINE_WIDTH,
    )

    title = TITLE[entity][lang]
    kinds = _kinds(entity)
    ncols = len(headers)
    wide = ncols > 7
    pagesize = landscape(A4) if wide else A4
    page_w = pagesize[0]
    margin = 9 * mm
    available = page_w - margin * 2

    font_size = 7.0 if ncols <= 7 else (6.2 if ncols <= 12 else 5.4)
    head_size = font_size + 0.4
    style_head = ParagraphStyle(
        "ExportHead", fontName=f"{FONT_FAMILY}-Bold", fontSize=head_size,
        leading=head_size + 1.6, textColor=INK, alignment=1,
    )
    style_cell = ParagraphStyle(
        "ExportCell", fontName=FONT_FAMILY, fontSize=font_size,
        leading=font_size + 1.6, textColor=INK_SOFT, wordWrap="CJK",
    )
    style_cell_right = ParagraphStyle(
        "ExportCellR", parent=style_cell, alignment=2,
    )
    style_cell_center = ParagraphStyle(
        "ExportCellC", parent=style_cell, alignment=1,
    )
    style_title = ParagraphStyle(
        "ExportTitle", fontName=f"{FONT_FAMILY}-Bold", fontSize=14,
        leading=18, textColor=INK,
    )
    style_meta = ParagraphStyle(
        "ExportMeta", fontName=FONT_FAMILY, fontSize=7,
        leading=10, textColor=MUTED,
    )

    raw_widths = [c[5] for c in SPEC[entity]]
    total_w = sum(raw_widths) or 1
    col_widths = [available * w / total_w for w in raw_widths]

    data = [[Paragraph(xml_escape(str(h)), style_head) for h in headers]]
    for row in matrix:
        cells = []
        for kind, value in zip(kinds, row):
            text = _pdf_cell(kind, value)
            safe = xml_escape(text) if text else "-"
            if kind in ("money", "pct", "number"):
                style = style_cell_right
            elif kind in ("code", "int", "date", "bool", "tx_type", "client_type", "movement_type", "movement_status"):
                style = style_cell_center
            else:
                style = style_cell
            cells.append(Paragraph(safe, style))
        data.append(cells)

    table = Table(data, colWidths=col_widths, repeatRows=1)
    table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), HEAD_BG),
        ("LINEBELOW", (0, 0), (-1, 0), HEAD_UNDERLINE_WIDTH, INK_SOFT),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, ZEBRA]),
        ("GRID", (0, 0), (-1, -1), GRID_WIDTH, LINE),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 2.5),
        ("RIGHTPADDING", (0, 0), (-1, -1), 2.5),
        ("TOPPADDING", (0, 0), (-1, -1), 2.2),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 2.2),
    ]))

    buffer = io.BytesIO()
    doc = SimpleDocTemplate(
        buffer, pagesize=pagesize, leftMargin=margin, rightMargin=margin,
        topMargin=11 * mm, bottomMargin=20 * mm, title=title,
    )
    story = [
        Paragraph(xml_escape(title), style_title),
        Paragraph(
            f"{datetime.now().strftime('%Y-%m-%d %H:%M')} · "
            + (f"{xml_escape(company_name)} · " if company_name else "")
            + f"{LANG_TAG[lang]}",
            style_meta,
        ),
        Spacer(1, 5),
    ]
    if summary:
        summary_bits = []
        for label, number_fmt, value in summary:
            if "#" in number_fmt:
                shown = f"{float(value):,.2f}"
            else:
                shown = f"{int(value):,}"
            summary_bits.append(f"{label}: {shown}")
        story.append(Paragraph(xml_escape("  ·  ".join(summary_bits)), style_meta))
        story.append(Spacer(1, 5))
    story.append(table)

    def _footer(canvas: pdf_canvas.Canvas, _doc):
        canvas.saveState()
        canvas.setFont(FONT_FAMILY, 7)
        canvas.setFillColor(MUTED)
        # 页脚只放客户自己的店铺名，不印产品名；没填就留空。
        if company_name:
            canvas.drawString(margin, 13 * mm, company_name)
        canvas.drawRightString(page_w - margin, 13 * mm, str(canvas.getPageNumber()))
        canvas.restoreState()

    doc.build(story, onFirstPage=_footer, onLaterPages=_footer)
    buffer.seek(0)
    return buffer.getvalue()


def build_export(entity: str, lang: str, fmt: str, rows: Sequence[dict],
                 summary: Sequence[tuple[str, str, object]] | None = None,
                 company_name: str = "") -> StreamingResponse:
    """rows 为按 SPEC key 组织的字典列表；空列表也返回只有表头的文件。"""
    lang = normalize_lang(lang)
    fmt = str(fmt).lower()
    if fmt not in {"xlsx", "csv", "pdf"}:
        fmt = "csv"
    headers = _headers(entity, lang)
    kinds = _kinds(entity)
    matrix = [
        [_fmt_value(kind, row.get(key), lang) for key, kind in zip([c[0] for c in SPEC[entity]], kinds)]
        for row in rows
    ]

    if fmt == "xlsx":
        payload = _xlsx_bytes(entity, lang, headers, matrix, summary)
        media = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    elif fmt == "pdf":
        payload = _pdf_bytes(entity, lang, headers, matrix, summary, company_name)
        media = "application/pdf"
    else:
        payload = _csv_bytes(headers, matrix)
        media = "text/csv"
    return StreamingResponse(
        iter([payload]),
        media_type=media,
        headers={"Content-Disposition": f"attachment; filename={_filename(entity, lang, fmt)}"},
    )


def summary_labels(entity: str, lang: str) -> dict[str, str]:
    labels = {
        "parts": {
            "es": {"rows": "Productos", "units": "Unidades en stock", "cost": "Valor a costo (USD)", "retail": "Valor a venta (USD)"},
            "zh": {"rows": "商品数", "units": "库存数量", "cost": "库存成本（USD）", "retail": "零售价值（USD）"},
            "en": {"rows": "Products", "units": "Units in stock", "cost": "Value at cost (USD)", "retail": "Value at retail (USD)"},
        },
        "clients": {
            "es": {"rows": "Clientes", "debt": "Deuda total (USD)"},
            "zh": {"rows": "客户数", "debt": "欠款合计（USD）"},
            "en": {"rows": "Clients", "debt": "Total debt (USD)"},
        },
        "low_stock": {
            "es": {"rows": "Productos", "units": "Unidades en stock", "suggested": "Unidades sugeridas"},
            "zh": {"rows": "商品数", "units": "当前库存合计", "suggested": "建议补货合计"},
            "en": {"rows": "Products", "units": "Units in stock", "suggested": "Suggested units"},
        },
        "low_stock_cost": {
            "es": {"rows": "Productos", "units": "Unidades en stock", "suggested": "Unidades sugeridas", "cost": "Costo estimado (USD)"},
            "zh": {"rows": "商品数", "units": "当前库存合计", "suggested": "建议补货合计", "cost": "预估采购成本（USD）"},
            "en": {"rows": "Products", "units": "Units in stock", "suggested": "Suggested units", "cost": "Estimated cost (USD)"},
        },
        "transactions": {
            "es": {"rows": "Movimientos"},
            "zh": {"rows": "流水条数"},
            "en": {"rows": "Movements"},
        },
        "transactions_in": {
            "es": {"rows": "Entradas"},
            "zh": {"rows": "入库条数"},
            "en": {"rows": "Receipts"},
        },
        "transactions_out": {
            "es": {"rows": "Salidas"},
            "zh": {"rows": "出库条数"},
            "en": {"rows": "Issues"},
        },
        "audit_logs": {
            "es": {"rows": "Registros"},
            "zh": {"rows": "日志条数"},
            "en": {"rows": "Entries"},
        },
        "quotations": {
            "es": {"rows": "Cotizaciones", "total": "Total (USD)"},
            "zh": {"rows": "报价单数", "total": "总额（USD）"},
            "en": {"rows": "Quotations", "total": "Total (USD)"},
        },
        "client_movements": {
            "es": {
                "rows": "Movimientos",
                "charges": "Cargos a crédito (USD)",
                "payments": "Cobros recibidos (USD)",
                "refunds": "Devoluciones (USD)",
            },
            "zh": {
                "rows": "流水条数",
                "charges": "赊账开票（USD）",
                "payments": "已收合计（USD）",
                "refunds": "退款合计（USD）",
            },
            "en": {
                "rows": "Movements",
                "charges": "Credit charges (USD)",
                "payments": "Payments received (USD)",
                "refunds": "Refunds (USD)",
            },
        },
    }
    return labels[entity][lang]
