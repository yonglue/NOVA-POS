"""Regresiones del cierre contable: exento, redondeo, row_flags, Z y VOID."""

from datetime import date, datetime, time
from decimal import Decimal

import pytest
from sqlmodel import Session, select

from app.fiscal.models import (
    FiscalDocument,
    FiscalDocumentLine,
    FiscalTerminal,
    FiscalZReport,
    TaxBookEntry,
)
from app.fiscal.service import _order_invoice_lines, issue_mock_invoice
from app.models import Order, OrderItem
from app.routers.accounting_tax_books import _entry_payload
from app.services.accounting_format import flags
from app.services.tax_book_service import (
    BOOK_SALES,
    PERIOD_MONTHLY,
    TaxBookError,
    collect_z_reports,
    compute_legacy_run_hash,
    compute_run_hash,
    generate_tax_book_run,
    lock_tax_book_run,
    reconcile_z,
    resolve_period,
    upsert_tax_profile,
)
from app.services.tax_book_export_service import (
    TaxBookExportError,
    export_tax_book,
)
from app.services.tax_withholding_service import record_withholding


def _profile(session: Session):
    return upsert_tax_profile(
        session,
        legal_name="Cierre Fix C.A.",
        rif="J-12345678-9",
        taxpayer_type="ORDINARY",
        period_frequency=PERIOD_MONTHLY,
    )


def _order_with_lines(session: Session, *, order_no: str, rate: str, lines: list[dict],
                      total_usd: str):
    total = Decimal(total_usd)
    order = Order(
        order_no=order_no,
        client_name="Cliente Fix",
        operator="tester",
        total_usd=float(total),
        total_bs=float(total * Decimal(rate)),
        bcv_rate=float(rate),
        payment_method="CASH",
        paid_amount_usd=float(total),
        payment_status="PAID",
    )
    session.add(order)
    session.flush()
    for index, spec in enumerate(lines, start=1):
        session.add(
            OrderItem(
                order_id=order.id,
                code=f"{order_no}-{index}",
                name=f"Linea {index}",
                quantity=1,
                price_usd=float(spec["base"] + spec.get("tax", Decimal("0"))),
                subtotal_usd=float(spec["base"] + spec.get("tax", Decimal("0"))),
                tax_rate=float(spec.get("rate", Decimal("0.16"))),
                base_subtotal_usd=float(spec["base"]),
                tax_subtotal_usd=float(spec.get("tax", Decimal("0"))),
            )
        )
    session.flush()
    return order


def _z_report(session: Session, *, terminal_id: int, z_no: str, total: Decimal,
              business_date: datetime, status: str = "CLOSED") -> FiscalZReport:
    report = FiscalZReport(
        terminal_id=terminal_id,
        z_no=z_no,
        business_date=business_date,
        total_bs=total,
        status=status,
    )
    session.add(report)
    session.flush()
    return report


def _issue_exempt_invoice(session: Session):
    _profile(session)
    order = _order_with_lines(
        session,
        order_no="FIX-EXEMPT",
        rate="1",
        total_usd="100.00",
        lines=[{"base": Decimal("100.00"), "tax": Decimal("0"), "rate": Decimal("0")}],
    )
    doc = issue_mock_invoice(session, order, actor="tester")
    return doc


def test_exempt_line_is_not_counted_twice_and_sales_book_can_lock(session: Session):
    doc = _issue_exempt_invoice(session)
    assert doc.base_total_bs == Decimal("0.00")
    assert doc.exempt_total_bs == Decimal("100.00")
    assert doc.tax_total_bs == Decimal("0.00")
    assert doc.total_bs == Decimal("100.00")
    assert (
        doc.base_total_bs + doc.exempt_total_bs + doc.tax_total_bs + doc.igtf_total_bs
    ) == doc.total_bs

    period_start, period_end = resolve_period(PERIOD_MONTHLY, doc.fiscal_issued_at.date())
    run = generate_tax_book_run(
        session,
        _profile(session),
        book=BOOK_SALES,
        period_start=period_start,
        period_end=period_end,
    )
    entry = session.exec(
        select(TaxBookEntry).where(TaxBookEntry.run_id == run.id)
    ).one()
    assert entry.exempt_bs == Decimal("100.00")
    assert entry.base_bs == Decimal("0.00")
    assert "TOTAL_MISMATCH" not in (entry.row_flags or "")

    _z_report(
        session,
        terminal_id=doc.terminal_id,
        z_no="Z-FIX-EXEMPT",
        total=doc.total_bs,
        business_date=datetime.combine(period_end, time(23, 59)),
    )
    lock_tax_book_run(session, run, actor="tester")
    assert run.status == "LOCKED"


