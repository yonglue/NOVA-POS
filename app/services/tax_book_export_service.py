"""SENIAT 税务账本官方导出（工作版）。

官方 PDF / TXT / XML 的列序和字段名仍等 D2/D3 样例；本模块先把三件套
做成同一数据源：草稿（DRAFT）输出标注 BORRADOR 水印，锁定/重出版输出正式件。
样例到位后只改列定义和序列化映射，不重新计算金额。
"""

from __future__ import annotations

import io
from dataclasses import dataclass
from datetime import date, datetime, timezone
from decimal import Decimal, ROUND_HALF_UP
from typing import Optional
from xml.etree import ElementTree as ET
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
from sqlmodel import Session, select
from app.services.money import amount_or_zero as _money, quantize_rate
from app.services.tax_book_service import run_hash_matches

from app.fiscal.models import FiscalDocument, TaxBookEntry, TaxBookRun, TaxProfile
from app.models import PurchaseOrder
from app.services.quotation_pdf import FONT_FAMILY
from app.services.pdf_theme import (
    BAND_BG, HEAD_BG, INK, INK_SOFT, LINE, MUTED, ZEBRA,
    GRID_WIDTH, HEAD_UNDERLINE_WIDTH,
)
from app.utils.timezone import VENEZUELA_TZ

EXPORT_FORMATS = {"pdf", "txt", "xml"}
TEMPLATE_VERSION = "PROVISIONAL-2026-12-08"
TEMPLATE_NOTE = (
    "Plantilla provisional. La secuencia y los nombres de columnas "
    "deben validarse contra el modelo oficial de SENIAT antes de declarar. "
    "Total = base + exento + IVA + IGTF."
)
PROVISIONAL_NOTE = f"BORRADOR: {TEMPLATE_NOTE}"

BOOK_LABELS = {
    "SALES": "Libro de Ventas",
    "PURCHASES": "Libro de Compras",
    "VAT": "Resumen de IVA",
}

MEDIA_TYPES = {
    "pdf": "application/pdf",
    "txt": "text/plain; charset=utf-8",
    "xml": "application/xml; charset=utf-8",
}

EXTENSIONS = {"pdf": "pdf", "txt": "txt", "xml": "xml"}

ZERO = Decimal("0.00")
CENT = Decimal("0.01")


class TaxBookExportError(ValueError):
    """导出层可识别的错误；API 层后续映射为 HTTP 错误。"""

    def __init__(self, code: str, message: str):
        self.code = code
        self.message = message
        super().__init__(message)


@dataclass(frozen=True)
class ExportColumn:
    key: str
    label: str
    kind: str = "text"  # text / date / money / pct
    width: float = 20 * mm


@dataclass(frozen=True)
class ExportResult:
    content: bytes
    filename: str
    media_type: str
    provisional: bool = True
    template_version: str = TEMPLATE_VERSION


SALES_COLUMNS: tuple[ExportColumn, ...] = (
    ExportColumn("date", "Fecha", "date", 17 * mm),
    ExportColumn("party_rif", "RIF", "text", 19 * mm),
    ExportColumn("party_name", "Razón social", "text", 32 * mm),
    ExportColumn("doc_no", "N° factura", "text", 23 * mm),
    ExportColumn("control_no", "N° control", "text", 22 * mm),
    ExportColumn("total", "Total incl. IVA", "money", 21 * mm),
    ExportColumn("exempt", "Ventas exentas", "money", 18 * mm),
    ExportColumn("base", "Base imponible", "money", 19 * mm),
    ExportColumn("aliquot", "Alícuota", "pct", 13 * mm),
    ExportColumn("iva", "IVA", "money", 17 * mm),
    ExportColumn("igtf_base", "Base IGTF", "money", 17 * mm),
    ExportColumn("igtf_pct", "% IGTF", "pct", 12 * mm),
    ExportColumn("igtf", "IGTF", "money", 16 * mm),
    ExportColumn("retencion_pct", "Retención %", "pct", 17 * mm),
    ExportColumn("retencion_bs", "Retención Bs", "money", 18 * mm),
)

