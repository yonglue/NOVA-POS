"""采购订单 A4 PDF 端点与汇率快照。"""

from fastapi.testclient import TestClient
from sqlmodel import Session

from app.deps import Actor, get_current_actor
from app.main import app
from app.models import PurchaseOrder, Supplier, SystemSettings


def _ensure_settings(session: Session) -> None:
    """装机环境一定有系统设置行；测试里补一行，保证汇率快照有来源。"""
    if session.get(SystemSettings, 1) is None:
        session.add(
            SystemSettings(
                id=1,
                company_name="MI EMPRESA C.A",
                rif="J-12345678-9",
                address="Valera, Trujillo",
                bcv_rate=36.5,
            )
        )
        session.commit()


def _make_supplier(session: Session) -> Supplier:
    supplier = Supplier(
        name="Proveedor PDF Test",
        contact_person="Ana Pérez",
        phone="0414-0000000",
        address="Valencia, Carabobo",
        payment_terms=30,
    )
    session.add(supplier)
    session.commit()
    session.refresh(supplier)
    return supplier


def test_purchase_order_pdf_and_rate_snapshot(client: TestClient, session: Session):
    _ensure_settings(session)
    supplier = _make_supplier(session)
    res = client.post(
        "/api/purchase-orders",
        json={
            "supplier_id": supplier.id,
            "supplier_name": supplier.name,
            "items": [
                {
                    "code": "PO-PDF-1",
                    "name": "Artículo de prueba",
                    "brand": "GENERAL",
                    "quantity": 4,
                    "unit_price": 12.5,
                }
            ],
        },
    )
    assert res.status_code == 200, res.text
    po_id = res.json()["po_id"]

    pdf = client.get(f"/api/purchase-orders/{po_id}/pdf")
    assert pdf.status_code == 200, pdf.text
    assert pdf.headers["content-type"].startswith("application/pdf")
    assert pdf.content.startswith(b"%PDF")
    assert len(pdf.content) > 2000
    import fitz

    text = "".join(page.get_text() for page in fitz.open(stream=pdf.content, filetype="pdf"))
    assert "$" not in text
    assert "12.50" in text

    session.expire_all()
    po = session.get(PurchaseOrder, po_id)
    assert po is not None
    # 下单时必须写入 BCV 汇率快照，A4 重打才能不随打印日汇率漂移
    assert po.bcv_rate is not None and po.bcv_rate > 0


def test_purchase_order_pdf_not_found(client: TestClient):
    res = client.get("/api/purchase-orders/999999/pdf")
    assert res.status_code == 404


def test_purchase_order_receipt_copy_without_cost_permission(
    client: TestClient, session: Session
):
    _ensure_settings(session)
    supplier = _make_supplier(session)
    res = client.post(
        "/api/purchase-orders",
        json={
            "supplier_id": supplier.id,
            "supplier_name": supplier.name,
            "items": [
                {
                    "code": "PO-RECEIPT-1",
                    "name": "Artículo para recepción",
                    "brand": "GENERAL",
                    "quantity": 6,
                    "unit_price": 9.5,
                }
            ],
        },
    )
    assert res.status_code == 200, res.text
    po_id = res.json()["po_id"]

    app.dependency_overrides[get_current_actor] = lambda: Actor(
        username="warehouse",
        role="warehouse",
        permissions=["procurement:view"],
    )
    full = client.get(f"/api/purchase-orders/{po_id}/pdf")
    assert full.status_code == 403

    receipt = client.get(f"/api/purchase-orders/{po_id}/pdf?copy=receipt")
    assert receipt.status_code == 200, receipt.text
    assert receipt.headers["content-type"].startswith("application/pdf")
    assert receipt.content.startswith(b"%PDF")
    assert "receipt" in receipt.headers.get("content-disposition", "")
