from __future__ import annotations

from datetime import date, datetime
from types import SimpleNamespace
import json

import fitz
from fastapi.testclient import TestClient
from sqlmodel import Session

from app.models import Order, SystemSettings
from app.services.doc_pdf import build_order_pdf


def _extract_text(pdf_path) -> str:
    doc = fitz.open(str(pdf_path))
    try:
        return "\n".join(page.get_text() for page in doc)
    finally:
        doc.close()


def test_build_order_pdf_wholesale_credit_delivery_transfer_and_es_label(tmp_path):
    order = SimpleNamespace(
        order_no="M-00099",
        client_name="Distribuidora Centro",
        client_rif="J-12345678-9",
        bcv_rate=40.0,
        base_amount_usd=100.0,
        tax_amount_usd=16.0,
        igtf_amount_usd=0.0,
        total_usd=116.0,
        total_bs=4640.0,
        gross_amount_usd=100.0,
        discount_amount_usd=0.0,
        client_discount_percent=0.0,
        status="COMPLETED",
        payment_status="PARTIAL",
        paid_amount_usd=40.0,
        due_date=date(2027, 1, 15),
        payment_terms_days=30,
        delivery_date=date(2026, 12, 22),
        delivery_address="Av. Principal, Galpon 4",
        client_ref="OC-8877",
        payment_splits=json.dumps({"transfer": 1600.0, "cashUsd": 40.0}),
        payment_reference="REF-9911",
        change_usd=0.0,
        created_at=datetime(2026, 12, 21, 10, 30),
        items=[],
    )
    client_obj = SimpleNamespace(
        client_code="C-001",
        name="Distribuidora Centro",
        rif_or_cedula="J-12345678-9",
        address="Calle 10",
        phone="0414-555-0000",
    )
    items = [
        SimpleNamespace(
            code="SKU-1",
            name="Producto X",
            quantity=2,
            price_usd=50.0,
            subtotal_usd=100.0,
            unit_code="unidad",
            base_quantity=2,
            unit_label="unidad",
            base_unit_label="unidad",
            is_packaging=False,
        )
    ]
    out = tmp_path / "wholesale_credit.pdf"
    build_order_pdf(
        pdf_path=str(out),
        order=order,
        items=items,
        client_obj=client_obj,
        settings=SystemSettings(company_name="NOVA"),
        vendor_name="admin",
        lang="es",
        include_client_pii=True,
    )
    txt = _extract_text(out)
    assert "TOTAL USD:" in txt
    assert "116.00" in txt
    assert "Crédito (30d)" in txt
    assert "Parcial" in txt
    assert "2027-01-15" in txt
    assert "OC-8877" in txt
    assert "2026-12-22" in txt
    assert "Av. Principal, Galpon 4" in txt
    assert "Transferencia Bs" in txt
    assert "J-12345678-9" in txt


def test_build_order_pdf_masks_pii_and_marks_refunded(tmp_path):
    order = SimpleNamespace(
        order_no="M-00100",
        client_name="Cliente Privado",
        client_rif="V-99887766",
        bcv_rate=40.0,
        base_amount_usd=50.0,
        tax_amount_usd=8.0,
        igtf_amount_usd=0.0,
        total_usd=58.0,
        total_bs=2320.0,
        gross_amount_usd=50.0,
        discount_amount_usd=0.0,
        client_discount_percent=0.0,
        status="REFUNDED",
        payment_status="PAID",
        paid_amount_usd=58.0,
        due_date=None,
        payment_terms_days=0,
        delivery_date=None,
        delivery_address="Dir Secreta",
        client_ref="OC-SECRET",
        payment_splits=None,
        payment_reference=None,
        change_usd=0.0,
        created_at=datetime(2026, 12, 21, 11, 0),
        items=[SimpleNamespace(refunded_amount_usd=58.0)],
    )
    client_obj = SimpleNamespace(
        client_code="C-002",
        name="Cliente Privado",
        rif_or_cedula="V-99887766",
        address="Av. Secreta 99",
        phone="0414-999-9999",
    )
    items = [
        SimpleNamespace(
            code="SKU-2",
            name="Producto Y",
            quantity=1,
            price_usd=50.0,
            subtotal_usd=50.0,
            unit_code="unidad",
            base_quantity=1,
            unit_label="unidad",
            base_unit_label="unidad",
            is_packaging=False,
        )
    ]
    out = tmp_path / "refunded_masked.pdf"
    build_order_pdf(
        pdf_path=str(out),
        order=order,
        items=items,
        client_obj=client_obj,
        settings=SystemSettings(company_name="NOVA"),
        vendor_name="cajero",
        lang="es",
        include_client_pii=False,
    )
    txt = _extract_text(out)
    assert "DEVUELTO / ANULADO" in txt
    assert "V-99887766" not in txt
    assert "Av. Secreta 99" not in txt
    assert "0414-999-9999" not in txt
    assert "Dir Secreta" not in txt
    assert "OC-SECRET" not in txt