PURCHASE_COLUMNS: tuple[ExportColumn, ...] = (
    ExportColumn("date", "Fecha", "date", 18 * mm),
    ExportColumn("party_rif", "RIF", "text", 20 * mm),
    ExportColumn("party_name", "Razón social", "text", 36 * mm),
    ExportColumn("doc_no", "N° factura", "text", 26 * mm),
    ExportColumn("control_no", "N° control", "text", 22 * mm),
    ExportColumn("total", "Total incl. IVA", "money", 22 * mm),
    ExportColumn("base", "Base imponible", "money", 21 * mm),
    ExportColumn("aliquot", "Alícuota", "pct", 14 * mm),
    ExportColumn("iva", "IVA", "money", 19 * mm),
    ExportColumn("igtf_base", "Base IGTF", "money", 18 * mm),
    ExportColumn("igtf_pct", "% IGTF", "pct", 13 * mm),
    ExportColumn("igtf", "IGTF", "money", 17 * mm),
    ExportColumn("retencion_pct", "Retención %", "pct", 17 * mm),
    ExportColumn("retencion_bs", "Retención Bs", "money", 18 * mm),
)


def _rate(value) -> Decimal:
    return quantize_rate(value, default=ZERO)


def _fmt_money(value) -> str:
    amount = _money(value)
    raw = f"{amount:,.2f}"
    return raw.replace(",", "X").replace(".", ",").replace("X", ".")


def _fmt_plain_money(value) -> str:
    return f"{_money(value):.2f}"


def _fmt_pct(value) -> str:
    return f"{_rate(value):.2f}".replace(".", ",")


def _fmt_plain_pct(value) -> str:
    return f"{_rate(value):.2f}"


def _fmt_date(value: Optional[date]) -> str:
    return value.strftime("%d/%m/%Y") if value else ""


def _tag_date(value: Optional[date]) -> str:
    return value.strftime("%Y-%m-%d") if value else ""


def _entry_date(
    entry: TaxBookEntry,
    docs: dict[int, FiscalDocument],
    orders: dict[int, PurchaseOrder],
) -> Optional[date]:
    if entry.source_type == "FISCAL_DOCUMENT":
        doc = docs.get(entry.source_id)
        if doc is not None:
            value = doc.fiscal_issued_at or doc.created_at
            if value.tzinfo is None:
                return value.date()
            return value.astimezone(VENEZUELA_TZ).date()
    elif entry.source_type == "PURCHASE_ORDER":
        order = orders.get(entry.source_id)
        if order is not None:
            value = order.received_at or order.created_at
            if value.tzinfo is None:
                value = value.replace(tzinfo=timezone.utc)
            return value.astimezone(VENEZUELA_TZ).date()
    return entry.created_at.date() if entry.created_at else None


def _load_sources(session: Session, entries: list[TaxBookEntry]):
    doc_ids = {
        entry.source_id
        for entry in entries
        if entry.source_type == "FISCAL_DOCUMENT" and entry.source_id
    }
    order_ids = {
        entry.source_id
        for entry in entries
        if entry.source_type == "PURCHASE_ORDER" and entry.source_id
    }
    docs = {
        doc.id: doc
        for doc in (
            session.exec(select(FiscalDocument).where(FiscalDocument.id.in_(doc_ids))).all()
            if doc_ids
            else []
        )
    }
    orders = {
        order.id: order
        for order in (
            session.exec(select(PurchaseOrder).where(PurchaseOrder.id.in_(order_ids))).all()
            if order_ids
            else []
        )
    }
    return docs, orders


def entry_dates(session: Session, entries: list[TaxBookEntry]) -> dict[int, Optional[date]]:
    """批量给账本行补业务日期；供 API 和导出共用，避免回读过期客户资料。"""
    docs, orders = _load_sources(session, entries)
    return {entry.id: _entry_date(entry, docs, orders) for entry in entries}


