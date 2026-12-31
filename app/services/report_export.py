"""报表中心导出：单表 CSV/XLSX、全量多工作表 XLSX、汇总 PDF。"""

from __future__ import annotations

import csv
import io
from datetime import date
from typing import Optional

from fastapi.responses import StreamingResponse
from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import BaseDocTemplate, Frame, PageTemplate, Paragraph, Spacer, Table, TableStyle
from sqlmodel import Session, select

from app.models import SystemSettings
from app.services.quotation_pdf import FONT_FAMILY
from app.services.quantity import format_qty
from app.services.report_center import (
    COLUMNS,
    MONEY_KEYS,
    REPORT_SECTIONS,
    TITLES,
    actor_allowed,
    collect_section,
    format_rows,
    normalize_lang,
)
from app.services.report_analysis import (
    CATALOG,
    TITLES_BY_REPORT,
    collect_analysis,
)
from app.deps import Actor
from app.services.data_visibility import sanitize_report_payload

LANG_TAG = {"es": "ES", "zh": "ZH", "en": "EN"}


def _sanitize_export_section(
    data: dict, section: str, role: str, permissions: Optional[list[str]]
) -> dict:
    actor = Actor(username="report_export", role=role, permissions=list(permissions or []))
    return sanitize_report_payload(data, actor, section)

SUMMARY_LABELS = {
    "revenue_net": {"es": "Ingresos netos", "zh": "净营收", "en": "Net Revenue", "kind": "money"},
    "revenue_total": {"es": "Ingresos totales", "zh": "总营收", "en": "Total Revenue", "kind": "money"},
    "tax": {"es": "IVA", "zh": "销项税", "en": "Tax", "kind": "money"},
    "igtf": {"es": "IGTF", "zh": "IGTF", "en": "IGTF", "kind": "money"},
    "collected": {"es": "Cobrado", "zh": "实收", "en": "Collected", "kind": "money"},
    "cost": {"es": "Costo de ventas", "zh": "销货成本", "en": "Cost of Sales", "kind": "money"},
    "gross_profit": {"es": "Utilidad bruta", "zh": "毛利润", "en": "Gross Profit", "kind": "money"},
    "expenses": {"es": "Gastos", "zh": "支出", "en": "Expenses", "kind": "money"},
    "net_profit": {"es": "Utilidad neta", "zh": "净利润", "en": "Net Profit", "kind": "money"},
    "margin": {"es": "Margen s/ costo", "zh": "成本加成率", "en": "Markup on Cost", "kind": "pct"},
    "cost_missing_count": {"es": "Líneas sin costo", "zh": "未录成本行数", "en": "Lines without Cost", "kind": "int"},
    "orders": {"es": "Órdenes", "zh": "订单数", "en": "Orders", "kind": "int"},
    "avg_ticket": {"es": "Ticket promedio", "zh": "平均客单价", "en": "Average Ticket", "kind": "money"},
    "inventory_cost": {"es": "Inventario a costo", "zh": "库存成本", "en": "Inventory at Cost", "kind": "money"},
    "inventory_retail": {"es": "Inventario a venta", "zh": "库存零售价值", "en": "Inventory at Retail", "kind": "money"},
    "low_stock": {"es": "Productos bajo stock", "zh": "低库存商品", "en": "Low Stock Items", "kind": "int"},
    "ar": {"es": "Cuentas por cobrar", "zh": "应收账款", "en": "Accounts Receivable", "kind": "money"},
    "ap": {"es": "Cuentas por pagar", "zh": "应付账款", "en": "Accounts Payable", "kind": "money"},
    "purchase_total": {"es": "Compras del período", "zh": "本期采购", "en": "Purchases in Period", "kind": "money"},
    "purchase_payable": {"es": "Compras por pagar", "zh": "采购应付", "en": "Purchase Payable", "kind": "money"},
    "cash_sessions": {"es": "Cierres de caja", "zh": "关班次数", "en": "Cash Closings", "kind": "int"},
    "bcv_rate": {"es": "Tasa BCV", "zh": "BCV 汇率", "en": "BCV Rate", "kind": "money"},
}

PDF_LABELS = {
    "es": {
        "title": "Reporte General del Negocio",
        "period": "Período",
        "generated": "Generado",
        "rate": "Tasa BCV",
        "company": "Empresa",
        "rif": "RIF",
        "summary": "Resumen Ejecutivo",
        "concept": "Concepto",
        "value": "Valor",
        "top": "Top 5 productos por ventas",
        "product": "Producto",
        "qty": "Cant.",
        "amount": "Monto (USD)",
        "empty": "Sin datos en este período.",
        "footer": "Reporte generado automáticamente.",
    },
    "zh": {
        "title": "经营总报表",
        "period": "期间",
        "generated": "生成时间",
        "rate": "BCV 汇率",
        "company": "公司",
        "rif": "RIF",
        "summary": "经营汇总",
        "concept": "项目",
        "value": "数值",
        "top": "销量前 5 商品",
        "product": "商品",
        "qty": "数量",
        "amount": "金额（USD）",
        "empty": "本期间无数据。",
        "footer": "本报表自动生成。",
    },
    "en": {
        "title": "Business Report",
        "period": "Period",
        "generated": "Generated",
        "rate": "BCV Rate",
        "company": "Company",
        "rif": "RIF",
        "summary": "Executive Summary",
        "concept": "Concept",
        "value": "Value",
        "top": "Top 5 Products by Sales",
        "product": "Product",
        "qty": "Qty.",
        "amount": "Amount (USD)",
        "empty": "No data in this period.",
        "footer": "This report was generated automatically.",
    },
}

TOTAL_LABEL = {"es": "Total", "zh": "合计", "en": "Total"}

INDEX_LABEL = {"es": "Índice", "zh": "目录", "en": "Index"}
INDEX_LABELS = {
    "es": {"report": "Reporte", "section": "Módulo", "period": "Período", "rows": "Filas", "state": "Estado", "with_data": "Con datos", "empty": "Sin datos", "generated": "Generado"},
    "zh": {"report": "报表", "section": "模块", "period": "期间", "rows": "行数", "state": "状态", "with_data": "有数据", "empty": "无数据", "generated": "生成时间"},
    "en": {"report": "Report", "section": "Module", "period": "Period", "rows": "Rows", "state": "Status", "with_data": "With data", "empty": "No data", "generated": "Generated"},
}


def _filename(section: str, lang: str, fmt: str) -> str:
    suffix = {"xlsx": "xlsx", "csv": "csv", "pdf": "pdf"}[fmt]
    tag = LANG_TAG[normalize_lang(lang)]
    day = date.today().isoformat()
    return f"TOS_Reporte_{section}_{day}_{tag}.{suffix}"


def _content_disposition(filename: str) -> str:
    return f"attachment; filename={filename}"