def test_line_rounding_is_allocated_so_sales_book_can_lock(session: Session):
    _profile(session)
    # 747.06 + 119.53 = 866.59 y 83.71 + 13.39 = 97.10; al 36.5 el total
    # documental da 35174.69 pero la suma de líneas redondeadas daba .70.
    order = _order_with_lines(
        session,
        order_no="FIX-ROUND",
        rate="36.5",
        total_usd="963.69",
        lines=[
            {"base": Decimal("747.06"), "tax": Decimal("119.53"), "rate": Decimal("0.16")},
            {"base": Decimal("83.71"), "tax": Decimal("13.39"), "rate": Decimal("0.16")},
        ],
    )
    lines, totals = _order_invoice_lines(order, session)
    assert totals["base_total"] + totals["tax_total"] == Decimal("35174.70")
    doc = issue_mock_invoice(session, order, actor="tester")
    assert doc.total_bs == Decimal("35174.69")
    assert (
        doc.base_total_bs + doc.exempt_total_bs + doc.tax_total_bs + doc.igtf_total_bs
    ) == doc.total_bs
    doc_lines = session.exec(
        select(FiscalDocumentLine).where(FiscalDocumentLine.document_id == doc.id)
    ).all()
    assert sum(
        (line.base_bs + line.tax_bs for line in doc_lines), Decimal("0.00")
    ) == doc.total_bs

    period_start, period_end = resolve_period(PERIOD_MONTHLY, doc.fiscal_issued_at.date())
    run = generate_tax_book_run(
        session,
        _profile(session),
        book=BOOK_SALES,
        period_start=period_start,
        period_end=period_end,
    )
    entry = session.exec(
        select(TaxBookEntry).where(TaxBookEntry.run_id == run.id)
    ).one()
    assert "TOTAL_MISMATCH" not in (entry.row_flags or "")
    _z_report(
        session,
        terminal_id=doc.terminal_id,
        z_no="Z-FIX-ROUND",
        total=doc.total_bs,
        business_date=datetime.combine(period_end, time(23, 59)),
    )
    lock_tax_book_run(session, run, actor="tester")
    assert run.status == "LOCKED"


def test_entry_payload_decodes_json_row_flags() -> None:
    entry = TaxBookEntry(
        id=1,
        run_id=1,
        source_type="FISCAL_DOCUMENT",
        source_id=1,
        party_name="Cliente",
        row_flags='["EXEMPT", "CREDIT_NOTE", "PARENT_DOCUMENT_ID:9"]',
    )
    assert _entry_payload(entry, None)["row_flags"] == [
        "EXEMPT",
        "CREDIT_NOTE",
        "PARENT_DOCUMENT_ID:9",
    ]
    assert flags('["A", "B"]') == ["A", "B"]
    assert flags("A,B") == ["A", "B"]
    assert flags(None) == []


def _doc(session: Session, *, terminal: FiscalTerminal, invoice_no: str,
         total: Decimal, issued_at: datetime, document_type: str = "INVOICE",
         parent_document_id: int | None = None) -> FiscalDocument:
    signed_total = total if document_type == "INVOICE" else -abs(total)
    doc = FiscalDocument(
        terminal_id=terminal.id,
        document_type=document_type,
        status="ISSUED",
        idempotency_key=f"fix-{invoice_no}",
        fiscal_invoice_no=invoice_no,
        fiscal_control_no=f"C-{invoice_no}",
        fiscal_issued_at=issued_at,
        client_name="Cliente Fix",
        client_rif="V-12345678-9",
        bcv_rate=Decimal("36.5000"),
        base_total_bs=signed_total,
        tax_total_bs=Decimal("0.00"),
        total_bs=signed_total,
        parent_document_id=parent_document_id,
    )
    session.add(doc)
    session.flush()
    return doc


def _terminal(session: Session, code: str = "T-FIX") -> FiscalTerminal:
    terminal = FiscalTerminal(code=code, name="Caja Fix")
    session.add(terminal)
    session.flush()
    return terminal


def test_non_empty_zero_net_sales_book_without_z_cannot_lock(session: Session):
    profile = _profile(session)
    terminal = _terminal(session)
    issue = _doc(
        session, terminal=terminal, invoice_no="FIX-NOZ-1", total=Decimal("116.00"),
        issued_at=datetime(2026, 1, 5, 10, 0),
    )
    _doc(
        session, terminal=terminal, invoice_no="FIX-NOZ-NC", total=Decimal("116.00"),
        issued_at=datetime(2026, 1, 6, 10, 0), document_type="CREDIT_NOTE",
        parent_document_id=issue.id,
    )
    run = generate_tax_book_run(
        session, profile, book=BOOK_SALES,
        period_start=date(2026, 1, 1), period_end=date(2026, 1, 31),
    )
    assert run.is_empty is False
    assert run.total_bs == Decimal("0.00")
    result = reconcile_z(session, run)
    assert result["status"] == "NO_Z_REPORT"
    assert result["can_lock"] is False
    with pytest.raises(TaxBookError) as exc:
        lock_tax_book_run(session, run, actor="tester")
    assert exc.value.code == "Z_RECONCILIATION_FAILED"