def _igtf_base(entry: TaxBookEntry) -> Decimal:
    return _money(entry.base_bs) + _money(entry.exempt_bs) + _money(entry.iva_bs)


def _igtf_pct(entry: TaxBookEntry) -> Decimal:
    base = _igtf_base(entry)
    igtf = _money(entry.igtf_bs)
    if igtf == 0 or base == 0:
        return Decimal("0.0000")
    return (igtf * Decimal("100") / base).quantize(Decimal("0.0001"), rounding=ROUND_HALF_UP)


def _row_payload(entry: TaxBookEntry, docs, orders) -> dict:
    return {
        "date": _entry_date(entry, docs, orders),
        "party_rif": entry.party_rif or "",
        "party_name": entry.party_name or "",
        "doc_no": entry.doc_no or "",
        "control_no": entry.control_no or "",
        "total": _money(entry.total_bs),
        "exempt": _money(entry.exempt_bs),
        "base": _money(entry.base_bs),
        "aliquot": _rate(entry.aliquot),
        "iva": _money(entry.iva_bs),
        "igtf_base": _igtf_base(entry),
        "igtf_pct": _igtf_pct(entry),
        "igtf": _money(entry.igtf_bs),
        "retencion_pct": _rate(entry.retencion_pct),
        "retencion_bs": _money(entry.retencion_bs),
    }


def _columns_for(book: str) -> tuple[ExportColumn, ...]:
    if book == "SALES":
        return SALES_COLUMNS
    if book == "PURCHASES":
        return PURCHASE_COLUMNS
    raise TaxBookExportError("BOOK_NOT_EXPORTABLE", f"Libro no exportable: {book}")


def _totals_for(columns: tuple[ExportColumn, ...], rows: list[dict]) -> dict:
    totals = {}
    for column in columns:
        if column.kind == "money":
            totals[column.key] = sum(
                (_money(row.get(column.key)) for row in rows), ZERO
            )
        elif column.kind == "pct":
            totals[column.key] = None
    return totals


def _is_draft(run: TaxBookRun) -> bool:
    return (run.status or "DRAFT").upper() == "DRAFT"


def _status_label(run: TaxBookRun) -> str:
    status = (run.status or "DRAFT").upper()
    return {
        "DRAFT": "BORRADOR",
        "LOCKED": "CERRADO",
        "REISSUED": "REEMITIDO",
    }.get(status, status)


def _template_note(run: TaxBookRun) -> str:
    return PROVISIONAL_NOTE if _is_draft(run) else TEMPLATE_NOTE


def _filename(run: TaxBookRun, fmt: str) -> str:
    book = "Ventas" if run.book == "SALES" else "Compras"
    start = run.period_start.strftime("%Y%m%d")
    end = run.period_end.strftime("%Y%m%d")
    suffix = "_BORRADOR" if _is_draft(run) else ""
    return (
        f"Libro_{book}_{start}_{end}_v{run.version}{suffix}."
        f"{EXTENSIONS[fmt]}"
    )


def _pdf_cell(value, kind: str) -> str:
    if kind == "date":
        return escape(_fmt_date(value))
    if kind == "money":
        return escape(_fmt_money(value))
    if kind == "pct":
        return escape(_fmt_pct(value))
    return escape(str(value or ""))


