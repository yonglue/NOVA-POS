"""PR2-A / PR3-A 税务账本服务测试：期间、快照、锁版、空期、作废、贷项、Z 对账。"""

import json
from datetime import date, datetime
from decimal import Decimal

import pytest
from sqlmodel import Session, select

from app.fiscal.models import FiscalDocument, FiscalTerminal, FiscalZReport, TaxBookEntry
from app.models import Order, PurchaseOrder, Supplier
from app.services.tax_book_service import (
    BOOK_PURCHASES,
    BOOK_SALES,
    PERIOD_BIWEEKLY,
    PERIOD_MONTHLY,
    RUN_DRAFT,
    RUN_LOCKED,
    RUN_REISSUED,
    TaxBookError,
    collect_voided_sales_documents,
    collect_z_reports,
    create_tax_book_run,
    generate_tax_book_run,
    list_tax_periods,
    lock_tax_book_run,
    reconcile_z,
    reissue_tax_book_run,
    resolve_period,
    upsert_tax_profile,
)


def _terminal(session: Session) -> FiscalTerminal:
    terminal = FiscalTerminal(code="T-01", name="Caja 1")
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
    document_type: str = "INVOICE",
    status: str = "ISSUED",
    client_name: str = "Cliente Demo",
    client_rif: str = "J-12345678-9",
    client_tax_agent_type: str = "NONE",
    missing_control: bool = False,
    manual_reason: str | None = None,
    parent_document_id: int | None = None,
) -> FiscalDocument:
    doc = FiscalDocument(
        terminal_id=terminal.id,
        document_type=document_type,
        status=status,
        manual_reason=manual_reason,
        parent_document_id=parent_document_id,
        idempotency_key=f"test-{invoice_no}",
        fiscal_invoice_no=invoice_no,
        fiscal_control_no=None if missing_control else f"C-{invoice_no}",
        fiscal_issued_at=issued_at,
        client_name=client_name,
        client_rif=client_rif,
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


def _z_report(
    session: Session,
    terminal: FiscalTerminal,
    *,
    z_no: str,
    total: str,
    business_date: datetime,
    status: str = "CLOSED",
) -> FiscalZReport:
    report = FiscalZReport(
        terminal_id=terminal.id,
        z_no=z_no,
        business_date=business_date,
        total_bs=Decimal(total),
        status=status,
    )
    session.add(report)
    session.commit()
    session.refresh(report)
    return report


def test_resolve_period_monthly_and_biweekly():
    assert resolve_period(PERIOD_MONTHLY, date(2026, 2, 10)) == (
        date(2026, 2, 1),
        date(2026, 2, 28),
    )
    assert resolve_period(PERIOD_BIWEEKLY, date(2026, 2, 10)) == (
        date(2026, 2, 1),
        date(2026, 2, 15),
    )
    assert resolve_period(PERIOD_BIWEEKLY, date(2026, 2, 20)) == (
        date(2026, 2, 16),
        date(2026, 2, 28),
    )
    assert resolve_period(
        PERIOD_BIWEEKLY,
        date(2026, 2, 1),
        tax_start_date=date(2026, 2, 20),
    ) == (date(2026, 2, 16), date(2026, 2, 28))

    with pytest.raises(TaxBookError) as exc:
        resolve_period("WEEKLY", date(2026, 2, 1))
    assert exc.value.code == "PERIOD_KIND_INVALID"


def test_profile_unknown_has_no_default_period_and_spe_forces_biweekly(session: Session):
    profile = upsert_tax_profile(
        session,
        legal_name="Demo C.A.",
        rif="J-12345678-9",
    )
    assert profile.taxpayer_type == "UNKNOWN"
    assert profile.period_frequency is None

    spe = upsert_tax_profile(
        session,
        legal_name="Demo C.A.",
        rif="J-12345678-9",
        taxpayer_type="SPE",
    )
    assert spe.period_frequency == PERIOD_BIWEEKLY

    with pytest.raises(TaxBookError) as exc:
        upsert_tax_profile(
            session,
            legal_name="Demo C.A.",
            rif="J-12345678-9",
            taxpayer_type="SPE",
            period_frequency=PERIOD_MONTHLY,
        )
    assert exc.value.code == "SPE_REQUIRES_BIWEEKLY"


def test_period_must_match_profile_frequency(session: Session):
    profile = upsert_tax_profile(
        session,
        legal_name="Demo C.A.",
        rif="J-12345678-9",
        taxpayer_type="ORDINARY",
        period_frequency=PERIOD_MONTHLY,
    )
    with pytest.raises(TaxBookError) as exc:
        create_tax_book_run(
            session,
            profile,
            book=BOOK_SALES,
            period_start=date(2026, 12, 1),
            period_end=date(2026, 12, 15),
        )
    assert exc.value.code == "PERIOD_NOT_ALIGNED"


def test_sales_run_snapshot_lock_and_reissue(session: Session):
    profile = upsert_tax_profile(
        session,
        legal_name="Demo C.A.",
        rif="J-12345678-9",
        taxpayer_type="ORDINARY",
        period_frequency=PERIOD_MONTHLY,
    )
    terminal = _terminal(session)
    invoice = _invoice(
        session,
        terminal,
        invoice_no="F-001",
        base="100.00",
        tax="16.00",
        total="116.00",
        issued_at=datetime(2026, 12, 5, 10, 0),
    )
    _invoice(
        session,
        terminal,
        invoice_no="NC-001",
        base="-50.00",
        tax="-8.00",
        total="-58.00",
        issued_at=datetime(2026, 12, 6, 10, 0),
        document_type="CREDIT_NOTE",
        parent_document_id=invoice.id,
    )
    internal_order = Order(
        order_no="INT-001",
        client_name="Cliente interno",
        operator="tester",
        total_usd=99.0,
        total_bs=3613.5,
        bcv_rate=36.5,
        payment_method="CASH",
        document_kind="INTERNAL_SALE",
        sales_channel="detal",
        created_at=datetime(2026, 12, 7, 10, 0),
    )
    session.add(internal_order)
    session.commit()

    run = generate_tax_book_run(
        session,
        profile,
        book=BOOK_SALES,
        period_start=date(2026, 12, 1),
        period_end=date(2026, 12, 31),
    )
    assert run.status == RUN_DRAFT
    entries = session.exec(
        select(TaxBookEntry).where(TaxBookEntry.run_id == run.id)
    ).all()
    assert len(entries) == 2
    assert {entry.source_type for entry in entries} == {"FISCAL_DOCUMENT"}
    assert all(entry.source_type != "ORDER" for entry in entries)
    invoice_entry = next(entry for entry in entries if entry.doc_no == "F-001")
    credit_entry = next(entry for entry in entries if entry.doc_no == "NC-001")
    credit_flags = json.loads(credit_entry.row_flags or "[]")
    assert "CREDIT_NOTE" in credit_flags
    assert f"PARENT_DOCUMENT_ID:{invoice.id}" in credit_flags
    assert invoice_entry.party_name == "Cliente Demo"
    assert invoice_entry.party_rif == "J-12345678-9"
    assert invoice_entry.party_rif_source == "SNAPSHOT"
    assert invoice_entry.doc_no == "F-001"
    assert invoice_entry.control_no == "C-F-001"
    assert invoice_entry.bcv_rate_audit == Decimal("36.5000")
    assert run.base_bs == Decimal("50.00")
    assert run.iva_bs == Decimal("8.00")
    assert run.total_bs == Decimal("58.00")

    z_report_a = _z_report(
        session,
        terminal,
        z_no="Z-001",
        total="40.00",
        business_date=datetime(2026, 12, 31, 12, 0),
    )
    z_report_b = _z_report(
        session,
        terminal,
        z_no="Z-002",
        total="18.00",
        business_date=datetime(2026, 12, 31, 18, 0),
    )
    reconciliation = reconcile_z(session, run)
    assert reconciliation["book"] == BOOK_SALES
    assert reconciliation["period_start"] == "2026-12-01"
    assert reconciliation["period_end"] == "2026-12-31"
    assert reconciliation["libro_total_bs"] == Decimal("58.00")
    assert reconciliation["z_total_bs"] == Decimal("58.00")
    assert reconciliation["z_diff_bs"] == Decimal("0.00")
    assert reconciliation["z_report_count"] == 2
    assert reconciliation["z_report_ids"] == [z_report_a.id, z_report_b.id]
    assert reconciliation["status"] == "MATCH"
    assert reconciliation["can_lock"] is True

    lock_tax_book_run(session, run, actor="tester")
    assert run.status == RUN_LOCKED
    assert run.locked_by == "tester"
    assert run.status_flag == "OK"
    assert run.run_hash and len(run.run_hash) == 64

    new_run = reissue_tax_book_run(session, run, actor="tester")
    assert run.status == RUN_REISSUED
    assert new_run.status == RUN_DRAFT
    assert new_run.version == 2
    assert new_run.previous_run_id == run.id
    new_entries = session.exec(
        select(TaxBookEntry).where(TaxBookEntry.run_id == new_run.id)
    ).all()
    assert len(new_entries) == 2
    assert new_run.total_bs == Decimal("58.00")


def test_purchase_run_uses_snapshot_and_keeps_withholding_out_of_total(session: Session):
    profile = upsert_tax_profile(
        session,
        legal_name="Demo C.A.",
        rif="J-12345678-9",
        taxpayer_type="ORDINARY",
        period_frequency=PERIOD_MONTHLY,
    )
    supplier = Supplier(
        name="Proveedor Demo",
        rif_or_cedula="J-87654321-0",
    )
    session.add(supplier)
    session.commit()
    session.refresh(supplier)

    order = PurchaseOrder(
        po_no="PO-001",
        supplier_id=supplier.id,
        status="RECEIVED",
        base_amount_usd=100.0,
        iva_amount_usd=16.0,
        igtf_amount_usd=3.0,
        total_amount_usd=119.0,
        bcv_rate=40.0,
        supplier_invoice_no="FACT-001",
        supplier_name_snapshot="Proveedor Snapshot",
        supplier_rif_snapshot="J-87654321-0",
        supplier_rif_source="SNAPSHOT",
        retencion_pct=Decimal("75.0000"),
        retencion_iva_bs=Decimal("12.00"),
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
        period_end=date(2026, 12, 31),
    )

    entries = session.exec(
        select(TaxBookEntry).where(TaxBookEntry.run_id == run.id)
    ).all()
    assert len(entries) == 1
    entry = entries[0]
    assert entry.party_name == "Proveedor Snapshot"
    assert entry.party_rif_source == "SNAPSHOT"
    assert entry.base_bs == Decimal("4000.00")
    assert entry.iva_bs == Decimal("640.00")
    assert entry.igtf_bs == Decimal("120.00")
    assert entry.total_bs == Decimal("4760.00")
    assert entry.retencion_bs == Decimal("12.00")
    assert entry.retencion_role == "WITHHELD_BY_US"
    assert run.total_bs == Decimal("4760.00")
    assert run.retencion_bs == Decimal("12.00")

    assert reconcile_z(session, run)["status"] == "NOT_APPLICABLE"
    lock_tax_book_run(session, run, actor="tester")
    assert run.status == RUN_LOCKED
    assert run.status_flag == "OK"


def test_duplicate_draft_and_locked_period_are_blocked(session: Session):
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
        period_start=date(2026, 10, 1),
        period_end=date(2026, 10, 31),
    )
    with pytest.raises(TaxBookError) as exc:
        create_tax_book_run(
            session,
            profile,
            book=BOOK_SALES,
            period_start=date(2026, 10, 1),
            period_end=date(2026, 10, 31),
        )
    assert exc.value.code == "RUN_DRAFT_EXISTS"

    lock_tax_book_run(session, run, actor="tester")
    with pytest.raises(TaxBookError) as exc:
        create_tax_book_run(
            session,
            profile,
            book=BOOK_SALES,
            period_start=date(2026, 10, 1),
            period_end=date(2026, 10, 31),
        )
    assert exc.value.code == "RUN_ALREADY_LOCKED"


