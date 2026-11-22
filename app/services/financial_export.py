"""Finanzas 利润报表导出：后端统一聚合 + Resumen / Detalle Diario 双工作表。"""

from __future__ import annotations

import csv
import io
from datetime import date, datetime, timedelta
from typing import Optional

from fastapi.responses import StreamingResponse
from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter
from sqlalchemy import func
from sqlalchemy.orm import selectinload
from sqlmodel import Session, select

from app.models import Client, Expense, Order, PayrollCost, PayrollPeriod, _VENEZUELA_TZ
from app.services.payroll_dedupe import legacy_expense_covered, posted_cost_ranges
from app.services.export_builder import normalize_lang
from app.services.fx import get_effective_rate

LANG_TAG = {"es": "ES", "zh": "ZH", "en": "EN"}

LABELS = {
    "es": {
        "title": "Informe de Ganancias",
        "period": "Período",
        "rate": "Tasa BCV",
        "summarySheet": "Resumen",
        "detailSheet": "Detalle Diario",
        "concept": "Concepto",
        "usd": "USD",
        "ves": "Bs.",
        "revenue": "Ingresos Totales",
        "cost": "Costo Total",
        "expenses": "Gastos Diarios",
        "payroll": "Costo de Nómina",
        "debt": "Cuentas por Cobrar",
        "netProfit": "Utilidad Neta",
        "orders": "Órdenes",
        "orderNo": "Nro. Orden",
        "date": "Fecha",
        "payment": "Método de Pago",
        "revenueUsd": "Ingresos (USD)",
        "revenueVes": "Ingresos (VES)",
        "costUsd": "Costo (USD)",
        "profitUsd": "Ganancia (USD)",
        "profitVes": "Ganancia (Bs.)",
        "empty": "Sin transacciones en este período",
    },
    "zh": {
        "title": "利润报告",
        "period": "期间",
        "rate": "BCV 汇率",
        "summarySheet": "汇总",
        "detailSheet": "每日明细",
        "concept": "项目",
        "usd": "美元",
        "ves": "玻利瓦尔",
        "revenue": "总收入",
        "cost": "总成本",
        "expenses": "日常支出",
        "payroll": "工资成本",
        "debt": "应收账款",
        "netProfit": "净利润",
        "orders": "订单数",
        "orderNo": "订单号",
        "date": "日期",
        "payment": "支付方式",
        "revenueUsd": "收入（USD）",
        "revenueVes": "收入（VES）",
        "costUsd": "成本（USD）",
        "profitUsd": "利润（USD）",
        "profitVes": "利润（Bs.）",
        "empty": "本期间无交易",
    },
    "en": {
        "title": "Profit Report",
        "period": "Period",
        "rate": "BCV Rate",
        "summarySheet": "Summary",
        "detailSheet": "Daily Detail",
        "concept": "Concept",
        "usd": "USD",
        "ves": "Bs.",
        "revenue": "Total Revenue",
        "cost": "Total Cost",
        "expenses": "Daily Expenses",
        "payroll": "Payroll Cost",
        "debt": "Accounts Receivable",
        "netProfit": "Net Profit",
        "orders": "Orders",
        "orderNo": "Order No.",
        "date": "Date",
        "payment": "Payment Method",
        "revenueUsd": "Revenue (USD)",
        "revenueVes": "Revenue (VES)",
        "costUsd": "Cost (USD)",
        "profitUsd": "Profit (USD)",
        "profitVes": "Profit (Bs.)",
        "empty": "No transactions in this period",
    },
}

PAYMENT_LABELS = {
    "es": {
        "CARD_POS": "Punto de Venta",
        "PAGO_MOVIL": "Pago Móvil",
        "CASH_BS": "Efectivo Bs.",
        "CASH_USD": "Efectivo USD",
        "MIXTO": "Pago Mixto",
        "TRANSFER": "Transferencia",
        "ZELLE": "Zelle",
    },
    "zh": {
        "CARD_POS": "POS 刷卡",
        "PAGO_MOVIL": "移动支付",
        "CASH_BS": "玻利瓦尔现金",
        "CASH_USD": "美元现金",
        "MIXTO": "混合支付",
        "TRANSFER": "银行转账",
        "ZELLE": "Zelle",
    },
    "en": {
        "CARD_POS": "POS Card",
        "PAGO_MOVIL": "Mobile Payment",
        "CASH_BS": "Cash Bs.",
        "CASH_USD": "Cash USD",
        "MIXTO": "Mixed Payment",
        "TRANSFER": "Bank Transfer",
        "ZELLE": "Zelle",
    },
}