def _pdf_bytes(
    run: TaxBookRun,
    profile: TaxProfile,
    columns: tuple[ExportColumn, ...],
    rows: list[dict],
    totals: dict,
) -> bytes:
    buffer = io.BytesIO()
    title = BOOK_LABELS[run.book]
    page_width, _page_height = landscape(A4)
    doc = SimpleDocTemplate(
        buffer,
        pagesize=landscape(A4),
        leftMargin=8 * mm,
        rightMargin=8 * mm,
        topMargin=10 * mm,
        bottomMargin=20 * mm,
        title=f"{title} {run.period_start} / {run.period_end}",
        author="NOVA POS",
    )
    styles = {
        "title": ParagraphStyle(
            "LibroTitle",
            fontName=f"{FONT_FAMILY}-Bold",
            fontSize=15,
            leading=19,
            textColor=INK,
        ),
        "meta": ParagraphStyle(
            "LibroMeta",
            fontName=FONT_FAMILY,
            fontSize=7.5,
            leading=10,
            textColor=INK_SOFT,
        ),
        "th": ParagraphStyle(
            "LibroTH",
            fontName=f"{FONT_FAMILY}-Bold",
            fontSize=6.1,
            leading=7.2,
            textColor=INK,
            alignment=0,
        ),
        "td": ParagraphStyle(
            "LibroTD",
            fontName=FONT_FAMILY,
            fontSize=6.1,
            leading=7.4,
            textColor=INK,
        ),
        "td_r": ParagraphStyle(
            "LibroTDR",
            fontName=FONT_FAMILY,
            fontSize=6.1,
            leading=7.4,
            textColor=INK,
            alignment=2,
        ),
    }

    meta = (
        f"<b>RIF:</b> {escape(profile.rif)} &nbsp;&nbsp; "
        f"<b>Razón social:</b> {escape(profile.legal_name)} &nbsp;&nbsp; "
        f"<b>Período:</b> {_fmt_date(run.period_start)} al {_fmt_date(run.period_end)} "
        f"({run.period_kind}) &nbsp;&nbsp; "
        f"<b>Versión:</b> {run.version} &nbsp;&nbsp; "
        f"<b>Estado:</b> {_status_label(run)} &nbsp;&nbsp; "
        f"<b>Bandera:</b> {escape(run.status_flag or '-')}"
    )
    story = [
        Paragraph(title, styles["title"]),
        Spacer(1, 3 * mm),
        Paragraph(meta, styles["meta"]),
        Spacer(1, 2 * mm),
        Paragraph(
            f"<b>{escape(_template_note(run))}</b>",
            ParagraphStyle(
                "LibroWarn",
                parent=styles["meta"],
                textColor=colors.HexColor("#B45309"),
                fontSize=7,
            ),
        ),
        Spacer(1, 3 * mm),
    ]

    table_data = [[Paragraph(column.label, styles["th"]) for column in columns]]
    if rows:
        for row in rows:
            table_data.append(
                [
                    Paragraph(
                        _pdf_cell(row.get(column.key), column.kind),
                        styles["td_r"] if column.kind in {"money", "pct"} else styles["td"],
                    )
                    for column in columns
                ]
            )
    else:
        empty = ["NO HUBO ACTIVIDAD COMERCIAL"] + [""] * (len(columns) - 1)
        table_data.append([Paragraph(escape(value), styles["td"]) for value in empty])

    total_row = []
    for index, column in enumerate(columns):
        if index == 0:
            total_row.append(Paragraph("<b>TOTALES</b>", styles["td"]))
        elif column.kind in {"money", "pct"}:
            value = totals.get(column.key)
            total_row.append(
                Paragraph(
                    escape(_fmt_money(value) if column.kind == "money" else ""),
                    styles["td_r"],
                )
            )
        else:
            total_row.append(Paragraph("", styles["td"]))
    table_data.append(total_row)

    table = Table(table_data, colWidths=[column.width for column in columns], repeatRows=1)
    style = [
        ("BACKGROUND", (0, 0), (-1, 0), HEAD_BG),
        ("TEXTCOLOR", (0, 0), (-1, 0), INK),
        ("LINEBELOW", (0, 0), (-1, 0), HEAD_UNDERLINE_WIDTH, INK_SOFT),
        ("GRID", (0, 0), (-1, -1), GRID_WIDTH, LINE),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("ROWBACKGROUNDS", (0, 1), (-1, -2), [colors.white, ZEBRA]),
        ("BACKGROUND", (0, -1), (-1, -1), BAND_BG),
        ("FONTNAME", (0, -1), (-1, -1), f"{FONT_FAMILY}-Bold"),
    ]
    if not rows:
        style.append(("SPAN", (0, 1), (-1, 1)))
    table.setStyle(TableStyle(style))
    story.append(table)
    story.append(Spacer(1, 3 * mm))
    story.append(
        Paragraph(
            f"Generado: {datetime.now(VENEZUELA_TZ).strftime('%d/%m/%Y %H:%M:%S')} "
            f"&nbsp;&nbsp; Plantilla: {TEMPLATE_VERSION}",
            styles["meta"],
        )
    )

    def _footer(canvas, document):
        canvas.saveState()
        canvas.setFont(FONT_FAMILY, 6.5)
        canvas.setFillColor(MUTED)
        canvas.drawString(
            8 * mm,
            13 * mm,
            f"{title} · {_fmt_date(run.period_start)} - {_fmt_date(run.period_end)} · "
            f"v{run.version} · {_status_label(run)}",
        )
        canvas.drawRightString(
            page_width - 8 * mm,
            13 * mm,
            f"Página {canvas.getPageNumber()}",
        )
        # 只有草稿版才盖 BORRADOR 水印；锁定/重出版是正式导出件。
        if _is_draft(run):
            canvas.setFillColor(colors.Color(0.85, 0.85, 0.85, alpha=0.25))
            canvas.setFont(f"{FONT_FAMILY}-Bold", 38)
            canvas.saveState()
            canvas.translate(page_width / 2, 115 * mm)
            canvas.rotate(28)
            canvas.drawCentredString(0, 0, "BORRADOR")
            canvas.restoreState()
        canvas.restoreState()

    doc.build(story, onFirstPage=_footer, onLaterPages=_footer)
    return buffer.getvalue()


