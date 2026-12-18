"""PR4 税务账本导出测试：PDF / TXT / XML 同源、合计、空期和 BORRADOR 标记。"""

from datetime import date, datetime
from decimal import Decimal
from xml.etree import ElementTree as ET

import pytest
from sqlmodel import Session

from app.fiscal.models import FiscalDocument, FiscalTerminal
from app.models import PurchaseOrder, Supplier
from app.services.tax_book_export_service import (
    TaxBookExportError,
    export_tax_book,
)
from app.services.tax_book_service import (
    BOOK_PURCHASES,
    BOOK_SALES,
    PERIOD_MONTHLY,
    generate_tax_book_run,
    upsert_tax_profile,
)


def _terminal(session: Session) -> FiscalTerminal:
    terminal = FiscalTerminal(code="T-EXP-01", name="Caja export")
    session.add(terminal)
    session.commit()
    session.refresh(terminal)
    return terminal


def _invoice(
    session: Session,
    terminal: FiscalTerminal,
    *,
    invoice_no: str,
    base: str,
    tax: str,
    total: str,
    issued_at: datetime,
    client_tax_agent_type: str = "NONE",
) -> FiscalDocument:
    doc = FiscalDocument(
        terminal_id=terminal.id,
        document_type="INVOICE",
        status="ISSUED",
        idempotency_key=f"test-export-{invoice_no}",
        fiscal_invoice_no=invoice_no,
        fiscal_control_no=f"C-{invoice_no}",
        fiscal_issued_at=issued_at,
        client_name="Cliente Demo",
        client_rif="V-12345678-9",
        client_tax_agent_type=client_tax_agent_type,
        bcv_rate=Decimal("36.5000"),
        base_total_bs=Decimal(base),
        tax_total_bs=Decimal(tax),
        total_bs=Decimal(total),
    )
    session.add(doc)
    session.commit()
    session.refresh(doc)
    return doc


def _sales_run(session: Session, *, period_start: date, period_end: date):
    profile = upsert_tax_profile(
        session,
        legal_name="Demo C.A.",
        rif="J-12345678-9",
        taxpayer_type="ORDINARY",
        period_frequency=PERIOD_MONTHLY,
    )
    terminal = _terminal(session)
    _invoice(
        session,
        terminal,
        invoice_no="F-EXP-1",
        base="100.00",
        tax="16.00",
        total="116.00",
        issued_at=datetime(2026, 6, 5, 10, 0),
        client_tax_agent_type="SPE",
    )
    return generate_tax_book_run(
        session,
        profile,
        book=BOOK_SALES,
        period_start=period_start,
        period_end=period_end,
    )


def test_sales_export_three_formats_share_totals(session: Session):
    run = _sales_run(
        session, period_start=date(2026, 6, 1), period_end=date(2026, 6, 30)
    )

    pdf = export_tax_book(session, run, fmt="pdf")
    assert pdf.content.startswith(b"%PDF")
    assert pdf.filename.endswith("_BORRADOR.pdf")
    assert pdf.provisional is True

    txt = export_tax_book(session, run, fmt="txt")
    text = txt.content.decode("utf-8")
    assert "Libro de Ventas" in text
    assert "F-EXP-1" in text
    assert "116.00" in text
    assert "12.00" in text
    assert "BORRADOR" in text

    xml = export_tax_book(session, run, fmt="xml")
    root = ET.fromstring(xml.content)
    assert root.tag == "Libro"
    assert root.attrib["estado"] == "BORRADOR"
    docs = root.find("Documentos")
    assert docs is not None
    assert docs.attrib["cantidad"] == "1"
    doc = docs.find("Documento")
    assert doc is not None
    assert doc.findtext("doc_no") == "F-EXP-1"
    assert doc.findtext("total") == "116.00"
    assert doc.findtext("retencion_bs") == "12.00"
    summary = root.find("Resumen")
    assert summary is not None
    assert summary.attrib["iva"] == "16.00"