def test_voided_documents_are_listed_not_summed(session: Session):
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
        invoice_no="F-100",
        base="100.00",
        tax="16.00",
        total="116.00",
        issued_at=datetime(2026, 11, 5, 10, 0),
    )
    _invoice(
        session,
        terminal,
        invoice_no="F-101",
        base="80.00",
        tax="12.80",
        total="92.80",
        issued_at=datetime(2026, 11, 6, 10, 0),
        status="VOIDED",
        manual_reason="Anulada por error de cliente",
    )

    run = generate_tax_book_run(
        session,
        profile,
        book=BOOK_SALES,
        period_start=date(2026, 11, 1),
        period_end=date(2026, 11, 30),
    )
    entries = session.exec(
        select(TaxBookEntry).where(TaxBookEntry.run_id == run.id)
    ).all()
    assert len(entries) == 1
    assert entries[0].doc_no == "F-100"
    assert run.total_bs == Decimal("116.00")

    voided = collect_voided_sales_documents(
        session, period_start=date(2026, 11, 1), period_end=date(2026, 11, 30)
    )
    assert len(voided) == 1
    assert voided[0]["doc_no"] == "F-101"
    assert voided[0]["control_no"] == "C-F-101"
    assert voided[0]["void_reason"] == "Anulada por error de cliente"
    assert voided[0]["total_bs"] == Decimal("92.80")