def _txt_bytes(
    run: TaxBookRun,
    profile: TaxProfile,
    columns: tuple[ExportColumn, ...],
    rows: list[dict],
    totals: dict,
) -> bytes:
    title = BOOK_LABELS[run.book]
    lines = [
        f"# {_template_note(run)}",
        f"# {title}",
        f"# RIF\t{profile.rif}",
        f"# Razón social\t{profile.legal_name}",
        f"# Período\t{_fmt_date(run.period_start)}\t{_fmt_date(run.period_end)}",
        f"# Versión\t{run.version}",
        f"# Estado\t{_status_label(run)}",
        f"# Bandera\t{run.status_flag or '-'}",
        f"# Plantilla\t{TEMPLATE_VERSION}",
        "\t".join(column.label for column in columns),
    ]

    def _value(value, kind):
        if kind == "date":
            return _fmt_date(value)
        if kind == "money":
            return _fmt_plain_money(value)
        if kind == "pct":
            return _fmt_plain_pct(value)
        return str(value or "")

    if rows:
        for row in rows:
            lines.append(
                "\t".join(_value(row.get(column.key), column.kind) for column in columns)
            )
    else:
        lines.append("NO HUBO ACTIVIDAD COMERCIAL")
    totals_row = []
    for index, column in enumerate(columns):
        if index == 0:
            totals_row.append("TOTALES")
        elif column.kind == "money":
            totals_row.append(_fmt_plain_money(totals.get(column.key)))
        else:
            totals_row.append("")
    lines.append("\t".join(totals_row))
    return ("\r\n".join(lines) + "\r\n").encode("utf-8")


