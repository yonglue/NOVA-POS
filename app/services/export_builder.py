"""统一导出规格：字段、三语表头、CSV / XLSX 渲染。

设计原则：
- 一份 SPEC 定义实体字段，表头随导出语言切换；
- OEM / 条码 / 电话 / RIF 等识别码强制文本格式，避免 Excel 吃掉前导零；
- 空数据也返回只带表头的文件，不抛 400；
- XLSX 带表头样式、冻结首行、自动筛选、列宽、金额/整数格式。
"""

from __future__ import annotations

import csv
import io
from datetime import date
from typing import Iterable, Sequence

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
        ("oem", "N° OEM", "OEM 编码", "OEM", "code", 20),
        ("name", "Nombre", "商品名称", "Name", "text", 32),
        ("brand", "Marca", "品牌", "Brand", "text", 16),
        ("category", "Categoría", "分类", "Category", "text", 16),
        ("stock", "Stock", "库存", "Stock", "int", 10),
        ("price", "Precio Venta (USD)", "零售价 (USD)", "Retail Price (USD)", "money", 16),
        ("cost_price", "Precio Compra (USD)", "成本价 (USD)", "Cost Price (USD)", "money", 16),
        ("mayorista_price", "Precio Mayorista (USD)", "批发价 (USD)", "Wholesale Price (USD)", "money", 18),
        ("taller_price", "Precio Especial (USD)", "特价 (USD)", "Special Price (USD)", "money", 18),
        ("tax_rate", "IVA (%)", "税率 (%)", "Tax Rate (%)", "pct", 12),
        ("base_unit", "Unidad de venta", "销售单位", "Sale Unit", "text", 16),
        ("packaging_unit", "Empaque", "包装", "Packaging", "text", 14),
        ("packaging_qty", "Unidades por empaque", "每包装数量", "Units per Package", "int", 18),
        ("bin_location", "Ubicación", "货位", "Location", "text", 14),
        ("cross_references", "Ref. Cruzada", "交叉参考", "Cross References", "text", 28),
        ("barcode", "Código de barras", "条码", "Barcode", "code", 22),
        ("min_stock", "Punto de reposición", "补货线", "Reorder Point", "int", 18),
        ("max_stock", "Stock máximo", "最大库存", "Max Stock", "int", 14),
        ("is_active", "Activo", "启用", "Active", "bool", 10),
    ],
    "clients": [
        ("client_code", "Código", "客户编号", "Code", "code", 14),
        ("name", "Nombre", "客户名称", "Name", "text", 30),
        ("store_name", "Tienda", "门店", "Store", "text", 24),
        ("phone", "Teléfono", "电话", "Phone", "code", 18),
        ("address", "Dirección", "地址", "Address", "text", 34),
        ("rif_or_cedula", "RIF/Cédula", "RIF/证件号", "RIF/ID", "code", 18),
        ("client_type", "Tipo", "类型", "Type", "client_type", 14),
        ("debt", "Deuda (USD)", "欠款 (USD)", "Debt (USD)", "money", 16),
        ("credit_limit", "Límite de crédito (USD)", "信用额度 (USD)", "Credit Limit (USD)", "money", 20),
        ("is_special_taxpayer", "Contribuyente especial", "特殊纳税人", "Special Taxpayer", "bool", 20),
        ("notes", "Notas", "备注", "Notes", "text", 28),
    ],
    "transactions": [
        ("id", "N° Documento", "单据号", "Document No.", "int", 14),
        ("timestamp", "Fecha", "时间", "Date", "date", 20),
        ("part_oem", "N° OEM", "OEM 编码", "OEM", "code", 18),
        ("part_name", "Nombre", "商品名称", "Name", "text", 28),
        ("type", "Tipo Operación", "操作类型", "Operation", "tx_type", 16),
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
}

TITLE = {
    "parts": {"es": "Catálogo de Productos", "zh": "商品目录", "en": "Product Catalog"},
    "clients": {"es": "Directorio de Clientes", "zh": "客户名录", "en": "Client Directory"},
    "transactions": {"es": "Movimientos de Inventario", "zh": "库存流水", "en": "Inventory Movements"},
    "audit_logs": {"es": "Registro de Auditoría", "zh": "审计日志", "en": "Audit Log"},
    "quotations": {"es": "Cotizaciones", "zh": "报价单", "en": "Quotations"},
}
FILE_BASE = {
    "parts": "TOS_Parts",
    "clients": "TOS_Clients",
    "transactions": "TOS_Transactions",
    "audit_logs": "TOS_AuditLogs",
    "quotations": "TOS_Quotations",
}

TX_TYPE_LABEL = {
    "IN": {"es": "Entrada", "zh": "入库", "en": "In"},
    "OUT": {"es": "Salida", "zh": "出库", "en": "Out"},
    "PURCHASE_RECEIVE": {"es": "Recepción de compra", "zh": "采购入库", "en": "Purchase Receipt"},
}
CLIENT_TYPE_LABEL = {
    "Regular": {"es": "Regular", "zh": "零售", "en": "Regular"},
    "Mayorista": {"es": "Mayorista", "zh": "批发", "en": "Wholesale"},
    "Especial": {"es": "Especial", "zh": "特价", "en": "Special"},
    "Taller": {"es": "Especial", "zh": "特价", "en": "Special"},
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
    if kind == "pct":
        try:
            return round(float(value) * 100, 2)
        except (TypeError, ValueError):
            return ""
    if kind == "date" and hasattr(value, "strftime"):
        return value.strftime("%Y-%m-%d %H:%M")
    return value


def _filename(entity: str, lang: str, fmt: str) -> str:
    suffix = "xlsx" if fmt == "xlsx" else "csv"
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

    # 单元格格式：识别码强制文本、金额两位小数、整数无小数
    money_fmt = '#,##0.00'
    for col_idx, kind in enumerate(kinds, 1):
        letter = get_column_letter(col_idx)
        for row_idx in range(2, ws.max_row + 1):
            cell = ws[f"{letter}{row_idx}"]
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


def build_export(entity: str, lang: str, fmt: str, rows: Sequence[dict],
                 summary: Sequence[tuple[str, str, object]] | None = None) -> StreamingResponse:
    """rows 为按 SPEC key 组织的字典列表；空列表也返回只有表头的文件。"""
    lang = normalize_lang(lang)
    fmt = "xlsx" if str(fmt).lower() == "xlsx" else "csv"
    headers = _headers(entity, lang)
    kinds = _kinds(entity)
    matrix = [
        [_fmt_value(kind, row.get(key), lang) for key, kind in zip([c[0] for c in SPEC[entity]], kinds)]
        for row in rows
    ]

    if fmt == "xlsx":
        payload = _xlsx_bytes(entity, lang, headers, matrix, summary)
        media = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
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
        "transactions": {
            "es": {"rows": "Movimientos"},
            "zh": {"rows": "流水条数"},
            "en": {"rows": "Movements"},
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
    }
    return labels[entity][lang]
