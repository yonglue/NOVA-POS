import asyncio
import json
from unittest.mock import MagicMock

from fastapi import HTTPException
import pytest

from app.deps import Actor
from app.models import Client, QuotationRecord
from app.routers import purchase_orders as po_router
from app.routers import quotations as q_router


def test_download_existing_quotation_pdf_no_copies_name_error(client, session, monkeypatch):
    quote = QuotationRecord(
        quotation_no="Q-AUDIT-001",
        client_name="Cliente Demo",
        operator="test_bot",
        total_usd=10.0,
        total_bs=9000.0,
        bcv_rate=900.0,
        lang="es",
        items_json=json.dumps([{"code": "A1", "name": "Item", "quantity": 1, "price": 10.0}]),
    )
    session.add(quote)
    session.commit()

    def fake_build_pdf(*, pdf_path, **_kwargs):
        with open(pdf_path, "wb") as fh:
            fh.write(b"%PDF-1.4\n%%EOF\n")

    monkeypatch.setattr(q_router, "build_quotation_pdf", fake_build_pdf)

    resp = client.get("/api/quotation/pdf/download?quotation_no=Q-AUDIT-001")
    assert resp.status_code == 200, resp.text
    assert resp.content.startswith(b"%PDF-")


def test_download_a4_quotation_strips_template_copies_when_merging(client, session, monkeypatch):
    quote = QuotationRecord(
        quotation_no="Q-AUDIT-002",
        client_name="Cliente Demo",
        operator="test_bot",
        total_usd=10.0,
        total_bs=9000.0,
        bcv_rate=900.0,
        lang="es",
        items_json=json.dumps([{"code": "A1", "name": "Item", "quantity": 1, "price": 10.0}]),
    )
    session.add(quote)
    session.commit()
    session.refresh(quote)

    captured = {}

    def fake_layout(_session, _doc_type, _paper):
        return {"settings": {"copies": 3}}

    def fake_build_pdf(*, pdf_path, layout, **_kwargs):
        captured["layout_copies"] = layout["settings"]["copies"]
        import fitz

        doc = fitz.open()
        doc.new_page()
        doc.save(pdf_path)
        doc.close()

    monkeypatch.setattr(q_router, "template_layout", fake_layout)
    monkeypatch.setattr(q_router, "build_quotation_pdf", fake_build_pdf)

    resp = client.get(f"/api/quotations/download/{quote.id}?source=quotation&copies=2")
    assert resp.status_code == 200, resp.text
    assert captured["layout_copies"] == 1


def test_clients_paginated_bounds(client):
    assert client.get("/api/clients/paginated?page=0").status_code == 422
    assert client.get("/api/clients/paginated?page_size=500").status_code == 422


def test_client_repayment_rejects_nan_rate(client, session):
    from app.routers import clients as clients_router
    from app.schemas import ClientPaymentPayload

    customer = Client(name="NaN Rate Client", debt=50.0, credit_limit=1000.0)
    session.add(customer)
    session.commit()
    session.refresh(customer)

    payload = ClientPaymentPayload.model_construct(
        client_id=customer.id,
        client_name=customer.name,
        amount_paid=10,
        currency="BS",
        payment_method="Pago_Movil",
        bcv_rate=float("nan"),
        request_id="nan-rate-test-001",
    )
    req = MagicMock()
    req.headers = {}
    with pytest.raises(HTTPException) as exc_info:
        clients_router.client_repayment(
            payload=payload,
            request=req,
            actor=Actor(username="admin", role="admin", permissions=["*"]),
            session=session,
        )
    assert exc_info.value.status_code == 400


def test_supplier_payment_attachment_magic_bytes(tmp_path, monkeypatch):
    assert po_router._matches_attachment_magic(".pdf", b"%PDF-1.7\n") is True
    assert po_router._matches_attachment_magic(".png", b"\x89PNG\r\n\x1a\nxxxx") is True
    assert po_router._matches_attachment_magic(".jpg", b"\xff\xd8\xff\xe0xxxx") is True
    assert po_router._matches_attachment_magic(".webp", b"RIFF1234WEBPvp8 ") is True
    assert po_router._matches_attachment_magic(".pdf", b"not-a-pdf") is False

    upload_dir = tmp_path / "uploads"
    monkeypatch.setattr(po_router, "UPLOAD_DIR", upload_dir)
    upload = MagicMock()
    upload.filename = "fake.pdf"
    chunks = [b"<html>not pdf</html>", b""]

    async def fake_read(_size):
        return chunks.pop(0)

    upload.read = fake_read

    with pytest.raises(HTTPException) as exc_info:
        asyncio.run(
            po_router.upload_supplier_payment_attachment(
                file=upload,
                actor=Actor(username="admin", role="admin", permissions=["*"]),
            )
        )
    assert exc_info.value.status_code == 400
    assert list(upload_dir.iterdir()) == []