def test_diff_z_report_is_visible_and_blocks_lock(session: Session):
    profile = _profile(session)
    terminal = _terminal(session)
    _doc(
        session, terminal=terminal, invoice_no="FIX-DIFF-1", total=Decimal("116.00"),
        issued_at=datetime(2026, 2, 5, 10, 0),
    )
    report = _z_report(
        session, terminal_id=terminal.id, z_no="Z-FIX-DIFF", total=Decimal("116.00"),
        business_date=datetime(2026, 2, 28, 23, 59), status="DIFF",
    )
    run = generate_tax_book_run(
        session, profile, book=BOOK_SALES,
        period_start=date(2026, 2, 1), period_end=date(2026, 2, 28),
    )
    assert [item.id for item in collect_z_reports(
        session, period_start=date(2026, 2, 1), period_end=date(2026, 2, 28)
    )] == [report.id]
    result = reconcile_z(session, run)
    assert result["z_diff_report_ids"] == [report.id]
    assert result["can_lock"] is False
    assert result["status"] == "Z_DIFF_PRESENT"
    with pytest.raises(TaxBookError):
        lock_tax_book_run(session, run, actor="tester")
    # The existing explicit exception path still overrides a flagged Z.
    lock_tax_book_run(
        session, run, actor="tester", allow_z_exception=True,
        z_exception_reason="Excepcion aprobada de prueba",
    )
    assert run.status == "LOCKED"


def _withholding_payload(**overrides):
    payload = {
        "direction": "PURCHASES",
        "agent_rif": "J-12345678-9",
        "subject_rif": "J-98765432-1",
        "base_bs": "1600",
        "iva_bs": "160",
        "retencion_pct": "75",
        "certificate_no": "RET-FIX-1",
        "certificate_date": "2026-06-30",
        "period_start": "2026-06-01",
        "period_end": "2026-06-30",
        "status": "RECEIVED",
    }
    payload.update(overrides)
    return payload


def test_void_withholding_is_not_revived_by_idempotent_replay(session: Session):
    created = record_withholding(session, _withholding_payload(), actor="tester")
    assert created.created is True
    session.flush()
    voided = record_withholding(
        session, _withholding_payload(status="VOID"), actor="tester"
    )
    assert voided.record.status == "VOID"
    replayed = record_withholding(session, _withholding_payload(), actor="tester")
    assert replayed.created is False
    assert replayed.record.status == "VOID"
    assert "WITHHOLDING_VOID_IMMUTABLE" in replayed.warnings
    assert replayed.record.status != "RECEIVED"



def test_pre_fix_locked_run_hash_still_exports(session: Session):
    """Upgrade: un libro LOCKED con run_hash v1 (campos viejos) sigue exportable."""
    profile = _profile(session)
    terminal = _terminal(session, "T-HASH-LEGACY")
    _doc(
        session, terminal=terminal, invoice_no="FIX-HASH-LEGACY-1", total=Decimal("116.00"),
        issued_at=datetime(2026, 4, 5, 10, 0),
    )
    _z_report(
        session, terminal_id=terminal.id, z_no="Z-FIX-HASH-LEGACY", total=Decimal("116.00"),
        business_date=datetime(2026, 4, 30, 23, 59),
    )
    run = generate_tax_book_run(
        session, profile, book=BOOK_SALES,
        period_start=date(2026, 4, 1), period_end=date(2026, 4, 30),
    )
    lock_tax_book_run(session, run, actor="tester")
    run.run_hash = compute_legacy_run_hash(session, run)
    session.add(run)
    session.flush()
    export_tax_book(session, run, fmt="txt")


def test_run_hash_covers_tax_fields_and_export_rejects_tamper(session: Session):
    profile = _profile(session)
    terminal = _terminal(session, "T-HASH")
    _doc(
        session, terminal=terminal, invoice_no="FIX-HASH-1", total=Decimal("116.00"),
        issued_at=datetime(2026, 3, 5, 10, 0),
    )
    _z_report(
        session, terminal_id=terminal.id, z_no="Z-FIX-HASH", total=Decimal("116.00"),
        business_date=datetime(2026, 3, 31, 23, 59),
    )
    run = generate_tax_book_run(
        session, profile, book=BOOK_SALES,
        period_start=date(2026, 3, 1), period_end=date(2026, 3, 31),
    )
    lock_tax_book_run(session, run, actor="tester")
    assert compute_run_hash(session, run) == run.run_hash
    entry = session.exec(
        select(TaxBookEntry).where(TaxBookEntry.run_id == run.id)
    ).one()
    entry.aliquot = Decimal("99.0000")
    session.add(entry)
    session.flush()
    assert compute_run_hash(session, run) != run.run_hash
    with pytest.raises(TaxBookExportError) as exc:
        export_tax_book(session, run, fmt="txt")
    assert exc.value.code == "RUN_HASH_MISMATCH"
