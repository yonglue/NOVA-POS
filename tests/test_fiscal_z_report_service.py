"""Z 报告录入 / CSV-XLSX 导入服务测试。"""

import io
from datetime import date, datetime
from decimal import Decimal

import pytest
from openpyxl import Workbook
from sqlmodel import Session, select

from app.fiscal.models import FiscalDocument, FiscalTerminal, FiscalZReport
from app.services.fiscal_z_report_service import (
    ZReportError,
    import_z_reports,
    parse_z_report_file,
    record_z_report,
)
from app.services.tax_book_service import collect_z_reports


def _terminal(session: Session, code: str = "T-01") -> FiscalTerminal:
    terminal = FiscalTerminal(code=code, name=f"Caja {code}")
    session.add(terminal)
    session.commit()
    session.refresh(terminal)
    return terminal


def _document(
    session: Session,
    terminal: FiscalTerminal,
    *,
    invoice_no: str,
    base: str,
    tax: str,
    total: str,
    issued_at: datetime,
    document_type: str = "INVOICE",
) -> FiscalDocument:
    doc = FiscalDocument(
        terminal_id=terminal.id,
        document_type=document_type,
        status="ISSUED",
        idempotency_key=f"z-test-{invoice_no}",
        fiscal_invoice_no=invoice_no,
        fiscal_control_no=f"C-{invoice_no}",
        fiscal_issued_at=issued_at,
        client_name="Cliente Z",
        client_rif="J-12345678-9",
        bcv_rate=Decimal("36.5000"),
        base_total_bs=Decimal(base),
        tax_total_bs=Decimal(tax),
        total_bs=Decimal(total),
    )
    session.add(doc)
    session.commit()
    session.refresh(doc)
    return doc


def test_record_z_report_is_idempotent_and_conflict_safe(session: Session):
    terminal = _terminal(session)
    _document(
        session,
        terminal,
        invoice_no="F-001",
        base="100.00",
        tax="16.00",
        total="116.00",
        issued_at=datetime(2026, 12, 5, 10, 0),
    )
    _document(
        session,
        terminal,
        invoice_no="NC-001",
        base="-50.00",
        tax="-8.00",
        total="-58.00",
        issued_at=datetime(2026, 12, 6, 10, 0),
        document_type="CREDIT_NOTE",
    )

    result = record_z_report(
        session,
        terminal_code=terminal.code,
        z_no="0001",
        business_date=datetime(2026, 12, 6, 23, 59),
        invoice_count=2,
        base_bs="50.00",
        tax_bs="8.00",
        total_bs="58.00",
        actor="tester",
        raw_response={"source": "manual"},
    )
    assert result.created is True
    assert result.report.status == "CLOSED"
    assert result.report.erp_total_bs == Decimal("58.00")
    assert result.report.diff_bs == Decimal("0.00")
    assert result.report.closed_by == "tester"

    duplicate = record_z_report(
        session,
        terminal_id=terminal.id,
        z_no="0001",
        business_date=datetime(2026, 12, 6, 23, 59),
        invoice_count=2,
        base_bs="50.00",
        tax_bs="8.00",
        total_bs="58.00",
        actor="tester",
    )
    assert duplicate.created is False
    assert duplicate.report.id == result.report.id
    assert session.exec(select(FiscalZReport)).all() == [result.report]

    with pytest.raises(ZReportError) as exc:
        record_z_report(
            session,
            terminal_id=terminal.id,
            z_no="0001",
            business_date=datetime(2026, 12, 6, 23, 59),
            invoice_count=2,
            base_bs="50.00",
            tax_bs="8.00",
            total_bs="60.00",
            actor="tester",
        )
    assert exc.value.code == "Z_REPORT_CONFLICT"


