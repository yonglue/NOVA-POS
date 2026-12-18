from datetime import datetime
from sqlmodel import Session
from app.models import Supplier, PurchaseOrder


def test_supplier_statement_pdf(concurrent_client, concurrent_engine):
    with Session(concurrent_engine) as s:
        sup = Supplier(name="PDF Supplier", debt_usd=500.0)
        s.add(sup)
        s.commit(); s.refresh(sup)

        po = PurchaseOrder(
            po_no="PO-PDF-1",
            supplier_id=sup.id,
            items_json="[]",
            total_amount_usd=100.0,
            received_amount_usd=100.0,
            paid_amount_usd=0.0,
            payment_status="UNPAID",
            due_date=datetime(2026, 1, 1),
            status="RECEIVED",
        )
        s.add(po)
        s.commit()
        sid = sup.id

    # 1. 正常请求 PDF
    res = concurrent_client.get(f"/api/suppliers/{sid}/statement")
    assert res.status_code == 200
    assert "application/pdf" in res.headers["content-type"]
    assert res.content.startswith(b"%PDF")
    import fitz

    text = "".join(page.get_text() for page in fitz.open(stream=res.content, filetype="pdf"))
    assert "$" not in text
    assert "500.00" in text

    # 2. 供应商不存在 → 404
    res = concurrent_client.get("/api/suppliers/999999/statement")
    assert res.status_code == 404
