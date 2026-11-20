"""采购订单 A4 PDF 端点与汇率快照。"""

from fastapi.testclient import TestClient
from sqlmodel import Session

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
                    "oem": "PO-PDF-1",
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

    session.expire_all()
    po = session.get(PurchaseOrder, po_id)
    assert po is not None
    # 下单时必须写入 BCV 汇率快照，A4 重打才能不随打印日汇率漂移
    assert po.bcv_rate is not None and po.bcv_rate > 0


def test_purchase_order_pdf_not_found(client: TestClient):
    res = client.get("/api/purchase-orders/999999/pdf")
    assert res.status_code == 404