def _safe_cell(value) -> str:
    if value is None:
        return ""
    text = str(value)
    return text


def _csv_response(headers: list[str], rows: list[list], filename: str) -> StreamingResponse:
    output = io.StringIO()
    output.write("\ufeff")
    writer = csv.writer(output)
    writer.writerow(headers)
    for row in rows:
        safe = []
        for cell in row:
            if isinstance(cell, str) and cell.startswith(("=", "+", "-", "@")):
                safe.append("'" + cell)
            else:
                safe.append(cell)
        writer.writerow(safe)
    output.seek(0)
    return StreamingResponse(
        iter([output.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": _content_disposition(filename)},
    )


def _apply_header(ws, headers: list[str], widths: list[int] | None = None):
    header_fill = PatternFill(start_color="1E293B", end_color="1E293B", fill_type="solid")
    header_font = Font(color="FFFFFF", bold=True)
    center = Alignment(horizontal="center", vertical="center")
    ws.append(headers)
    for cell in ws[1]:
        cell.fill = header_fill
        cell.font = header_font
        cell.alignment = center
    if widths:
        for idx, width in enumerate(widths, 1):
            ws.column_dimensions[get_column_letter(idx)].width = width


def _write_data_sheet(
    wb: Workbook,
    data: dict,
    lang: str,
    *,
    title_suffix: str = "",
    sheet_name: Optional[str] = None,
):
    section = data["section"]
    title = sheet_name or TITLES[section][lang]
    if title_suffix:
        title = f"{title} {title_suffix}"
    ws = wb.create_sheet(title[:31])
    columns = COLUMNS[section]
    headers = [col["label"][lang] for col in columns]
    widths = [max(12, min(48, len(header) + 6)) for header in headers]
    _apply_header(ws, headers, widths)

    summary = data.get("summary") or {}
    no_locked = summary.get("tax_book_state") in ("NO_LOCKED_RUN", "PARTIAL_LOCKED")
    if no_locked:
        ws.append([summary.get("message") or ""])
    for row in format_rows(section, data["rows"], lang):
        ws.append(row)

    for col_idx, col in enumerate(columns, 1):
        letter = get_column_letter(col_idx)
        for row_idx in range(2, ws.max_row + 1):
            cell = ws[f"{letter}{row_idx}"]
            if col["kind"] == "code":
                cell.number_format = "@"
            elif col["kind"] == "money":
                cell.number_format = "#,##0.00"
            elif col["kind"] == "int":
                cell.number_format = "0"

    totals = data.get("totals") or {}
    money_keys = MONEY_KEYS.get(section, ())
    has_totals = not no_locked and any(key in totals for key in money_keys)
    if has_totals:
        total_row = [""] * len(columns)
        if columns:
            total_row[0] = TOTAL_LABEL[lang]
        for idx, col in enumerate(columns):
            if col["key"] in money_keys:
                total_row[idx] = totals.get(col["key"], 0)
        ws.append(total_row)
        for cell in ws[ws.max_row]:
            cell.font = Font(bold=True)
            cell.fill = PatternFill(start_color="F1F5F9", end_color="F1F5F9", fill_type="solid")

    ws.freeze_panes = "A2"
    ws.auto_filter.ref = f"A1:{get_column_letter(max(len(headers), 1))}{max(ws.max_row - (1 if has_totals else 0), 1)}"


def _write_summary_sheet(wb: Workbook, data: dict, lang: str, sheet_name: Optional[str] = None):
    labels = PDF_LABELS[lang]
    ws = wb.create_sheet((sheet_name or TITLES["summary"][lang])[:31])
    header_fill = PatternFill(start_color="1E293B", end_color="1E293B", fill_type="solid")
    header_font = Font(color="FFFFFF", bold=True)
    _apply_header(ws, [labels["concept"], labels["value"]], [42, 24])
    for cell in ws[1]:
        cell.fill = header_fill
        cell.font = header_font

    summary = data.get("summary") or {}
    for key, meta in SUMMARY_LABELS.items():
        value = summary.get(key, 0)
        if value is None and meta["kind"] in {"money", "pct"}:
            value = "—"
        ws.append([meta[lang], value])
        cell = ws.cell(row=ws.max_row, column=2)
        if meta["kind"] == "money":
            cell.number_format = "#,##0.00"
        elif meta["kind"] == "pct":
            cell.number_format = '0.00"%"'
        elif meta["kind"] == "int":
            cell.number_format = "0"

    ws.append([])
    ws.append([labels["top"]])
    ws.cell(row=ws.max_row, column=1).font = Font(bold=True)
    ws.append([labels["product"], labels["qty"], labels["amount"]])
    for cell in ws[ws.max_row]:
        cell.font = Font(bold=True, color="64748B")
    for item in data.get("top_products") or []:
        ws.append([item.get("name") or item.get("code") or "-", item.get("qty", 0), item.get("amount", 0)])
        ws.cell(row=ws.max_row, column=3).number_format = "#,##0.00"

    ws.column_dimensions["A"].width = 42
    ws.column_dimensions["B"].width = 24
    ws.column_dimensions["C"].width = 18


def _analysis_value(col: dict, value, lang: str):
    if value is None:
        return ""
    if col.get("kind") in ("payment", "order_status", "po_status", "payment_status", "client_type"):
        from app.services.report_center import value_label

        return value_label(col["kind"], value, lang)
    if col.get("kind") == "date" and hasattr(value, "strftime"):
        return value.strftime("%Y-%m-%d %H:%M")
    return value


def _analysis_filename(section: str, report: str, mode: str, lang: str, fmt: str) -> str:
    suffix = {"xlsx": "xlsx", "csv": "csv", "pdf": "pdf"}[fmt]
    tag = LANG_TAG[normalize_lang(lang)]
    day = date.today().isoformat()
    mode_part = f"_{mode}" if mode else ""
    return f"TOS_Reporte_{section}_{report}{mode_part}_{day}_{tag}.{suffix}"


def _write_analysis_sheet(wb: Workbook, data: dict, lang: str, sheet_name: Optional[str] = None):
    report = data.get("report", "")
    title = (sheet_name or data.get("title") or report)[:31]
    ws = wb.create_sheet(title)
    columns = data.get("columns") or []
    headers = [col["label"] for col in columns]
    widths = [max(12, min(40, len(header) + 6)) for header in headers]
    _apply_header(ws, headers, widths)

    for row in data.get("rows") or []:
        ws.append([_analysis_value(col, row.get(col["key"]), lang) for col in columns])

    for col_idx, col in enumerate(columns, 1):
        letter = get_column_letter(col_idx)
        for row_idx in range(2, ws.max_row + 1):
            cell = ws[f"{letter}{row_idx}"]
            if col.get("kind") == "code":
                cell.number_format = "@"
            elif col.get("kind") == "money":
                cell.number_format = "#,##0.00"
            elif col.get("kind") == "int":
                cell.number_format = "0"
            elif col.get("kind") == "pct":
                cell.number_format = '0.00"%"'

    totals = data.get("totals") or {}
    if any(col.get("key") in totals for col in columns):
        total_row = [""] * len(columns)
        if columns:
            total_row[0] = TOTAL_LABEL[lang]
        for idx, col in enumerate(columns):
            if col.get("key") in totals and col.get("kind") in ("money", "int"):
                total_row[idx] = totals.get(col["key"], 0)
        ws.append(total_row)
        for cell in ws[ws.max_row]:
            cell.font = Font(bold=True)
            cell.fill = PatternFill(start_color="F1F5F9", end_color="F1F5F9", fill_type="solid")

    ws.freeze_panes = "A2"
    if headers:
        ws.auto_filter.ref = f"A1:{get_column_letter(len(headers))}{max(ws.max_row, 1)}"


def _write_overview_sheet(wb: Workbook, data: dict, lang: str, sheet_name: Optional[str] = None):
    title = (sheet_name or TITLES_BY_REPORT.get("overview", {}).get(lang, "Overlook"))[:31]
    ws = wb.create_sheet(title)
    labels = PDF_LABELS[lang]
    _apply_header(ws, [labels["concept"], labels["value"]], [42, 24])
    for kpi in data.get("kpis") or []:
        ws.append([kpi.get("label", ""), kpi.get("value", 0)])
        cell = ws.cell(row=ws.max_row, column=2)
        if kpi.get("kind") == "money":
            cell.number_format = "#,##0.00"
        elif kpi.get("kind") == "pct":
            cell.number_format = '0.00"%"'
        elif kpi.get("kind") == "int":
            cell.number_format = "0"
    ws.append([])
    ws.append([labels["top"]])
    ws.cell(row=ws.max_row, column=1).font = Font(bold=True)
    ws.append([labels["product"], labels["qty"], labels["amount"]])
    for cell in ws[ws.max_row]:
        cell.font = Font(bold=True, color="64748B")
    for item in data.get("top_products") or []:
        ws.append([item.get("name") or item.get("code") or "-", item.get("qty", 0), item.get("amount", 0)])
        ws.cell(row=ws.max_row, column=3).number_format = "#,##0.00"


def _target_report_title(section: str, report: str, lang: str) -> str:
    if report:
        for item in CATALOG.get(section, []):
            if item["key"] == report:
                return item["title"][lang]
    return TITLES[section][lang]


def _target_sheet_name(section: str, report: str, lang: str) -> str:
    base = TITLES[section][lang]
    if not report:
        return base[:31]
    return f"{base} - {_target_report_title(section, report, lang)}"[:31]


def _write_index_sheet(wb: Workbook, entries: list[dict], lang: str, start, end):
    labels = INDEX_LABELS[lang]
    ws = wb.create_sheet(INDEX_LABEL[lang][:31])
    headers = [labels["report"], labels["section"], labels["period"], labels["rows"], labels["state"]]
    _apply_header(ws, headers, [38, 20, 28, 10, 16])
    for entry in entries:
        count = entry["count"]
        ws.append([
            entry["title"],
            TITLES[entry["section"]][lang],
            f"{start} — {end}",
            count,
            labels["with_data"] if count else labels["empty"],
        ])
    ws.append([])
    ws.append([f'{labels["generated"]}: {date.today().isoformat()}'])
    ws.freeze_panes = "A2"


def _parse_report_targets(raw: str) -> list[tuple[str, str]]:
    targets: list[tuple[str, str]] = []
    seen = set()
    for token in (raw or "").split(","):
        token = token.strip()
        if not token:
            continue
        parts = token.split(":")
        section = parts[0].strip()
        report = parts[1].strip() if len(parts) > 1 else ""
        if section not in REPORT_SECTIONS:
            raise ValueError("invalid_target")
        if report and section not in ("sales", "cash"):
            raise ValueError("invalid_target")
        if report and report not in {entry["key"] for entry in CATALOG.get(section, [])}:
            raise ValueError("unknown_report")
        key = (section, report)
        if key not in seen:
            seen.add(key)
            targets.append(key)
    if not targets:
        raise ValueError("empty_targets")
    return targets


def _owned_permission(permissions: Optional[list[str]], role: str, name: str) -> bool:
    return role in ("super_admin", "admin") or "*" in (permissions or []) or name in (permissions or [])


def require_export_data_permissions(section: str, role: str, permissions: Optional[list[str]]) -> None:
    """报表导出会绕过响应裁剪，必须在入口按字段权限直接拒绝。"""
    permissions = permissions or []
    if role in ("super_admin", "admin") or "*" in permissions:
        return
    cost = _owned_permission(permissions, role, "data:cost_view")
    profit = _owned_permission(permissions, role, "data:profit_view")
    if section == "summary" and not (cost and profit):
        raise PermissionError(section)
    if section in ("purchases", "inventory") and not cost:
        raise PermissionError(section)
    if section in ("sales", "cash") and not (cost and profit):
        raise PermissionError(section)


def build_multi_report_export(
    session: Session,
    *,
    reports: str,
    lang: str,
    fmt: str,
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
    all_time: bool = False,
    q: str = "",
    operator: str = "",
    filters: Optional[dict] = None,
    mode: str = "",
    role: str = "staff",
    permissions: Optional[list[str]] = None,
) -> StreamingResponse:
    lang = normalize_lang(lang)
    fmt = (fmt or "xlsx").lower()
    permissions = permissions or []
    if fmt != "xlsx":
        raise ValueError("multi_requires_xlsx")
    targets = _parse_report_targets(reports)

    entries = []
    for section, report in targets:
        if not actor_allowed(role, permissions, section):
            raise PermissionError(section)
        require_export_data_permissions(section, role, permissions)
        if report and report not in ("orders", "sessions") and section in ("sales", "cash"):
            data = collect_analysis(
                session,
                section,
                report,
                lang=lang,
                mode=mode,
                start_date=start_date,
                end_date=end_date,
                all_time=all_time,
                q=q,
                operator=operator,
                page=1,
                page_size=0,
            )
            if report == "overview":
                has_value = any(
                    kpi.get("value") not in (None, 0, 0.0, "")
                    for kpi in (data.get("kpis") or [])
                )
                count = len(data.get("top_products") or []) or (1 if has_value else 0)
            else:
                count = int(data.get("total") or 0)
        else:
            data = collect_section(
                session,
                section,
                lang=lang,
                start_date=start_date,
                end_date=end_date,
                all_time=all_time,
                q=q,
                operator=operator,
                filters=filters,
                actor_permissions=permissions,
                actor_role=role,
            )
            data = _sanitize_export_section(data, section, role, permissions)
            count = len(data.get("rows") or [])
            if section == "summary":
                count = sum(
                    1 for value in (data.get("summary") or {}).values()
                    if value not in (None, 0, 0.0, "")
                )
        entries.append({
            "section": section,
            "report": report,
            "title": _target_sheet_name(section, report, lang),
            "count": count,
            "data": data,
        })

    start, end = (start_date or "—", end_date or "—")
    wb = Workbook()
    wb.remove(wb.active)
    _write_index_sheet(wb, entries, lang, start, end)

    for entry in entries:
        section = entry["section"]
        report = entry["report"]
        data = entry["data"]
        sheet_name = entry["title"]
        if section == "summary":
            _write_summary_sheet(wb, data, lang, sheet_name=sheet_name)
        elif report and section in ("sales", "cash") and report not in ("orders", "sessions"):
            if report == "overview":
                _write_overview_sheet(wb, data, lang, sheet_name=sheet_name)
            else:
                _write_analysis_sheet(wb, data, lang, sheet_name=sheet_name)
        else:
            _write_data_sheet(wb, data, lang, sheet_name=sheet_name)

    stream = io.BytesIO()
    wb.save(stream)
    stream.seek(0)
    tag = LANG_TAG[lang]
    day = date.today().isoformat()
    filename = f"TOS_Reportes_Seleccion_{day}_{tag}.xlsx"
    return StreamingResponse(
        iter([stream.getvalue()]),
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": _content_disposition(filename)},
    )


def build_report_export(
    session: Session,
    *,
    section: str,
    lang: str,
    fmt: str,
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
    all_time: bool = False,
    q: str = "",
    operator: str = "",
    filters: Optional[dict] = None,
    report: str = "",
    mode: str = "",
    role: str = "staff",
    permissions: Optional[list[str]] = None,
) -> StreamingResponse:
    lang = normalize_lang(lang)
    fmt = (fmt or "xlsx").lower()
    permissions = permissions or []

    if section == "all" and fmt != "xlsx":
        raise ValueError("all_requires_xlsx")
    if fmt not in ("xlsx", "csv", "pdf"):
        raise ValueError("invalid_format")
    if section not in REPORT_SECTIONS and section != "all":
        raise ValueError("unknown_section")

    require_export_data_permissions(section, role, permissions)

    if section == "all":
        allowed = [s for s in REPORT_SECTIONS if actor_allowed(role, permissions, s)]
        if not allowed:
            raise PermissionError("all")
        for current in allowed:
            require_export_data_permissions(current, role, permissions)
        wb = Workbook()
        wb.remove(wb.active)
        if "summary" in allowed:
            summary = collect_section(
                session,
                "summary",
                lang=lang,
                start_date=start_date,
                end_date=end_date,
                all_time=all_time,
                operator=operator,
                filters=filters,
                actor_permissions=permissions,
                actor_role=role,
            )
            _write_summary_sheet(wb, summary, lang)
        for current in allowed:
            if current == "summary":
                continue
            data = collect_section(
                session,
                current,
                lang=lang,
                start_date=start_date,
                end_date=end_date,
                all_time=all_time,
                operator=operator,
                filters=filters,
                actor_permissions=permissions,
                actor_role=role,
            )
            data = _sanitize_export_section(data, current, role, permissions)
            _write_data_sheet(wb, data, lang)
        stream = io.BytesIO()
        wb.save(stream)
        stream.seek(0)
        return StreamingResponse(
            iter([stream.getvalue()]),
            media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            headers={"Content-Disposition": _content_disposition(_filename("all", lang, "xlsx"))},
        )

    if not actor_allowed(role, permissions, section):
        raise PermissionError(section)

    if report and report not in ("orders", "sessions"):
        if section not in ("sales", "cash"):
            raise ValueError("unknown_report")
        if fmt == "pdf":
            raise ValueError("pdf_only_summary")
        analysis = collect_analysis(
            session,
            section,
            report,
            lang=lang,
            mode=mode,
            start_date=start_date,
            end_date=end_date,
            all_time=all_time,
            q=q,
            operator=operator,
            page=1,
            page_size=0,
        )
        filename = _analysis_filename(section, report, analysis.get("mode", ""), lang, fmt)
        if fmt == "csv":
            if report == "overview":
                rows = [[kpi.get("label", ""), kpi.get("value", 0)] for kpi in analysis.get("kpis") or []]
                return _csv_response(
                    [PDF_LABELS[lang]["concept"], PDF_LABELS[lang]["value"]],
                    rows,
                    filename,
                )
            columns = analysis.get("columns") or []
            headers = [col["label"] for col in columns]
            rows = [
                [_analysis_value(col, row.get(col["key"]), lang) for col in columns]
                for row in analysis.get("rows") or []
            ]
            totals = analysis.get("totals") or {}
            if any(col.get("key") in totals for col in columns):
                total_row = [""] * len(columns)
                if columns:
                    total_row[0] = TOTAL_LABEL[lang]
                for idx, col in enumerate(columns):
                    if col.get("key") in totals and col.get("kind") in ("money", "int"):
                        total_row[idx] = totals.get(col["key"], 0)
                rows.append(total_row)
            return _csv_response(headers, rows, filename)

        wb = Workbook()
        wb.remove(wb.active)
        if report == "overview":
            _write_overview_sheet(wb, analysis, lang)
        else:
            _write_analysis_sheet(wb, analysis, lang)
        stream = io.BytesIO()
        wb.save(stream)
        stream.seek(0)
        return StreamingResponse(
            iter([stream.getvalue()]),
            media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            headers={"Content-Disposition": _content_disposition(filename)},
        )

    data = collect_section(
        session,
        section,
        lang=lang,
        start_date=start_date,
        end_date=end_date,
        all_time=all_time,
        q=q,
        operator=operator,
        filters=filters,
        actor_permissions=permissions,
        actor_role=role,
    )
    data = _sanitize_export_section(data, section, role, permissions)

    if fmt == "pdf":
        if section not in PDF_SECTION_METRICS:
            raise ValueError("pdf_only_summary")
        return StreamingResponse(
            iter([build_summary_pdf(session, data, lang, section=section)]),
            media_type="application/pdf",
            headers={"Content-Disposition": _content_disposition(_filename(section, lang, "pdf"))},
        )

    if section == "summary":
        if fmt == "csv":
            summary = data.get("summary") or {}
            rows = [[meta[lang], summary.get(key, 0)] for key, meta in SUMMARY_LABELS.items()]
            return _csv_response([PDF_LABELS[lang]["concept"], PDF_LABELS[lang]["value"]], rows, _filename("summary", lang, "csv"))
        wb = Workbook()
        wb.remove(wb.active)
        _write_summary_sheet(wb, data, lang)
        stream = io.BytesIO()
        wb.save(stream)
        stream.seek(0)
        return StreamingResponse(
            iter([stream.getvalue()]),
            media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            headers={"Content-Disposition": _content_disposition(_filename("summary", lang, "xlsx"))},
        )

    if fmt == "csv":
        headers = [col["label"][lang] for col in COLUMNS[section]]
        rows = format_rows(section, data["rows"], lang)
        totals = data.get("totals") or {}
        money_keys = MONEY_KEYS.get(section, ())
        no_locked = (data.get("summary") or {}).get("tax_book_state") in (
            "NO_LOCKED_RUN", "PARTIAL_LOCKED"
        )
        if no_locked:
            message = (data.get("summary") or {}).get("message") or ""
            rows = [[message] + [""] * max(len(headers) - 1, 0)]
        elif any(key in totals for key in money_keys):
            total_row = [""] * len(headers)
            if headers:
                total_row[0] = TOTAL_LABEL[lang]
            for idx, col in enumerate(COLUMNS[section]):
                if col["key"] in money_keys:
                    total_row[idx] = totals.get(col["key"], 0)
            rows.append(total_row)
        return _csv_response(headers, rows, _filename(section, lang, "csv"))

    wb = Workbook()
    wb.remove(wb.active)
    _write_data_sheet(wb, data, lang)
    stream = io.BytesIO()
    wb.save(stream)
    stream.seek(0)
    return StreamingResponse(
        iter([stream.getvalue()]),
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": _content_disposition(_filename(section, lang, "xlsx"))},
    )


PDF_SECTION_TITLES = {
    "summary": {"es": "Resumen Ejecutivo", "zh": "经营汇总", "en": "Executive Summary"},
    "sales": {"es": "Resumen de Ventas", "zh": "销售汇总", "en": "Sales Summary"},
    "sales_book": {"es": "Libro de Ventas", "zh": "销售台账", "en": "Sales Book"},
    "purchases_book": {"es": "Libro de Compras", "zh": "采购台账", "en": "Purchases Book"},
    "vat_summary": {"es": "Resumen IVA", "zh": "IVA 汇总", "en": "VAT Summary"},
    "purchases": {"es": "Resumen de Compras", "zh": "采购汇总", "en": "Purchases Summary"},
}

PDF_SECTION_METRICS = {
    "summary": list(SUMMARY_LABELS.keys()),
    "sales_book": ["base_bs", "exempt_bs", "iva_bs", "igtf_bs", "total_bs", "retencion_bs", "base_usd", "exempt_usd", "iva_usd", "igtf_usd", "total_usd"],
    "purchases_book": ["base_bs", "exempt_bs", "iva_bs", "igtf_bs", "total_bs", "retencion_bs", "base_usd", "exempt_usd", "iva_usd", "igtf_usd", "total_usd"],
    "vat_summary": [],
    "sales": [
        "revenue_net", "revenue_total", "tax", "igtf", "collected",
        "cost", "gross_profit", "margin", "orders", "avg_ticket",
    ],
    "purchases": ["purchase_total", "purchase_payable"],
}

PDF_SUPPLIER_LABELS = {
    "es": {"title": "Compras por proveedor", "supplier": "Proveedor", "orders": "Órdenes", "total": "Total USD", "payable": "Por pagar"},
    "zh": {"title": "按供应商汇总", "supplier": "供应商", "orders": "单数", "total": "金额（USD）", "payable": "应付"},
    "en": {"title": "Purchases by Supplier", "supplier": "Supplier", "orders": "Orders", "total": "Total USD", "payable": "Payable"},
}


def _clean(value) -> str:
    """占位符（-/N/A/None）按空值处理。"""
    text = str(value or "").strip()
    return "" if text in ("-", "N/A", "None") else text


PDF_DETAIL_COLUMNS = {
    "sales": [
        {"key": "order_no", "es": "Nro. Orden", "zh": "订单号", "en": "Order No.", "w": 34},
        {"key": "created_at", "es": "Fecha", "zh": "日期", "en": "Date", "w": 22},
        {"key": "client_name", "es": "Cliente", "zh": "客户", "en": "Client", "w": 46},
        {"key": "payment_method", "es": "Método", "zh": "支付方式", "en": "Payment", "w": 26},
        {"key": "total_usd", "es": "Total USD", "zh": "总额 USD", "en": "Total USD", "w": 24, "money": True},
        {"key": "status", "es": "Estado", "zh": "状态", "en": "Status", "w": 26},
    ],
    "sales_book": [
        {"key": "date", "es": "Fecha", "zh": "日期", "en": "Date", "w": 17},
        {"key": "doc_no", "es": "Documento", "zh": "单据号", "en": "Document", "w": 24},
        {"key": "party_name", "es": "Razón social", "zh": "客户/供应商", "en": "Party", "w": 30},
        {"key": "party_rif", "es": "RIF / C.I.", "zh": "税号", "en": "RIF / ID", "w": 18},
        {"key": "bcv_rate_audit", "es": "Tasa BCV", "zh": "BCV 汇率", "en": "BCV Rate", "w": 15},
        {"key": "base_bs", "es": "Base Bs.", "zh": "底税 Bs.", "en": "Base Bs.", "w": 20, "money": True, "bs": True},
        {"key": "exempt_bs", "es": "Exento Bs.", "zh": "免税 Bs.", "en": "Exempt Bs.", "w": 17, "money": True, "bs": True},
        {"key": "iva_bs", "es": "IVA Bs.", "zh": "IVA Bs.", "en": "VAT Bs.", "w": 16, "money": True, "bs": True},
        {"key": "igtf_bs", "es": "IGTF Bs.", "zh": "IGTF Bs.", "en": "IGTF Bs.", "w": 16, "money": True, "bs": True},
        {"key": "total_bs", "es": "Total Bs.", "zh": "总额 Bs.", "en": "Total Bs.", "w": 20, "money": True, "bs": True},
        {"key": "retencion_bs", "es": "Retención Bs.", "zh": "代扣 Bs.", "en": "Withholding Bs.", "w": 19, "money": True, "bs": True},
        {"key": "total_usd", "es": "Total USD", "zh": "总额 USD", "en": "Total USD", "w": 20, "money": True},
        {"key": "row_flags", "es": "Alertas", "zh": "告警", "en": "Flags", "w": 24},
    ],
    "purchases_book": [
        {"key": "date", "es": "Fecha", "zh": "日期", "en": "Date", "w": 17},
        {"key": "doc_no", "es": "Factura", "zh": "发票号", "en": "Invoice", "w": 24},
        {"key": "party_name", "es": "Proveedor", "zh": "供应商", "en": "Supplier", "w": 30},
        {"key": "party_rif", "es": "RIF / C.I.", "zh": "税号", "en": "RIF / ID", "w": 18},
        {"key": "bcv_rate_audit", "es": "Tasa BCV", "zh": "BCV 汇率", "en": "BCV Rate", "w": 15},
        {"key": "base_bs", "es": "Base Bs.", "zh": "底税 Bs.", "en": "Base Bs.", "w": 20, "money": True, "bs": True},
        {"key": "exempt_bs", "es": "Exento Bs.", "zh": "免税 Bs.", "en": "Exempt Bs.", "w": 17, "money": True, "bs": True},
        {"key": "iva_bs", "es": "IVA Bs.", "zh": "IVA Bs.", "en": "VAT Bs.", "w": 16, "money": True, "bs": True},
        {"key": "igtf_bs", "es": "IGTF Bs.", "zh": "IGTF Bs.", "en": "IGTF Bs.", "w": 16, "money": True, "bs": True},
        {"key": "total_bs", "es": "Total Bs.", "zh": "总额 Bs.", "en": "Total Bs.", "w": 20, "money": True, "bs": True},
        {"key": "retencion_bs", "es": "Retención Bs.", "zh": "代扣 Bs.", "en": "Withholding Bs.", "w": 19, "money": True, "bs": True},
        {"key": "total_usd", "es": "Total USD", "zh": "总额 USD", "en": "Total USD", "w": 20, "money": True},
        {"key": "row_flags", "es": "Alertas", "zh": "告警", "en": "Flags", "w": 24},
    ],
    "vat_summary": [
        {"key": "month", "es": "Mes", "zh": "月份", "en": "Month", "w": 16},
        {"key": "sales_base_bs", "es": "Base Ventas Bs.", "zh": "销售基数 Bs.", "en": "Sales Base Bs.", "w": 20, "money": True, "bs": True},
        {"key": "sales_exempt_bs", "es": "Exento Ventas Bs.", "zh": "销售免税 Bs.", "en": "Sales Exempt Bs.", "w": 20, "money": True, "bs": True},
        {"key": "sales_iva_bs", "es": "IVA Ventas Bs.", "zh": "销售 IVA Bs.", "en": "Sales VAT Bs.", "w": 20, "money": True, "bs": True},
        {"key": "sales_igtf_bs", "es": "IGTF Ventas Bs.", "zh": "销售 IGTF Bs.", "en": "Sales IGTF Bs.", "w": 19, "money": True, "bs": True},
        {"key": "sales_total_bs", "es": "Total Ventas Bs.", "zh": "销售总额 Bs.", "en": "Sales Total Bs.", "w": 20, "money": True, "bs": True},
        {"key": "sales_retencion_bs", "es": "Retención Ventas Bs.", "zh": "销售代扣 Bs.", "en": "Sales Withh. Bs.", "w": 21, "money": True, "bs": True},
        {"key": "purchases_base_bs", "es": "Base Compras Bs.", "zh": "采购基数 Bs.", "en": "Purch. Base Bs.", "w": 20, "money": True, "bs": True},
        {"key": "purchases_exempt_bs", "es": "Exento Compras Bs.", "zh": "采购免税 Bs.", "en": "Purch. Exempt Bs.", "w": 20, "money": True, "bs": True},
        {"key": "purchases_iva_bs", "es": "IVA Compras Bs.", "zh": "采购 IVA Bs.", "en": "Purch. VAT Bs.", "w": 20, "money": True, "bs": True},
        {"key": "purchases_igtf_bs", "es": "IGTF Compras Bs.", "zh": "采购 IGTF Bs.", "en": "Purch. IGTF Bs.", "w": 19, "money": True, "bs": True},
        {"key": "purchases_total_bs", "es": "Total Compras Bs.", "zh": "采购总额 Bs.", "en": "Purch. Total Bs.", "w": 20, "money": True, "bs": True},
        {"key": "purchases_retencion_bs", "es": "Retención Compras Bs.", "zh": "采购代扣 Bs.", "en": "Purch. Withh. Bs.", "w": 21, "money": True, "bs": True},
    ],

    "purchases": [
        {"key": "po_no", "es": "Nro. Orden", "zh": "采购单号", "en": "PO No.", "w": 30},
        {"key": "created_at", "es": "Fecha", "zh": "日期", "en": "Date", "w": 21},
        {"key": "supplier_name", "es": "Proveedor", "zh": "供应商", "en": "Supplier", "w": 44},
        {"key": "total_amount_usd", "es": "Total USD", "zh": "总额 USD", "en": "Total USD", "w": 25, "money": True},
        {"key": "payable_amount_usd", "es": "Por pagar", "zh": "应付", "en": "Payable", "w": 25, "money": True},
        {"key": "due_date", "es": "Vence", "zh": "到期日", "en": "Due", "w": 21},
    ],
}

PDF_KPI_LABELS = {
    "sales": {
        "es": ["Ventas del período", "Órdenes", "Ticket promedio", "IVA + IGTF"],
        "zh": ["本期销售额", "订单数", "平均客单价", "税额合计"],
        "en": ["Sales in Period", "Orders", "Average Ticket", "Tax Total"],
    },
    "sales_book": {
        "es": ["Ventas del período (Bs.)", "IVA (Bs.)", "IGTF (Bs.)", "Documentos"],
        "zh": ["本期销售额 (Bs.)", "IVA (Bs.)", "IGTF (Bs.)", "单据数"],
        "en": ["Sales in Period (Bs.)", "VAT (Bs.)", "IGTF (Bs.)", "Documents"],
    },
    "purchases_book": {
        "es": ["Compras del período (Bs.)", "IVA (Bs.)", "IGTF (Bs.)", "Documentos"],
        "zh": ["本期采购额 (Bs.)", "IVA (Bs.)", "IGTF (Bs.)", "单据数"],
        "en": ["Purchases in Period (Bs.)", "VAT (Bs.)", "IGTF (Bs.)", "Documents"],
    },
    "vat_summary": {
        "es": ["IVA Ventas (Bs.)", "IVA Compras (Bs.)", "IGTF (Bs.)", "Meses"],
        "zh": ["销售 IVA (Bs.)", "采购 IVA (Bs.)", "IGTF (Bs.)", "月份数"],
        "en": ["Sales VAT (Bs.)", "Purchase VAT (Bs.)", "IGTF (Bs.)", "Months"],
    },
    "purchases": {
        "es": ["Compras del período", "Órdenes", "Recibido", "Por pagar"],
        "zh": ["本期采购额", "采购单数", "已收货", "应付"],
        "en": ["Purchases in Period", "Orders", "Received", "Payable"],
    },
}


def _fmt_status(value) -> str:
    return {
        "COMPLETED": "Completado", "REFUNDED": "Reembolsado", "PARTIAL_REFUND": "Reembolso parcial",
        "OPENING": "Saldo inicial", "PENDING": "Pendiente", "RECEIVED": "Cargado",
        "PARTIAL": "Parcial", "CANCELLED": "Anulado",
        "PAID": "Pagado", "UNPAID": "Pendiente",
    }.get(str(value or "").upper(), str(value or "-"))


def _fmt_payment(value) -> str:
    return {
        "Cash_USD": "Efectivo USD", "Cash_Bs": "Efectivo Bs", "Card_POS": "Punto de Venta",
        "Pago_Movil": "Pago Móvil", "Transfer_Bs": "Transferencia Bs", "Zelle": "Zelle",
        "USDT": "USDT", "Mixto": "Mixto",
    }.get(str(value or ""), str(value or "-"))


def _fmt_money(value) -> str:
    return f"{float(value or 0):,.2f}"


def _fmt_bs(value) -> str:
    return f"Bs {float(value or 0):,.2f}"


def _fmt_date(value) -> str:
    if isinstance(value, str):
        return value[:10]
    if hasattr(value, "strftime"):
        return value.strftime("%Y-%m-%d")
    return "-"


def _kpi_values(section: str, rows: list[dict]) -> list[str]:
    if section == "vat_summary":
        sales_iva = sum(float(r.get("sales_iva_bs") or 0) for r in rows)
        purchases_iva = sum(float(r.get("purchases_iva_bs") or 0) for r in rows)
        igtf = sum(float(r.get("sales_igtf_bs") or 0) for r in rows) + sum(
            float(r.get("purchases_igtf_bs") or 0) for r in rows
        )
        return [_fmt_bs(sales_iva), _fmt_bs(purchases_iva), _fmt_bs(igtf), f"{len(rows):,}"]
    if section == "purchases_book":
        total = sum(float(r.get("total_bs") or 0) for r in rows)
        iva = sum(float(r.get("iva_bs") or 0) for r in rows)
        igtf = sum(float(r.get("igtf_bs") or 0) for r in rows)
        return [_fmt_bs(total), _fmt_bs(iva), _fmt_bs(igtf), f"{len(rows):,}"]
    if section == "sales_book":
        total = sum(float(r.get("total_bs") or 0) for r in rows)
        iva = sum(float(r.get("iva_bs") or 0) for r in rows)
        igtf = sum(float(r.get("igtf_bs") or 0) for r in rows)
        return [_fmt_bs(total), _fmt_bs(iva), _fmt_bs(igtf), f"{len(rows):,}"]
    if section == "sales":
        total = sum(float(r.get("total_usd") or 0) for r in rows)
        tax = sum(float(r.get("tax_amount_usd") or 0) for r in rows) + sum(float(r.get("igtf_amount_usd") or 0) for r in rows)
        count = len(rows)
        return [_fmt_money(total), f"{count:,}", _fmt_money(total / count if count else 0), _fmt_money(tax)]
    total = sum(float(r.get("total_amount_usd") or 0) for r in rows)
    received = sum(float(r.get("received_amount_usd") or 0) for r in rows)
    payable = sum(float(r.get("payable_amount_usd") or 0) for r in rows)
    return [_fmt_money(total), f"{len(rows):,}", _fmt_money(received), _fmt_money(payable)]


def build_summary_pdf(session: Session, data: dict, lang: str, section: str = "summary") -> bytes:
    """A4 报表：经营汇总（KPI + Top 商品）/ 销售汇总 / 采购汇总（KPI + 明细）。"""
    from app.services.doc_pdf import _NumberedCanvas
    from app.services.pdf_theme import (
        HEAD_BG, INK, INK_SOFT, LINE, LINE_SOFT, MUTED, ZEBRA,
        GRID_WIDTH, HEAD_UNDERLINE_WIDTH,
    )

    lang = lang if lang in PDF_LABELS else "es"
    if section not in PDF_SECTION_METRICS:
        section = "summary"
    labels = PDF_LABELS[lang]
    summary = data.get("summary") or {}
    settings = session.exec(select(SystemSettings)).first() if session else None
    company_name = _clean(getattr(settings, "company_name", ""))
    rif = _clean(getattr(settings, "rif", ""))
    address = _clean(getattr(settings, "address", ""))
    phone = _clean(getattr(settings, "phone", ""))
    email = _clean(getattr(settings, "email", ""))
    rate = float(summary.get("bcv_rate") or getattr(settings, "bcv_rate", 0) or 0)
    title = PDF_SECTION_TITLES[section][lang]
    is_landscape = section in ("sales_book", "purchases_book", "vat_summary")
    content_width = 265 * mm if is_landscape else 178 * mm

    buffer = io.BytesIO()
    styles = getSampleStyleSheet()
    style_company = ParagraphStyle("RepCompany", parent=styles["Normal"], fontName=f"{FONT_FAMILY}-Bold",
                                   fontSize=15, leading=19, textColor=INK)
    style_company_meta = ParagraphStyle("RepCompanyMeta", parent=styles["Normal"], fontName=FONT_FAMILY,
                                        fontSize=7.5, leading=10, textColor=MUTED)
    style_title = ParagraphStyle("RepTitle", parent=styles["Normal"], fontName=f"{FONT_FAMILY}-Bold",
                                 fontSize=14, leading=18, alignment=2, textColor=INK)
    style_meta = ParagraphStyle("RepMeta", parent=styles["Normal"], fontName=FONT_FAMILY,
                                fontSize=7.5, leading=10.5, alignment=2, textColor=INK_SOFT)
    style_h2 = ParagraphStyle("RepH2", parent=styles["Normal"], fontName=f"{FONT_FAMILY}-Bold",
                              fontSize=10, leading=13, textColor=INK,
                              spaceBefore=8, spaceAfter=5)
    style_body = ParagraphStyle("RepBody", parent=styles["Normal"], fontName=FONT_FAMILY,
                                fontSize=8.5, leading=12, textColor=INK_SOFT)
    style_th = ParagraphStyle("RepTH", parent=styles["Normal"], fontName=f"{FONT_FAMILY}-Bold",
                              fontSize=8, leading=10.5, textColor=INK)
    style_td = ParagraphStyle("RepTD", parent=styles["Normal"], fontName=FONT_FAMILY, fontSize=8, leading=10.5)
    style_td_r = ParagraphStyle("RepTDR", parent=style_td, alignment=2)
    # 横向台账列多，字号和内边距单独压缩，避免 13 列挤成不可读。
    style_th_compact = ParagraphStyle("RepTHCompact", parent=style_th, fontSize=7.2, leading=9)
    style_td_compact = ParagraphStyle("RepTDCompact", parent=style_td, fontSize=7.2, leading=9.2)
    style_td_compact_r = ParagraphStyle("RepTDCompactR", parent=style_td_compact, alignment=2)

    def table_style(header_rows: int = 1, compact: bool = False):
        pad = 3 if compact else 5
        return TableStyle([
            ("BACKGROUND", (0, 0), (-1, header_rows - 1), HEAD_BG),
            ("LINEBELOW", (0, header_rows - 1), (-1, header_rows - 1), HEAD_UNDERLINE_WIDTH, INK_SOFT),
            ("ROWBACKGROUNDS", (0, header_rows), (-1, -1), [colors.white, ZEBRA]),
            ("GRID", (0, 0), (-1, -1), GRID_WIDTH, LINE),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("TOPPADDING", (0, 0), (-1, -1), pad),
            ("BOTTOMPADDING", (0, 0), (-1, -1), pad),
        ])

    meta_bits = [f"RIF: {rif}" if rif else "", address, phone, email]
    # 页眉只放客户自己的公司信息；没填就不占这一行，不回退成产品名。
    left = [Paragraph(company_name, style_company)] if company_name else []
    company_meta = " · ".join(bit for bit in meta_bits if bit)
    if company_meta:
        left.append(Paragraph(company_meta, style_company_meta))
    right = [
        Paragraph(title, style_title),
        Paragraph(f"{labels['period']}: {data.get('start_date') or '-'} — {data.get('end_date') or '-'}", style_meta),
        Paragraph(f"{labels['generated']}: {data.get('generated_at') or ''}", style_meta),
        Paragraph(f"{labels['rate']}: {rate:,.2f} Bs/USD", style_meta),
    ]
    header = Table([[left, right]], colWidths=[content_width * 0.62, content_width * 0.38])
    header.setStyle(TableStyle([
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 0),
        ("RIGHTPADDING", (0, 0), (-1, -1), 0),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
    ]))
    story = [header, Spacer(1, 8)]

    if section == "summary":
        story.append(Paragraph(labels["summary"], style_h2))
        rows = [[Paragraph(labels["concept"], style_th), Paragraph(labels["value"], style_th)]]
        for key in PDF_SECTION_METRICS["summary"]:
            meta = SUMMARY_LABELS.get(key)
            if not meta:
                continue
            raw = summary.get(key, 0)
            if meta["kind"] == "pct":
                text = "—" if raw is None else f"{float(raw):,.2f}%"
            elif meta["kind"] == "money":
                text = _fmt_money(raw)
            else:
                text = f"{int(raw or 0):,}"
            rows.append([Paragraph(meta[lang], style_td), Paragraph(text, style_td_r)])
        table = Table(rows, colWidths=[120 * mm, 58 * mm], repeatRows=1)
        table.setStyle(table_style())
        story.append(table)

        top_products = data.get("top_products") or []
        story.extend([Spacer(1, 6), Paragraph(labels["top"], style_h2)])
        if top_products:
            prow = [[Paragraph(labels["product"], style_th), Paragraph(labels["qty"], style_th), Paragraph(labels["amount"], style_th)]]
            for item in top_products:
                prow.append([
                    Paragraph(str(item.get("name") or item.get("code") or "-"), style_td),
                    Paragraph(format_qty(item.get("qty")), style_td_r),
                    Paragraph(_fmt_money(item.get("amount")), style_td_r),
                ])
            ptable = Table(prow, colWidths=[108 * mm, 20 * mm, 50 * mm], repeatRows=1)
            ptable.setStyle(table_style())
            story.append(ptable)
        else:
            story.append(Paragraph(labels["empty"], style_body))

    else:
        cols = PDF_DETAIL_COLUMNS[section]
        data_rows = data.get("rows") or []
        kpi_labels = PDF_KPI_LABELS[section][lang]
        kpi_values = _kpi_values(section, data_rows)
        kpi_label_style = ParagraphStyle("RepKpiLabel", parent=style_td, fontSize=7.5, textColor=MUTED)
        kpi_value_style = ParagraphStyle("RepKpiValue", parent=style_td, fontName=f"{FONT_FAMILY}-Bold", fontSize=9)
        kpi_cells = [[
            [Paragraph(kpi_labels[i], kpi_label_style), Paragraph(kpi_values[i], kpi_value_style)]
            for i in range(len(kpi_labels))
        ]]
        kpi_table = Table(kpi_cells, colWidths=[content_width / len(kpi_labels)] * len(kpi_labels))
        kpi_table.setStyle(TableStyle([
            ("BOX", (0, 0), (-1, -1), HEAD_UNDERLINE_WIDTH, LINE),
            ("INNERGRID", (0, 0), (-1, -1), 0.3, LINE_SOFT),
            ("BACKGROUND", (0, 0), (-1, -1), HEAD_BG),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("TOPPADDING", (0, 0), (-1, -1), 6),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
            ("LEFTPADDING", (0, 0), (-1, -1), 8),
        ]))
        story.extend([kpi_table, Spacer(1, 8)])

        cell_style_th = style_th_compact if is_landscape else style_th
        cell_style = style_td_compact if is_landscape else style_td
        cell_style_r = style_td_compact_r if is_landscape else style_td_r
        header_row = [Paragraph(col[lang], cell_style_th) for col in cols]
        table_data = [header_row]
        for row in data_rows:
            cells = []
            for col in cols:
                raw = row.get(col["key"])
                key = col["key"]
                if isinstance(raw, (list, tuple)):
                    text = ", ".join(str(item) for item in raw) or "-"
                elif col.get("money"):
                    text = _fmt_bs(raw) if col.get("bs") else _fmt_money(raw)
                elif key in ("bcv_rate", "bcv_rate_audit"):
                    text = f"{float(raw or 0):,.2f}"
                elif key.endswith("_at") or key.endswith("_date"):
                    text = _fmt_date(raw)
                elif key == "payment_method":
                    text = _fmt_payment(raw)
                elif key.endswith("status"):
                    text = _fmt_status(raw)
                else:
                    text = str(raw or "-")
                cells.append(Paragraph(text, cell_style_r if col.get("money") or key in ("bcv_rate", "bcv_rate_audit") else cell_style))
            table_data.append(cells)
        if not data_rows:
            empty_text = (data.get("summary") or {}).get("message") or labels["empty"]
            table_data.append([Paragraph(empty_text, style_body)] + ["" for _ in cols[1:]])
        detail = Table(table_data, colWidths=[col["w"] * mm for col in cols], repeatRows=1)
        detail.setStyle(table_style(compact=is_landscape))
        story.append(detail)

    doc = BaseDocTemplate(
        buffer,
        pagesize=landscape(A4) if is_landscape else A4,
        leftMargin=16 * mm,
        rightMargin=16 * mm,
        topMargin=16 * mm,
        bottomMargin=30 * mm,
        title=title,
        author=company_name,
    )
    frame_height = 164 * mm if is_landscape else 251 * mm
    doc.addPageTemplates([
        PageTemplate(
            id="report",
            frames=[Frame(16 * mm, 30 * mm, content_width, frame_height, id="body")],
        )
    ])
    doc.build(
        story,
        canvasmaker=lambda *args, **kwargs: _NumberedCanvas(*args, footer_note=labels["footer"], **kwargs),
    )
    buffer.seek(0)
    return buffer.getvalue()