def test_sales_lock_requires_matching_z(session: Session):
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
        invoice_no="F-200",
        base="100.00",
        tax="16.00",
        total="116.00",
        issued_at=datetime(2026, 10, 5, 10, 0),
    )
    run = generate_tax_book_run(
        session,
        profile,
        book=BOOK_SALES,
        period_start=date(2026, 10, 1),
        period_end=date(2026, 10, 31),
    )
    assert reconcile_z(session, run)["status"] == "NO_Z_REPORT"
    assert reconcile_z(session, run)["can_lock"] is False
    with pytest.raises(TaxBookError) as exc:
        lock_tax_book_run(session, run, actor="tester")
    assert exc.value.code == "Z_RECONCILIATION_FAILED"
    assert run.status == RUN_DRAFT

    _z_report(
        session,
        terminal,
        z_no="Z-200",
        total="100.00",
        business_date=datetime(2026, 10, 31, 18, 0),
    )
    mismatch = reconcile_z(session, run)
    assert mismatch["status"] == "MISMATCH"
    assert mismatch["z_diff_bs"] == Decimal("16.00")
    with pytest.raises(TaxBookError) as exc:
        lock_tax_book_run(session, run, actor="tester")
    assert exc.value.code == "Z_RECONCILIATION_FAILED"
    assert run.status == RUN_DRAFT