def test_import_csv_uses_previous_z_boundary_and_is_idempotent(session: Session):
    terminal = _terminal(session, code="T-01")
    _document(
        session,
        terminal,
        invoice_no="F-101",
        base="100.00",
        tax="16.00",
        total="116.00",
        issued_at=datetime(2026, 12, 5, 10, 0),
    )
    _document(
        session,
        terminal,
        invoice_no="NC-101",
        base="-50.00",
        tax="-8.00",
        total="-58.00",
        issued_at=datetime(2026, 12, 6, 10, 0),
        document_type="CREDIT_NOTE",
    )
    _document(
        session,
        terminal,
        invoice_no="F-102",
        base="200.00",
        tax="32.00",
        total="232.00",
        issued_at=datetime(2026, 12, 7, 10, 0),
    )

    csv_content = (
        "\ufeffCodigo terminal;Nro. Z;Fecha;Factura desde;Factura hasta;"
        "Cantidad facturas;Base imponible;Exento;IVA;IGTF;Total\n"
        "T-01;0001;06/12/2026 23:59;F-101;NC-101;2;50,00;0,00;8,00;0,00;58,00\n"
        "T-01;0002;07/12/2026 23:59;F-102;F-102;1;200,00;0,00;32,00;0,00;232,00\n"
    ).encode("utf-8")
    rows = parse_z_report_file(csv_content, "reportes_z.csv")
    assert len(rows) == 2

    result = import_z_reports(session, rows, actor="tester")
    assert result["status"] == "success"
    assert result["created"] == 2
    reports = session.exec(
        select(FiscalZReport).order_by(FiscalZReport.business_date.asc())
    ).all()
    assert [report.z_no for report in reports] == ["0001", "0002"]
    assert reports[0].erp_total_bs == Decimal("58.00")
    assert reports[0].diff_bs == Decimal("0.00")
    assert reports[1].erp_total_bs == Decimal("232.00")
    assert reports[1].diff_bs == Decimal("0.00")

    again = import_z_reports(session, rows, actor="tester")
    assert again["status"] == "success"
    assert again["created"] == 0
    assert again["skipped"] == 2
    assert len(session.exec(select(FiscalZReport)).all()) == 2


def test_import_xlsx_parses_title_row_spanish_amounts_and_date(session: Session):
    terminal = _terminal(session, code="T-XLSX")
    workbook = Workbook()
    sheet = workbook.active
    sheet.append(["REPORTE Z - CAJA PRINCIPAL"])
    sheet.append(["Nro. Z", "Fecha", "Base", "IVA", "Total", "Estado"])
    sheet.append(["0007", date(2026, 9, 30), "1.000,00", "234,56", "1.234,56", "emitido"])
    buffer = io.BytesIO()
    workbook.save(buffer)

    rows = parse_z_report_file(buffer.getvalue(), "z.xlsx")
    assert rows[0]["z_no"] == "0007"
    result = import_z_reports(
        session, rows, actor="tester", terminal_id=terminal.id
    )
    assert result["status"] == "success"
    report = result["reports"][0]
    assert report.business_date == datetime(2026, 9, 30, 23, 59, 59)
    assert report.base_bs == Decimal("1000.00")
    assert report.tax_bs == Decimal("234.56")
    assert report.total_bs == Decimal("1234.56")
    assert report.status == "ISSUED"
    assert report.erp_total_bs == Decimal("0.00")
    assert report.diff_bs == Decimal("-1234.56")

    collected = collect_z_reports(
        session, period_start=date(2026, 9, 1), period_end=date(2026, 9, 30)
    )
    assert [item.z_no for item in collected] == ["0007"]


def test_import_is_all_or_nothing_on_bad_row(session: Session):
    terminal = _terminal(session, code="T-BAD")
    rows = [
        {
            "terminal_code": terminal.code,
            "z_no": "0001",
            "business_date": "01/10/2026",
            "total_bs": "100,00",
        },
        {
            "terminal_code": terminal.code,
            "z_no": "0002",
            "business_date": "02/10/2026",
            "total_bs": "",
            "base_bs": "",
        },
    ]
    result = import_z_reports(session, rows, actor="tester")
    assert result["status"] == "error"
    assert result["created"] == 0
    assert result["errors"][0]["row"] == 3
    assert result["errors"][0]["code"] == "Z_TOTAL_REQUIRED"
    assert session.exec(select(FiscalZReport)).all() == []


def test_import_duplicate_in_file_is_rejected(session: Session):
    terminal = _terminal(session, code="T-DUP")
    row = {
        "terminal_code": terminal.code,
        "z_no": "0001",
        "business_date": "01/10/2026",
        "total_bs": "100,00",
    }
    result = import_z_reports(session, [row, dict(row)], actor="tester")
    assert result["status"] == "error"
    assert result["errors"][0]["code"] == "Z_IMPORT_DUPLICATE_IN_FILE"
    assert session.exec(select(FiscalZReport)).all() == []
