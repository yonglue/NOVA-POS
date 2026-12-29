"""多门店 P5：每店独立税务档案、税控终端归属与 Libro 按店隔离。"""

from datetime import date, datetime

from sqlmodel import select

from app.fiscal.models import FiscalDocument, FiscalTerminal, TaxBookRun, TaxProfile
from app.models import Order, Store
from app.services.inventory_balance import ensure_default_context
from app.services.tax_book_service import (
    collect_sales_entries,
    generate_tax_book_run,
    get_tax_profile,
    upsert_tax_profile,
)


def _profile(session, store_key="default", rif="J-0001"):
    return upsert_tax_profile(
        session,
        store_key=store_key,
        legal_name="Tienda " + store_key,
        rif=rif,
        taxpayer_type="ORDINARY",
        period_frequency="MONTHLY",
    )


def test_tax_profile_api_per_store(client, session):
    default_store, _wh, _ledger = ensure_default_context(session)
    store2 = Store(code="S02", name="Sucursal 2", rif="J-222", is_active=True)
    session.add(store2)
    session.commit()
    session.refresh(store2)

    res = client.put(
        f"/api/accounting/tax-profile?store_id={store2.id}",
        json={
            "legal_name": "Sucursal Dos C.A.",
            "rif": "J-22222222",
            "taxpayer_type": "ORDINARY",
            "period_frequency": "MONTHLY",
            "default_aliquot": "16",
            "status": "ACTIVE",
        },
    )
    assert res.status_code == 200, res.text
    assert res.json()["profile"]["rif"] == "J-22222222"

    # 总店(default)档案不受影响
    default_res = client.get("/api/accounting/tax-profile")
    assert default_res.status_code == 200
    assert default_res.json()["profile"] is None

    store2_res = client.get(f"/api/accounting/tax-profile?store_id={store2.id}")
    assert store2_res.json()["profile"]["rif"] == "J-22222222"
    assert store2_res.json()["profile"]["store_key"] == f"store:{store2.id}"


def test_tax_profiles_and_sales_books_are_store_scoped(session):
    default_store, _wh, _ledger = ensure_default_context(session)
    store2 = Store(code="S02", name="Sucursal 2", rif="J-222", is_active=True)
    session.add(store2)
    session.flush()

    term1 = FiscalTerminal(code="T-S01", name="Terminal S01", store_id=default_store.id)
    term2 = FiscalTerminal(code="T-S02", name="Terminal S02", store_id=store2.id)
    session.add_all([term1, term2])
    session.flush()

    o1 = Order(order_no="P5-O1", client_name="C1", operator="u", total_usd=100, total_bs=3600,
               bcv_rate=36, payment_method="CASH", status="COMPLETED", business_date="2026-12-10",
               store_id=default_store.id)
    o2 = Order(order_no="P5-O2", client_name="C2", operator="u", total_usd=50, total_bs=1800,
               bcv_rate=36, payment_method="CASH", status="COMPLETED", business_date="2026-12-11",
               store_id=store2.id)
    session.add_all([o1, o2])
    session.flush()

    issued = datetime(2026, 12, 12, 10, 0)
    session.add_all([
        FiscalDocument(terminal_id=term1.id, order_id=o1.id, document_type="INVOICE", status="ISSUED",
                       idempotency_key="p5-doc-1", fiscal_invoice_no="F-001", fiscal_control_no="C-001",
                       fiscal_issued_at=issued, bcv_rate=36, base_total_bs=1000, tax_total_bs=160,
                       total_bs=1160, client_name="C1", client_rif="V-1"),
        FiscalDocument(terminal_id=term2.id, order_id=o2.id, document_type="INVOICE", status="ISSUED",
                       idempotency_key="p5-doc-2", fiscal_invoice_no="F-002", fiscal_control_no="C-002",
                       fiscal_issued_at=issued, bcv_rate=36, base_total_bs=500, tax_total_bs=80,
                       total_bs=580, client_name="C2", client_rif="V-2"),
    ])
    session.commit()

    p1 = _profile(session, "default", "J-111")
    p2 = _profile(session, f"store:{store2.id}", "J-222")
    session.commit()

    assert get_tax_profile(session, f"store:{store2.id}").rif == "J-222"

    period = dict(period_start=date(2026, 12, 1), period_end=date(2026, 12, 31))
    e1 = collect_sales_entries(session, profile=p1, store_id=default_store.id, **period)
    e2 = collect_sales_entries(session, profile=p2, store_id=store2.id, **period)
    assert [e.doc_no for e in e1] == ["F-001"]
    assert [e.doc_no for e in e2] == ["F-002"]

    run1 = generate_tax_book_run(session, p1, book="SALES", actor="tester", **period)
    run2 = generate_tax_book_run(session, p2, book="SALES", actor="tester", **period)
    session.commit()
    assert run1.tax_profile_id == p1.id
    assert run2.tax_profile_id == p2.id
    assert run1.total_bs == 1160
    assert run2.total_bs == 580
    assert session.exec(select(TaxBookRun).where(TaxBookRun.tax_profile_id == p2.id)).all()
    assert session.exec(select(TaxProfile).where(TaxProfile.store_key == "default")).first().rif == "J-111"