def test_lock_allows_z_diff_with_reason(session: Session):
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
        invoice_no="F-201",
        base="100.00",
        tax="16.00",
        total="116.00",
        issued_at=datetime(2026, 11, 5, 10, 0),
    )
    run = generate_tax_book_run(
        session,
        profile,
        book=BOOK_SALES,
        period_start=date(2026, 11, 1),
        period_end=date(2026, 11, 30),
        actor="tester",
    )
    assert run.generated_by == "tester"
    assert run.generated_at is not None
    _z_report(
        session,
        terminal,
        z_no="Z-201",
        total="100.00",
        business_date=datetime(2026, 11, 30, 18, 0),
    )
    assert reconcile_z(session, run)["z_diff_bs"] == Decimal("16.00")

    lock_tax_book_run(
        session,
        run,
        actor="supervisor",
        allow_z_exception=True,
        z_exception_reason="Contador autorizó diferencia por nota de crédito del día 30.",
    )
    assert run.status == RUN_LOCKED
    assert run.status_flag == "Z_DIFF_EXCEPTION"
    assert "16.00" in (run.notes or "")
    assert "Contador autorizó" in (run.notes or "")
    assert run.locked_by == "supervisor"


def test_reissue_records_reason(session: Session):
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
        book=BOOK_PURCHASES,
        period_start=date(2026, 12, 1),
        period_end=date(2026, 12, 31),
        actor="tester",
    )
    lock_tax_book_run(session, run, actor="tester")
    new_run = reissue_tax_book_run(
        session,
        run,
        actor="tester",
        reason="Se corrigió el RIF del proveedor.",
    )
    assert new_run.version == 2
    assert new_run.notes == "Se corrigió el RIF del proveedor."
    assert new_run.generated_by == "tester"