def _xml_bytes(
    run: TaxBookRun,
    profile: TaxProfile,
    columns: tuple[ExportColumn, ...],
    rows: list[dict],
    totals: dict,
) -> bytes:
    root = ET.Element(
        "Libro",
        {
            "libro": run.book,
            "plantilla": TEMPLATE_VERSION,
            "estado": _status_label(run),
            "version": str(run.version),
        },
    )
    contributor = ET.SubElement(root, "Contribuyente")
    ET.SubElement(contributor, "RIF").text = profile.rif
    ET.SubElement(contributor, "RazonSocial").text = profile.legal_name
    period = ET.SubElement(
        root,
        "Periodo",
        {
            "desde": _tag_date(run.period_start),
            "hasta": _tag_date(run.period_end),
            "tipo": run.period_kind,
            "bandera": run.status_flag or "",
        },
    )
    period.text = f"{run.period_start.isoformat()} / {run.period_end.isoformat()}"
    ET.SubElement(root, "Aviso").text = _template_note(run)
    ET.SubElement(
        root,
        "Resumen",
        {
            "moneda": "VES",
            "total": _fmt_plain_money(run.total_bs),
            "totalIncluye": "base+exento+IVA+IGTF",
            "base": _fmt_plain_money(run.base_bs),
            "exento": _fmt_plain_money(run.exempt_bs),
            "iva": _fmt_plain_money(run.iva_bs),
            "igtf": _fmt_plain_money(run.igtf_bs),
            "retencion": _fmt_plain_money(run.retencion_bs),
        },
    )
    docs = ET.SubElement(root, "Documentos", {"cantidad": str(len(rows))})
    if not rows:
        docs.set("sinActividad", "true")
    for row in rows:
        node = ET.SubElement(docs, "Documento")
        for column in columns:
            value = row.get(column.key)
            if column.kind == "date":
                text = _tag_date(value)
            elif column.kind == "money":
                text = _fmt_plain_money(value)
            elif column.kind == "pct":
                text = _fmt_plain_pct(value)
            else:
                text = str(value or "")
            ET.SubElement(node, column.key).text = text
    total_node = ET.SubElement(root, "Totales", {"moneda": "VES"})
    for column in columns:
        if column.kind == "money":
            ET.SubElement(total_node, column.key).text = _fmt_plain_money(
                totals.get(column.key)
            )
    tree = ET.ElementTree(root)
    ET.indent(tree, space="  ")
    buffer = io.BytesIO()
    tree.write(buffer, encoding="utf-8", xml_declaration=True)
    return buffer.getvalue()


def export_tax_book(
    session: Session,
    run: TaxBookRun,
    *,
    fmt: str = "pdf",
) -> ExportResult:
    """把已保存的 run 导成 PDF / TXT / XML；不重算金额，不写库。"""
    fmt = (fmt or "").strip().lower()
    if fmt not in EXPORT_FORMATS:
        raise TaxBookExportError("FORMAT_NOT_SUPPORTED", f"Formato no soportado: {fmt}")
    if run.book not in {"SALES", "PURCHASES"}:
        raise TaxBookExportError("BOOK_NOT_EXPORTABLE", f"Libro no exportable: {run.book}")
    if not run_hash_matches(session, run):
        raise TaxBookExportError(
            "RUN_HASH_MISMATCH",
            "El libro bloqueado no coincide con su huella; reemita antes de exportar.",
        )
    profile = session.get(TaxProfile, run.tax_profile_id)
    if profile is None:
        raise TaxBookExportError("TAX_PROFILE_MISSING", "No existe la identidad fiscal del run.")
    entries = session.exec(
        select(TaxBookEntry)
        .where(TaxBookEntry.run_id == run.id)
        .order_by(TaxBookEntry.source_type.asc(), TaxBookEntry.source_id.asc())
    ).all()
    columns = _columns_for(run.book)
    docs, orders = _load_sources(session, entries)
    rows = [_row_payload(entry, docs, orders) for entry in entries]
    rows.sort(key=lambda row: (row.get("date") or date.min, row.get("doc_no") or ""))
    totals = _totals_for(columns, rows)

    if fmt == "pdf":
        content = _pdf_bytes(run, profile, columns, rows, totals)
    elif fmt == "txt":
        content = _txt_bytes(run, profile, columns, rows, totals)
    else:
        content = _xml_bytes(run, profile, columns, rows, totals)
    return ExportResult(
        content=content,
        filename=_filename(run, fmt),
        media_type=MEDIA_TYPES[fmt],
    )