def _parse_range(start_date: Optional[str], end_date: Optional[str]) -> tuple[date, date]:
    today = datetime.now(_VENEZUELA_TZ).date()
    start = date(today.year, today.month, 1)
    end = today
    if start_date:
        start = datetime.strptime(start_date, "%Y-%m-%d").date()
    if end_date:
        end = datetime.strptime(end_date, "%Y-%m-%d").date()
    if end < start:
        raise ValueError("end_date must be >= start_date")
    return start, end


def _payment_label(method: str, lang: str) -> str:
    key = (method or "CASH_USD").upper()
    labels = PAYMENT_LABELS[lang]
    for token, label in (
        ("CARD_POS", "CARD_POS"),
        ("PAGO_MOVIL", "PAGO_MOVIL"),
        ("CASH_BS", "CASH_BS"),
        ("CASH_USD", "CASH_USD"),
        ("MIXTO", "MIXTO"),
        ("MIX", "MIXTO"),
        ("ZELLE", "ZELLE"),
        ("TRANSFER", "TRANSFER"),
    ):
        if token in key:
            return labels[label]
    return method or "-"


def collect_financial_report(
    session: Session, start_date: Optional[str], end_date: Optional[str], lang: str
) -> dict:
    """按财务页同一口径聚合：已完成订单的收入/成本、区间支出、客户应收。"""
    lang = normalize_lang(lang)
    labels = LABELS[lang]
    start, end = _parse_range(start_date, end_date)
    start_dt = datetime.combine(start, datetime.min.time())
    end_dt = datetime.combine(end + timedelta(days=1), datetime.min.time())
    bcv = float(get_effective_rate().rate)

    orders = session.exec(
        select(Order)
        .options(selectinload(Order.items))
        .where(Order.status == "COMPLETED")
        .where(Order.created_at >= start_dt, Order.created_at < end_dt)
        .order_by(Order.id.asc())
    ).all()

    total_revenue = 0.0
    total_cost = 0.0
    rows = []
    for order in orders:
        revenue = float(order.total_usd or 0.0)
        cost = sum(
            float(item.cost_price_usd or 0.0) * int(item.quantity or 0)
            for item in (order.items or [])
        )
        total_revenue += revenue
        total_cost += cost
        rows.append({
            "order_no": order.order_no,
            "date": order.created_at.strftime("%Y-%m-%d %H:%M:%S") if order.created_at else "",
            "payment": _payment_label(order.payment_method, lang),
            "revenue_usd": round(revenue, 2),
            "revenue_ves": round(revenue * bcv, 2),
            "cost_usd": round(cost, 2),
            "profit_usd": round(revenue - cost, 2),
            "profit_ves": round((revenue - cost) * bcv, 2),
        })

    expenses = float(session.exec(
        select(func.coalesce(func.sum(Expense.amount), 0.0))
        .where(Expense.expense_date >= start.isoformat())
        .where(Expense.expense_date <= end.isoformat())
        .where(Expense.currency == "USD")
        .where(Expense.is_payroll_legacy == False)
    ).one())
    expenses_bs = float(session.exec(
        select(func.coalesce(
            func.sum(Expense.amount / func.nullif(Expense.exchange_rate, 0)), 0.0
        ))
        .where(Expense.expense_date >= start.isoformat())
        .where(Expense.expense_date <= end.isoformat())
        .where(Expense.currency != "USD")
        .where(Expense.is_payroll_legacy == False)
    ).one())
    total_expenses = round(expenses + expenses_bs, 2)

    legacy_payroll = 0.0
    covered_ranges = posted_cost_ranges(session)
    legacy_rows = session.exec(
        select(Expense)
        .where(Expense.expense_date >= start.isoformat())
        .where(Expense.expense_date <= end.isoformat())
        .where(Expense.is_payroll_legacy == True)
    ).all()
    for row in legacy_rows:
        if legacy_expense_covered(row.expense_date, covered_ranges):
            continue
        if (row.currency or "USD").upper() == "USD":
            legacy_payroll += float(row.amount or 0)
        else:
            legacy_payroll += float(row.amount or 0) / float(row.exchange_rate or 1)
    legacy_payroll = round(legacy_payroll, 2)

    payroll_cost = float(session.exec(
        select(func.coalesce(func.sum(PayrollCost.total_cost_usd), 0.0))
        .join(PayrollPeriod, PayrollPeriod.id == PayrollCost.period_id)
        .where(PayrollCost.status == "POSTED")
        .where(PayrollPeriod.period_end >= start.isoformat())
        .where(PayrollPeriod.period_start <= end.isoformat())
    ).one())

    total_debt = float(session.exec(
        select(func.coalesce(func.sum(Client.debt), 0.0))
    ).one())

    return {
        "lang": lang,
        "labels": labels,
        "start": start.isoformat(),
        "end": end.isoformat(),
        "bcv": bcv,
        "total_revenue_usd": round(total_revenue, 2),
        "total_cost_usd": round(total_cost, 2),
        "total_expenses_usd": total_expenses,
        "total_payroll_cost_usd": round(payroll_cost + legacy_payroll, 2),
        "total_legacy_payroll_usd": legacy_payroll,
        "total_debt_usd": round(total_debt, 2),
        "net_profit_usd": round(total_revenue - total_cost - total_expenses - payroll_cost - legacy_payroll, 2),
        "order_count": len(rows),
        "rows": rows,
    }