def test_z_reports_are_summed_and_voided_excluded(session: Session):
    terminal = _terminal(session)
    _z_report(
        session,
        terminal,
        z_no="Z-A",
        total="40.00",
        business_date=datetime(2026, 9, 30, 12, 0),
        status="ISSUED",
    )
    _z_report(
        session,
        terminal,
        z_no="Z-B",
        total="18.00",
        business_date=datetime(2026, 9, 30, 18, 0),
    )
    _z_report(
        session,
        terminal,
        z_no="Z-C",
        total="999.00",
        business_date=datetime(2026, 9, 30, 19, 0),
        status="VOID",
    )
    _z_report(
        session,
        terminal,
        z_no="Z-D",
        total="888.00",
        business_date=datetime(2026, 9, 30, 20, 0),
        status="DIFF",
    )
    reports = collect_z_reports(
        session, period_start=date(2026, 9, 1), period_end=date(2026, 9, 30)
    )
    # DIFF no se puede ocultar: queda en la lista para que reconcile_z bloquee
    # el lock (antes se filtraba y el período podía cuadrar sin verlo).
    assert [report.z_no for report in reports] == ["Z-A", "Z-B", "Z-D"]
    assert sum((report.total_bs for report in reports), Decimal("0.00")) == Decimal("946.00")


def test_empty_period_locks_with_flag(session: Session):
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
        period_start=date(2026, 11, 1),
        period_end=date(2026, 11, 30),
    )
    assert reconcile_z(session, run)["status"] == "NO_Z_REPORT"
    assert reconcile_z(session, run)["can_lock"] is True
    lock_tax_book_run(session, run, actor="tester")
    assert run.is_empty is True
    assert run.status_flag == "NO_HUBO_ACTIVIDAD"
    assert run.status == RUN_LOCKED


def test_sales_withholding_75_100_and_zero(session: Session):
    profile = upsert_tax_profile(
        session,
        legal_name="Demo C.A.",
        rif="J-12345678-9",
        taxpayer_type="ORDINARY",
        period_frequency=PERIOD_MONTHLY,
    )
    terminal = _terminal(session)
    regular = _invoice(
        session,
        terminal,
        invoice_no="F-W-75",
        base="100.00",
        tax="16.00",
        total="116.00",
        issued_at=datetime(2026, 8, 5, 10, 0),
        client_tax_agent_type="SPE",
    )
    ordinary = _invoice(
        session,
        terminal,
        invoice_no="F-W-0",
        base="200.00",
        tax="32.00",
        total="232.00",
        issued_at=datetime(2026, 8, 5, 11, 0),
    )
    no_control = _invoice(
        session,
        terminal,
        invoice_no="F-W-100",
        base="100.00",
        tax="16.00",
        total="116.00",
        issued_at=datetime(2026, 8, 5, 12, 0),
        client_tax_agent_type="STATE",
        missing_control=True,
    )
    bad_client_rif = _invoice(
        session,
        terminal,
        invoice_no="F-W-RIF",
        base="50.00",
        tax="8.00",
        total="58.00",
        issued_at=datetime(2026, 8, 5, 13, 0),
        client_tax_agent_type="PRECIOUS_METALS",
        client_rif="BAD-RIF",
    )

    run = generate_tax_book_run(
        session,
        profile,
        book=BOOK_SALES,
        period_start=date(2026, 8, 1),
        period_end=date(2026, 8, 31),
    )
    entries = {
        entry.doc_no: entry
        for entry in session.exec(
            select(TaxBookEntry).where(TaxBookEntry.run_id == run.id)
        ).all()
    }
    assert entries[regular.fiscal_invoice_no].retencion_pct == Decimal("75.0000")
    assert entries[regular.fiscal_invoice_no].retencion_bs == Decimal("12.00")
    assert entries[regular.fiscal_invoice_no].retencion_role == "WITHHELD_FROM_US"
    assert entries[ordinary.fiscal_invoice_no].retencion_pct == Decimal("0.0000")
    assert entries[ordinary.fiscal_invoice_no].retencion_bs == Decimal("0.00")
    assert entries[ordinary.fiscal_invoice_no].retencion_role == "NONE"
    assert entries[no_control.fiscal_invoice_no].retencion_pct == Decimal("100.0000")
    assert entries[no_control.fiscal_invoice_no].retencion_bs == Decimal("16.00")
    assert entries[bad_client_rif.fiscal_invoice_no].retencion_pct == Decimal("100.0000")
    assert entries[bad_client_rif.fiscal_invoice_no].retencion_bs == Decimal("8.00")
    assert run.retencion_bs == Decimal("36.00")

    flags = json.loads(entries[regular.fiscal_invoice_no].row_flags or "[]")
    assert "RETENCION_75" in flags
    assert "RETENCION_STANDARD" in flags
    no_control_flags = json.loads(entries[no_control.fiscal_invoice_no].row_flags or "[]")
    assert "RETENCION_100" in no_control_flags
    assert "CONTROL_NO_MISSING" in no_control_flags
    rif_flags = json.loads(entries[bad_client_rif.fiscal_invoice_no].row_flags or "[]")
    assert "CLIENT_RIF_INVALID" in rif_flags


