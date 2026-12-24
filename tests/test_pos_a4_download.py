"""历史订单/报价单 A4 PDF 下载接口。"""
from fastapi.testclient import TestClient
from sqlmodel import Session

from app.models import Order, OrderItem, QuotationRecord


def test_download_a4_pdf_by_order_id(client: TestClient, session: Session):
    order = Order(
        order_no="A4-TEST-001",
        client_name="Cliente General",
        operator="tester",
        total_usd=10.0,
        total_bs=365.0,
        bcv_rate=36.5,
        payment_method="Cash_USD",
        status="COMPLETED",
        payment_status="PAID",
    )
    session.add(order)
    session.commit()
    session.refresh(order)
    session.add(
        OrderItem(
            order_id=order.id,
            code="A4-SKU-1",
            name="Producto A4",
            quantity=1,
            price_usd=10.0,
            subtotal_usd=10.0,
            tax_rate=0.0,
        )
    )
    session.commit()

    res = client.get(f"/api/quotations/download/{order.id}?source=order")
    assert res.status_code == 200, res.text
    assert res.headers["content-type"].startswith("application/pdf")
    assert res.content.startswith(b"%PDF")


def test_quotations_list_exposes_pos_fields(client: TestClient, session: Session):
    record = QuotationRecord(
        quotation_no="A4-QUOTE-FIELDS",
        client_name="Cliente POS",
        operator="cajero1",
        total_usd=12.5,
        total_bs=456.25,
        bcv_rate=36.5,
        lang="es",
        items_json="[]",
    )
    session.add(record)
    session.commit()
    session.refresh(record)

    res = client.get("/api/quotations")
    assert res.status_code == 200, res.text
    row = next(
        item
        for item in res.json()
        if item["quotation_no"] == "A4-QUOTE-FIELDS"
    )
    assert row["client_name"] == "Cliente POS"
    assert row["total_usd"] == 12.5
    assert row["created_at"]
    assert row["operator"] == "cajero1"
    assert row["status"] == "QUOTED"


def test_download_a4_pdf_by_quotation_id(client: TestClient, session: Session):
    record = QuotationRecord(
        quotation_no="A4-QUOTE-001",
        client_name="Cliente General",
        total_usd=10.0,
        total_bs=365.0,
        bcv_rate=36.5,
        lang="es",
        items_json='[{"code":"A4-SKU-2","name":"Cotizado","quantity":1,"price":10.0}]',
    )
    session.add(record)
    session.commit()
    session.refresh(record)

    res = client.get(
        f"/api/quotations/download/{record.id}?source=quotation"
    )
    assert res.status_code == 200, res.text
    assert res.content.startswith(b"%PDF")