def _csv_cell(value) -> str:
    text = "" if value is None else str(value)
    return '"' + text.replace('"', '""') + '"' if any(c in text for c in (",", '"', "\n")) else text


def _csv_row(*cells) -> str:
    return ",".join(_csv_cell(cell) for cell in cells)


def _csv_bytes(report: dict) -> bytes:
    labels = report["labels"]
    lines = [
        f"{labels['title']} ({report['start']} - {report['end']})",
        _csv_row(labels["rate"], report["bcv"]),
        "",
        f"【{labels['concept']}】",
        _csv_row(labels["revenue"], f"$ {report['total_revenue_usd']:.2f}", f"Bs. {report['total_revenue_usd'] * report['bcv']:.2f}"),
        _csv_row(labels["cost"], f"$ {report['total_cost_usd']:.2f}", f"Bs. {report['total_cost_usd'] * report['bcv']:.2f}"),
        _csv_row(labels["expenses"], f"$ {report['total_expenses_usd']:.2f}", f"Bs. {report['total_expenses_usd'] * report['bcv']:.2f}"),
        _csv_row(labels["payroll"], f"$ {report['total_payroll_cost_usd']:.2f}", f"Bs. {report['total_payroll_cost_usd'] * report['bcv']:.2f}"),
        _csv_row(labels["debt"], f"$ {report['total_debt_usd']:.2f}", f"Bs. {report['total_debt_usd'] * report['bcv']:.2f}"),
        _csv_row(labels["netProfit"], f"$ {report['net_profit_usd']:.2f}", f"Bs. {report['net_profit_usd'] * report['bcv']:.2f}"),
        "",
        f"【{labels['detailSheet']}】",
        _csv_row(
            labels["orderNo"], labels["date"], labels["payment"],
            labels["revenueUsd"], labels["revenueVes"], labels["costUsd"],
            labels["profitUsd"], labels["profitVes"],
        ),
    ]
    for row in report["rows"]:
        lines.append(_csv_row(
            row["order_no"], row["date"], row["payment"], f"{row['revenue_usd']:.2f}",
            f"{row['revenue_ves']:.2f}", f"{row['cost_usd']:.2f}",
            f"{row['profit_usd']:.2f}", f"{row['profit_ves']:.2f}",
        ))
    if not report["rows"]:
        lines.append(labels["empty"])
    return ("\ufeff" + "\n".join(lines) + "\n").encode("utf-8")


def _style_header(cell) -> None:
    cell.fill = PatternFill("solid", fgColor="1E293B")
    cell.font = Font(color="FFFFFF", bold=True)
    cell.alignment = Alignment(horizontal="center", vertical="center")