def test_credit_note_reverses_parent_withholding_proportionally(session: Session):
    profile = upsert_tax_profile(
        session,
        legal_name="Demo C.A.",
        rif="J-12345678-9",
        taxpayer_type="ORDINARY",
        period_frequency=PERIOD_MONTHLY,
    )
    terminal = _terminal(session)
    parent = _invoice(
        session,
        terminal,
        invoice_no="F-W-PARENT",
        base="100.00",
        tax="16.00",
        total="116.00",
        issued_at=datetime(2026, 7, 5, 10, 0),
        client_tax_agent_type="SPE",
    )
    credit = _invoice(
        session,
        terminal,
        invoice_no="NC-W-PARTIAL",
        base="-50.00",
        tax="-8.00",
        total="-58.00",
        issued_at=datetime(2026, 7, 6, 10, 0),
        document_type="CREDIT_NOTE",
        parent_document_id=parent.id,
        client_tax_agent_type="SPE",
    )

    run = generate_tax_book_run(
        session,
        profile,
        book=BOOK_SALES,
        period_start=date(2026, 7, 1),
        period_end=date(2026, 7, 31),
    )
    entries = {
        entry.doc_no: entry
        for entry in session.exec(
            select(TaxBookEntry).where(TaxBookEntry.run_id == run.id)
        ).all()
    }
    assert entries[parent.fiscal_invoice_no].retencion_bs == Decimal("12.00")
    assert entries[credit.fiscal_invoice_no].retencion_pct == Decimal("75.0000")
    assert entries[credit.fiscal_invoice_no].retencion_bs == Decimal("-6.00")
    assert entries[credit.fiscal_invoice_no].retencion_role == "WITHHELD_FROM_US"
    assert run.retencion_bs == Decimal("6.00")
    flags = json.loads(entries[credit.fiscal_invoice_no].row_flags or "[]")
    assert "RETENCION_REVERSED" in flags


def test_invalid_company_rif_forces_100_percent(session: Session):
    profile = upsert_tax_profile(
        session,
        legal_name="Demo C.A.",
        rif="J-123",
        taxpayer_type="ORDINARY",
        period_frequency=PERIOD_MONTHLY,
    )
    terminal = _terminal(session)
    doc = _invoice(
        session,
        terminal,
        invoice_no="F-W-BAD-COMPANY-RIF",
        base="100.00",
        tax="16.00",
        total="116.00",
        issued_at=datetime(2026, 6, 5, 10, 0),
        client_tax_agent_type="SPE",
    )
    run = generate_tax_book_run(
        session,
        profile,
        book=BOOK_SALES,
        period_start=date(2026, 6, 1),
        period_end=date(2026, 6, 30),
    )
    entry = session.exec(
        select(TaxBookEntry).where(TaxBookEntry.run_id == run.id)
    ).one()
    assert entry.doc_no == doc.fiscal_invoice_no
    assert entry.retencion_pct == Decimal("100.0000")
    assert entry.retencion_bs == Decimal("16.00")
    flags = json.loads(entry.row_flags or "[]")
    assert "COMPANY_RIF_INVALID" in flags
    assert "RETENCION_100" in flags