def test_empty_period_export_keeps_activity_flag(session: Session):
    profile = upsert_tax_profile(
        session,
        legal_name="Demo C.A.",
        rif="J-12345678-9",
        taxpayer_type="ORDINARY",
        period_frequency=PERIOD_MONTHLY,
    )
    run = generate_tax_book_run(
        session,
        profile,
        book=BOOK_SALES,
        period_start=date(2026, 7, 1),
        period_end=date(2026, 7, 31),
    )

    txt = export_tax_book(session, run, fmt="txt")
    assert "NO HUBO ACTIVIDAD COMERCIAL" in txt.content.decode("utf-8")

    xml = export_tax_book(session, run, fmt="xml")
    root = ET.fromstring(xml.content)
    docs = root.find("Documentos")
    assert docs is not None
    assert docs.attrib["sinActividad"] == "true"
    assert docs.attrib["cantidad"] == "0"

    pdf = export_tax_book(session, run, fmt="pdf")
    assert pdf.content.startswith(b"%PDF")


def test_purchase_export_contains_withholding(session: Session):
    profile = upsert_tax_profile(
        session,
        legal_name="Demo C.A.",
        rif="J-12345678-9",
        taxpayer_type="SPE",
    )
    supplier = Supplier(name="Proveedor Demo", rif_or_cedula="J-87654321-0")
    session.add(supplier)
    session.commit()
    session.refresh(supplier)
    order = PurchaseOrder(
        po_no="PO-EXP-1",
        supplier_id=supplier.id,
        status="RECEIVED",
        base_amount_usd=10.0,
        iva_amount_usd=1.6,
        igtf_amount_usd=0.3,
        total_amount_usd=11.9,
        bcv_rate=40.0,
        supplier_invoice_no="FACT-EXP-1",
        supplier_name_snapshot="Proveedor Demo",
        supplier_rif_snapshot="J-87654321-0",
        supplier_rif_source="SNAPSHOT",
        items_json="[]",
        received_at=datetime(2026, 12, 5, 15, 0),
    )
    session.add(order)
    session.commit()

    run = generate_tax_book_run(
        session,
        profile,
        book=BOOK_PURCHASES,
        period_start=date(2026, 12, 1),
        period_end=date(2026, 12, 15),
    )
    txt = export_tax_book(session, run, fmt="txt").content.decode("utf-8")
    assert "Libro de Compras" in txt
    assert "FACT-EXP-1" in txt
    assert "476.00" in txt
    assert "48.00" in txt


def test_export_endpoint_returns_provisional_file(client, session: Session):
    run = _sales_run(
        session, period_start=date(2026, 9, 1), period_end=date(2026, 9, 30)
    )
    response = client.get(
        f"/api/accounting/tax-books/{run.id}/export", params={"format": "pdf"}
    )
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("application/pdf")
    assert "Libro_Ventas" in response.headers["content-disposition"]
    assert "BORRADOR" in response.headers["content-disposition"]
    assert response.headers["x-tax-book-provisional"] == "true"
    assert response.content.startswith(b"%PDF")


def test_export_endpoint_rejects_missing_run(client):
    response = client.get("/api/accounting/tax-books/999999/export")
    assert response.status_code == 404
    assert response.json()["detail"] == "TAX_BOOK_RUN_NOT_FOUND"


def test_unknown_export_format_is_rejected(session: Session):
    run = _sales_run(
        session, period_start=date(2026, 8, 1), period_end=date(2026, 8, 31)
    )
    with pytest.raises(TaxBookExportError) as exc:
        export_tax_book(session, run, fmt="xlsx")
    assert exc.value.code == "FORMAT_NOT_SUPPORTED"


def test_locked_export_is_not_marked_as_draft(session: Session):
    run = _sales_run(
        session, period_start=date(2026, 6, 1), period_end=date(2026, 6, 30)
    )
    run.status = "LOCKED"
    session.add(run)
    session.commit()
    session.refresh(run)

    pdf = export_tax_book(session, run, fmt="pdf")
    assert pdf.filename.endswith("_v1.pdf")
    assert "BORRADOR" not in pdf.filename

    txt = export_tax_book(session, run, fmt="txt")
    text = txt.content.decode("utf-8")
    assert "CERRADO" in text
    assert "BORRADOR" not in text

    xml = export_tax_book(session, run, fmt="xml")
    root = ET.fromstring(xml.content)
    assert root.attrib["estado"] == "CERRADO"
    aviso = root.findtext("Aviso") or ""
    assert "BORRADOR" not in aviso