def _xlsx_bytes(report: dict) -> bytes:
    labels = report["labels"]
    wb = Workbook()

    summary = wb.active
    summary.title = labels["summarySheet"]
    summary.merge_cells("A1:C1")
    summary["A1"] = labels["title"]
    summary["A1"].font = Font(size=16, bold=True, color="FFFFFF")
    summary["A1"].fill = PatternFill("solid", fgColor="1E293B")
    summary["A1"].alignment = Alignment(horizontal="center", vertical="center")
    summary.row_dimensions[1].height = 30

    summary["A2"] = labels["period"]
    summary["B2"] = f"{report['start']} - {report['end']}"
    summary["A3"] = labels["rate"]
    summary["B3"] = report["bcv"]
    summary["A4"] = labels["orders"]
    summary["B4"] = report["order_count"]
    for row in (2, 3, 4):
        summary[f"A{row}"].font = Font(bold=True)
        summary[f"B{row}"].alignment = Alignment(horizontal="left")

    summary.append([])
    summary.append([labels["concept"], labels["usd"], labels["ves"]])
    header_row = summary.max_row
    for cell in summary[header_row]:
        _style_header(cell)
    for label, usd in (
        (labels["revenue"], report["total_revenue_usd"]),
        (labels["cost"], report["total_cost_usd"]),
        (labels["expenses"], report["total_expenses_usd"]),
        (labels["payroll"], report["total_payroll_cost_usd"]),
        (labels["debt"], report["total_debt_usd"]),
        (labels["netProfit"], report["net_profit_usd"]),
    ):
        summary.append([label, round(usd, 2), round(usd * report["bcv"], 2)])
    for row in summary.iter_rows(min_row=header_row + 1, max_row=summary.max_row):
        row[1].number_format = '#,##0.00'
        row[2].number_format = '#,##0.00'
        if row[0].value == labels["netProfit"]:
            for cell in row:
                cell.font = Font(bold=True)
    summary.column_dimensions["A"].width = 30
    summary.column_dimensions["B"].width = 20
    summary.column_dimensions["C"].width = 20

    detail = wb.create_sheet(labels["detailSheet"])
    detail.append([
        labels["orderNo"], labels["date"], labels["payment"],
        labels["revenueUsd"], labels["revenueVes"], labels["costUsd"],
        labels["profitUsd"], labels["profitVes"],
    ])
    for cell in detail[1]:
        _style_header(cell)
    for row in report["rows"]:
        detail.append([
            row["order_no"], row["date"], row["payment"], row["revenue_usd"],
            row["revenue_ves"], row["cost_usd"], row["profit_usd"], row["profit_ves"],
        ])
    detail.freeze_panes = "A2"
    detail.auto_filter.ref = f"A1:H{max(detail.max_row, 1)}"
    for col in range(4, 9):
        for cell in detail[get_column_letter(col)][1:]:
            cell.number_format = '#,##0.00'
    widths = [18, 20, 20, 16, 16, 14, 16, 16]
    for idx, width in enumerate(widths, start=1):
        detail.column_dimensions[get_column_letter(idx)].width = width

    output = io.BytesIO()
    wb.save(output)
    output.seek(0)
    return output.getvalue()