def test_purchase_withholding_respects_profile_and_supplier_rif(session: Session):
    profile = upsert_tax_profile(
        session,
        legal_name="Demo C.A.",
        rif="J-12345678-9",
        taxpayer_type="SPE",
    )
    supplier = Supplier(name="Proveedor SPE", rif_or_cedula="J-87654321-0")
    no_rif_supplier = Supplier(name="Proveedor sin RIF")
    session.add(supplier)
    session.add(no_rif_supplier)
    session.commit()
    session.refresh(supplier)
    session.refresh(no_rif_supplier)

    order = PurchaseOrder(
        po_no="PO-W-75",
        supplier_id=supplier.id,
        status="RECEIVED",
        base_amount_usd=10.0,
        iva_amount_usd=1.6,
        igtf_amount_usd=0.3,
        total_amount_usd=11.9,
        bcv_rate=40.0,
        supplier_invoice_no="FACT-W-75",
        supplier_name_snapshot="Proveedor SPE",
        supplier_rif_snapshot="J-87654321-0",
        supplier_rif_source="SNAPSHOT",
        items_json="[]",
        received_at=datetime(2026, 12, 5, 15, 0),
    )
    no_rif_order = PurchaseOrder(
        po_no="PO-W-100",
        supplier_id=no_rif_supplier.id,
        status="RECEIVED",
        base_amount_usd=10.0,
        iva_amount_usd=1.6,
        igtf_amount_usd=0.3,
        total_amount_usd=11.9,
        bcv_rate=40.0,
        supplier_invoice_no="FACT-W-100",
        supplier_name_snapshot="Proveedor sin RIF",
        supplier_rif_snapshot="",
        supplier_rif_source="MISSING",
        items_json="[]",
        received_at=datetime(2026, 12, 6, 15, 0),
    )
    session.add(order)
    session.add(no_rif_order)
    session.commit()

    run = generate_tax_book_run(
        session,
        profile,
        book=BOOK_PURCHASES,
        period_start=date(2026, 12, 1),
        period_end=date(2026, 12, 15),
    )
    entries = {
        entry.doc_no: entry
        for entry in session.exec(
            select(TaxBookEntry).where(TaxBookEntry.run_id == run.id)
        ).all()
    }
    standard = entries["FACT-W-75"]
    assert standard.retencion_pct == Decimal("75.0000")
    assert standard.retencion_bs == Decimal("48.00")
    assert standard.retencion_role == "WITHHELD_BY_US"
    assert "PURCHASE_RETENCION_75" in json.loads(standard.row_flags or "[]")

    defective = entries["FACT-W-100"]
    assert defective.retencion_pct == Decimal("100.0000")
    assert defective.retencion_bs == Decimal("64.00")
    flags = json.loads(defective.row_flags or "[]")
    assert "SUPPLIER_RIF_INVALID" in flags
    assert "PURCHASE_RETENCION_100" in flags


def test_list_tax_periods_monthly_and_biweekly(session: Session):
    monthly = upsert_tax_profile(
        session,
        legal_name="Demo C.A.",
        rif="J-12345678-9",
        taxpayer_type="ORDINARY",
        period_frequency=PERIOD_MONTHLY,
        tax_start_date=date(2026, 1, 1),
    )
    periods = list_tax_periods(monthly, reference=date(2026, 3, 15), count=18)
    assert [item["label"] for item in periods] == [
        "2026-03",
        "2026-02",
        "2026-01",
    ]
    assert periods[-1]["period_start"] == date(2026, 1, 1)
    assert periods[-1]["period_end"] == date(2026, 1, 31)

    biweekly = upsert_tax_profile(
        session,
        legal_name="Demo C.A.",
        rif="J-12345678-9",
        taxpayer_type="SPE",
        period_frequency=PERIOD_BIWEEKLY,
        tax_start_date=date(2026, 2, 1),
    )
    periods = list_tax_periods(biweekly, reference=date(2026, 3, 20), count=5)
    assert [item["label"] for item in periods] == [
        "2026-03-Q2",
        "2026-03-Q1",
        "2026-02-Q2",
        "2026-02-Q1",
    ]
