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
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
from sqlmodel import Session, select

from app.models import SystemSettings, _VENEZUELA_TZ
from app.services.quotation_pdf import FONT_FAMILY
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

LANG_TAG = {"es": "ES", "zh": "ZH", "en": "EN"}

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
    "margin": {"es": "Margen bruto", "zh": "毛利率", "en": "Gross Margin", "kind": "pct"},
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
        "footer": "Reporte generado automáticamente por TOS ERP.",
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
        "footer": "本报表由 TOS ERP 自动生成。",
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
        "footer": "This report was generated automatically by TOS ERP.",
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
    if any(key in totals for key in money_keys):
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
    ws.auto_filter.ref = f"A1:{get_column_letter(max(len(headers), 1))}{max(ws.max_row - (1 if any(key in totals for key in money_keys) else 0), 1)}"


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
        ws.append([meta[lang], summary.get(key, 0)])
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
        ws.append([item.get("name") or item.get("oem") or "-", item.get("qty", 0), item.get("amount", 0)])
        ws.cell(row=ws.max_row, column=3).number_format = "#,##0.00"

    ws.column_dimensions["A"].width = 42
    ws.column_dimensions["B"].width = 24
    ws.column_dimensions["C"].width = 18


def _analysis_value(col: dict, value, lang: str):
    if value is None:
        return ""
    if col.get("kind") in ("payment", "order_status", "po_status", "payment_status", "client_type"):
        from app.services.report_center import _value_label

        return _value_label(col["kind"], value, lang)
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
        ws.append([item.get("name") or item.get("oem") or "-", item.get("qty", 0), item.get("amount", 0)])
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


def build_multi_report_export(
    session: Session,
    *,
    reports: str,
    lang: str,
    fmt: str,
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
    q: str = "",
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
        if report and section in ("sales", "cash"):
            data = collect_analysis(
                session,
                section,
                report,
                lang=lang,
                mode=mode,
                start_date=start_date,
                end_date=end_date,
                q=q,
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
                q=q,
                actor_permissions=permissions,
                actor_role=role,
            )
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
    q: str = "",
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

    if section == "all":
        allowed = [s for s in REPORT_SECTIONS if actor_allowed(role, permissions, s)]
        if not allowed:
            raise PermissionError("all")
        wb = Workbook()
        wb.remove(wb.active)
        if "summary" in allowed:
            summary = collect_section(
                session,
                "summary",
                lang=lang,
                start_date=start_date,
                end_date=end_date,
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
                actor_permissions=permissions,
                actor_role=role,
            )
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
            q=q,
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
        q=q,
        actor_permissions=permissions,
        actor_role=role,
    )

    if fmt == "pdf":
        if section != "summary":
            raise ValueError("pdf_only_summary")
        return StreamingResponse(
            iter([build_summary_pdf(session, data, lang)]),
            media_type="application/pdf",
            headers={"Content-Disposition": _content_disposition(_filename("summary", lang, "pdf"))},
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
        if any(key in totals for key in money_keys):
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


def build_summary_pdf(session: Session, data: dict, lang: str) -> bytes:
    labels = PDF_LABELS[lang]
    summary = data.get("summary") or {}
    settings = session.exec(select(SystemSettings)).first()
    company_name = settings.company_name if settings else "TOS ERP"
    rif = settings.rif if settings else ""

    buffer = io.BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=letter,
        leftMargin=16 * mm,
        rightMargin=16 * mm,
        topMargin=15 * mm,
        bottomMargin=15 * mm,
        title=labels["title"],
    )
    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        "ReportTitle",
        parent=styles["Title"],
        fontName=f"{FONT_FAMILY}-Bold",
        fontSize=18,
        leading=22,
        textColor=colors.HexColor("#0F172A"),
        spaceAfter=8,
    )
    body_style = ParagraphStyle(
        "ReportBody",
        parent=styles["Normal"],
        fontName=FONT_FAMILY,
        fontSize=8.5,
        leading=12,
        textColor=colors.HexColor("#334155"),
    )
    h2_style = ParagraphStyle(
        "ReportH2",
        parent=styles["Heading2"],
        fontName=f"{FONT_FAMILY}-Bold",
        fontSize=11,
        leading=14,
        textColor=colors.HexColor("#0F172A"),
        spaceBefore=10,
        spaceAfter=6,
    )

    story = [
        Paragraph(labels["title"], title_style),
        Paragraph(f"{labels['company']}: {company_name}", body_style),
        Paragraph(f"{labels['rif']}: {rif or '-'}", body_style),
        Paragraph(
            f"{labels['period']}: {data.get('start_date')} — {data.get('end_date')}    "
            f"{labels['generated']}: {data.get('generated_at', '')}    "
            f"{labels['rate']}: {summary.get('bcv_rate', 0):,.2f}",
            body_style,
        ),
        Spacer(1, 10),
        Paragraph(labels["summary"], h2_style),
    ]

    rows = [[labels["concept"], labels["value"]]]
    for key, meta in SUMMARY_LABELS.items():
        value = summary.get(key, 0)
        if meta["kind"] == "pct":
            value = f"{float(value or 0):,.2f}%"
        elif meta["kind"] == "money":
            value = f"$ {float(value or 0):,.2f}"
        elif meta["kind"] == "int":
            value = f"{int(value or 0):,}"
        rows.append([meta[lang], value])

    table = Table(rows, colWidths=[100 * mm, 40 * mm], repeatRows=1)
    table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0F172A")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTNAME", (0, 0), (-1, 0), f"{FONT_FAMILY}-Bold"),
                ("FONTNAME", (0, 1), (-1, -1), FONT_FAMILY),
                ("FONTSIZE", (0, 0), (-1, -1), 8.5),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F8FAFC")]),
                ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#CBD5E1")),
                ("ALIGN", (1, 0), (1, -1), "RIGHT"),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("TOPPADDING", (0, 0), (-1, -1), 4),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
            ]
        )
    )
    story.append(table)

    top_products = data.get("top_products") or []
    if top_products:
        story.extend([Spacer(1, 8), Paragraph(labels["top"], h2_style)])
        prow = [[labels["product"], labels["qty"], labels["amount"]]]
        for item in top_products:
            prow.append(
                [
                    item.get("name") or item.get("oem") or "-",
                    f"{int(item.get('qty') or 0):,}",
                    f"$ {float(item.get('amount') or 0):,.2f}",
                ]
            )
        ptable = Table(prow, colWidths=[100 * mm, 18 * mm, 30 * mm], repeatRows=1)
        ptable.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0F172A")),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                    ("FONTNAME", (0, 0), (-1, 0), f"{FONT_FAMILY}-Bold"),
                    ("FONTNAME", (0, 1), (-1, -1), FONT_FAMILY),
                    ("FONTSIZE", (0, 0), (-1, -1), 8.5),
                    ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#CBD5E1")),
                    ("ALIGN", (1, 0), (-1, -1), "RIGHT"),
                    ("TOPPADDING", (0, 0), (-1, -1), 4),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
                ]
            )
        )
        story.append(ptable)

    story.extend([Spacer(1, 14), Paragraph(labels["footer"], body_style)])
    doc.build(story)
    buffer.seek(0)
    return buffer.getvalue()