def _pdf_bytes(report: dict) -> bytes:
    """利润报表 PDF：汇总 + 每日明细，A4 横版。"""
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4, landscape
    from reportlab.lib.styles import ParagraphStyle
    from reportlab.lib.units import mm
    from reportlab.pdfgen import canvas as pdf_canvas
    from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
    from xml.sax.saxutils import escape as xml_escape
    from app.services.quotation_pdf import FONT_FAMILY

    labels = report["labels"]
    page = landscape(A4)
    margin = 10 * mm
    available = page[0] - margin * 2
    style_title = ParagraphStyle("FinTitle", fontName=f"{FONT_FAMILY}-Bold", fontSize=15, leading=19, textColor=colors.HexColor("#0F172A"))
    style_meta = ParagraphStyle("FinMeta", fontName=FONT_FAMILY, fontSize=8, leading=11, textColor=colors.HexColor("#64748B"))
    style_head = ParagraphStyle("FinHead", fontName=f"{FONT_FAMILY}-Bold", fontSize=8, leading=10, textColor=colors.white, alignment=1)
    style_cell = ParagraphStyle("FinCell", fontName=FONT_FAMILY, fontSize=7.5, leading=10, textColor=colors.HexColor("#1F2937"))
    style_right = ParagraphStyle("FinRight", parent=style_cell, alignment=2)

    def table_style():
        return TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0F172A")),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F8FAFC")]),
            ("GRID", (0, 0), (-1, -1), 0.3, colors.HexColor("#CBD5E1")),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("LEFTPADDING", (0, 0), (-1, -1), 3),
            ("RIGHTPADDING", (0, 0), (-1, -1), 3),
            ("TOPPADDING", (0, 0), (-1, -1), 3),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
        ])

    summary_rows = [
        [Paragraph(xml_escape(labels["concept"]), style_head), Paragraph(xml_escape(labels["usd"]), style_head), Paragraph(xml_escape(labels["ves"]), style_head)],
    ]
    for label, usd in (
        (labels["revenue"], report["total_revenue_usd"]),
        (labels["cost"], report["total_cost_usd"]),
        (labels["expenses"], report["total_expenses_usd"]),
        (labels["payroll"], report["total_payroll_cost_usd"]),
        (labels["debt"], report["total_debt_usd"]),
        (labels["netProfit"], report["net_profit_usd"]),
    ):
        summary_rows.append([
            Paragraph(xml_escape(label), style_cell),
            Paragraph(f"{float(usd):,.2f}", style_right),
            Paragraph(f"{float(usd) * report['bcv']:,.2f}", style_right),
        ])
    summary_table = Table(summary_rows, colWidths=[available * 0.5, available * 0.25, available * 0.25], repeatRows=1)
    summary_table.setStyle(table_style())

    keys = [("order_no", "orderNo"), ("date", "date"), ("payment", "payment"), ("revenue_usd", "revenueUsd"), ("revenue_ves", "revenueVes"), ("cost_usd", "costUsd"), ("profit_usd", "profitUsd"), ("profit_ves", "profitVes")]
    detail_rows = [[Paragraph(xml_escape(labels[label_key]), style_head) for _, label_key in keys]]
    for row in report["rows"]:
        cells = []
        for idx, (key, _) in enumerate(keys):
            value = row.get(key, "")
            if idx >= 3:
                try:
                    value = f"{float(value):,.2f}"
                except (TypeError, ValueError):
                    value = str(value)
            cells.append(Paragraph(xml_escape(str(value)), style_right if idx >= 3 else style_cell))
        detail_rows.append(cells)
    if not report["rows"]:
        detail_rows.append([Paragraph(xml_escape(labels["empty"]), style_cell)] + [Paragraph("", style_cell) for _ in keys[1:]])

    widths = [0.14, 0.14, 0.15, 0.12, 0.12, 0.11, 0.11, 0.11]
    detail_table = Table(detail_rows, colWidths=[available * w for w in widths], repeatRows=1)
    detail_table.setStyle(table_style())

    buffer = io.BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=page, leftMargin=margin, rightMargin=margin, topMargin=11 * mm, bottomMargin=12 * mm, title=labels["title"])
    story = [
        Paragraph(xml_escape(labels["title"]), style_title),
        Paragraph(f"{labels['period']}: {report['start']} — {report['end']}  ·  {labels['rate']}: {report['bcv']:,.2f} Bs/$", style_meta),
        Spacer(1, 7),
        summary_table,
        Spacer(1, 10),
        Paragraph(xml_escape(labels["detailSheet"]), ParagraphStyle("FinH2", fontName=f"{FONT_FAMILY}-Bold", fontSize=10, leading=13, textColor=colors.HexColor("#0F172A"))),
        Spacer(1, 4),
        detail_table,
    ]

    def _footer(canvas: pdf_canvas.Canvas, _doc):
        canvas.saveState()
        canvas.setFont(FONT_FAMILY, 7)
        canvas.setFillColor(colors.HexColor("#94A3B8"))
        canvas.drawString(margin, 7 * mm, "TOS ERP")
        canvas.drawRightString(page[0] - margin, 7 * mm, str(canvas.getPageNumber()))
        canvas.restoreState()

    doc.build(story, onFirstPage=_footer, onLaterPages=_footer)
    buffer.seek(0)
    return buffer.getvalue()


def build_financial_export(
    session: Session,
    start_date: Optional[str],
    end_date: Optional[str],
    lang: str,
    fmt: str,
) -> StreamingResponse:
    report = collect_financial_report(session, start_date, end_date, lang)
    lang = report["lang"]
    fmt = str(fmt).lower()
    if fmt not in {"xlsx", "csv", "pdf"}:
        fmt = "csv"
    if fmt == "xlsx":
        payload = _xlsx_bytes(report)
    elif fmt == "pdf":
        payload = _pdf_bytes(report)
    else:
        payload = _csv_bytes(report)
    media = {
        "xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        "pdf": "application/pdf",
        "csv": "text/csv",
    }[fmt]
    filename = f"Informe_Ganancias_{LANG_TAG[lang]}_{report['start']}_{report['end']}.{fmt}"
    return StreamingResponse(
        iter([payload]),
        media_type=media,
        headers={"Content-Disposition": f"attachment; filename={filename}"},
    )