def test_download_a4_rejects_fiscal_invoice_order(client: TestClient, session: Session):
    fiscal_order = Order(
        order_no="F-TEST-409",
        client_name="Cliente Fiscal",
        bcv_rate=40.0,
        total_usd=11.6,
        total_bs=464.0,
        base_amount_usd=10.0,
        tax_amount_usd=1.6,
        payment_method="CASH_USD",
        sales_channel="fiscal",
        sale_mode="detal",
        document_kind="FISCAL_INVOICE",
        billing_status="INVOICED",
        status="COMPLETED",
        operator="admin",
    )
    session.add(fiscal_order)
    session.commit()
    session.refresh(fiscal_order)

    res = client.get(f"/api/quotations/download/{fiscal_order.id}?source=order")
    assert res.status_code == 409, res.text
    assert "Facturas emitidas" in res.json()["detail"]


def test_build_quotation_pdf_masks_pii(tmp_path):
    from app.services.quotation_pdf import build_quotation_pdf

    client_obj = SimpleNamespace(
        client_code="C-009",
        name="Cliente Quote",
        rif_or_cedula="J-55667788-0",
        address="Calle Privada 123",
        phone="0414-000-1111",
    )
    items = [
        SimpleNamespace(
            code="SKU-Q",
            name="Item Cotizado",
            quantity=1,
            price_usd=25.0,
            subtotal_usd=25.0,
            unit_code="unidad",
            base_quantity=1,
            unit_label="unidad",
            base_unit_label="unidad",
            is_packaging=False,
        )
    ]
    out = tmp_path / "quote_masked.pdf"
    build_quotation_pdf(
        pdf_path=str(out),
        quotation_no="Q-0001",
        client_name="Cliente Quote",
        client_obj=client_obj,
        items=items,
        total_usd=25.0,
        total_bs=1000.0,
        lang="es",
        settings=SystemSettings(company_name="NOVA"),
        vendor_name="cajero",
        include_client_pii=False,
    )
    txt = _extract_text(out)
    assert "J-55667788-0" not in txt
    assert "Calle Privada 123" not in txt
    assert "0414-000-1111" not in txt


def test_download_a4_copies_merges_pages(client: TestClient, session: Session):
    from app.models import OrderItem

    order = Order(
        order_no="M-COPY-001",
        client_name="Cliente Detal",
        bcv_rate=40.0,
        total_usd=116.0,
        total_bs=4640.0,
        base_amount_usd=100.0,
        tax_amount_usd=16.0,
        payment_method="CASH_USD",
        sales_channel="detal",
        sale_mode="detal",
        document_kind="INTERNAL_SALE",
        status="COMPLETED",
        operator="admin",
    )
    session.add(order)
    session.flush()
    session.add(
        OrderItem(
            order_id=order.id,
            code="SKU-COPY",
            name="Producto Copia",
            quantity=1,
            price_usd=100.0,
            subtotal_usd=100.0,
            base_subtotal_usd=100.0,
            tax_subtotal_usd=16.0,
        )
    )
    session.commit()

    r1 = client.get(f"/api/quotations/download/{order.id}?source=order&copies=1")
    assert r1.status_code == 200, r1.text
    d1 = fitz.open(stream=r1.content, filetype="pdf")
    try:
        pages_single = len(d1)
    finally:
        d1.close()
    assert pages_single == 1

    r3 = client.get(f"/api/quotations/download/{order.id}?source=order&copies=3")
    assert r3.status_code == 200, r3.text
    d3 = fitz.open(stream=r3.content, filetype="pdf")
    try:
        assert len(d3) == pages_single * 3
        assert all("M-COPY-001" in d3[i].get_text() for i in range(len(d3)))
    finally:
        d3.close()

    assert client.get(f"/api/quotations/download/{order.id}?source=order&copies=0").status_code == 422
    assert client.get(f"/api/quotations/download/{order.id}?source=order&copies=6").status_code == 422
