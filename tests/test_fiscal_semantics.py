"""第一刀税控语义：内部单默认、待开票队列、Mock 补开正单。"""

from fastapi.testclient import TestClient
from sqlmodel import Session, select

from app.models import InventoryTransaction, Order, Product


def _setup(session: Session) -> Product:
    part = Product(
        oem="FISCAL-TEST-1",
        name="Producto fiscal test",
        brand="GENERAL",
        stock=10,
        price=10.0,
        cost_price=5.0,
        tax_rate=0.0,
    )
    session.add(part)
    session.commit()
    session.refresh(part)
    return part


def _payload(*, invoice_requested: bool = False):
    return {
        "client_name": "Consumidor final",
        "payment_method": "Cash_USD",
        "sale_mode": "detal",
        "payment_splits": {"cashUsd": 10},
        "igtf_amount": 0,
        "invoice_requested": invoice_requested,
        "items": [
            {
                "oem": "FISCAL-TEST-1",
                "name": "Producto fiscal test",
                "brand": "GENERAL",
                "quantity": 1,
                "price": 10.0,
                "unit_code": "base",
            }
        ],
    }


def test_internal_sale_defaults_to_not_required(client: TestClient, session: Session):
    _setup(session)
    res = client.post("/api/pos/orders", json=_payload())
    assert res.status_code == 200, res.text
    data = res.json()
    assert data["document_kind"] == "INTERNAL_SALE"
    assert data["billing_status"] == "NOT_REQUIRED"

    session.expire_all()
    order = session.get(Order, data["order_id"])
    assert order.document_kind == "INTERNAL_SALE"
    assert order.billing_status == "NOT_REQUIRED"


def test_invoice_requested_enters_queue_and_mock_invoice_closes_it(
    client: TestClient, session: Session
):
    part = _setup(session)
    res = client.post("/api/pos/orders", json=_payload(invoice_requested=True))
    assert res.status_code == 200, res.text
    order_data = res.json()
    order_id = order_data["order_id"]
    assert order_data["document_kind"] == "INTERNAL_SALE"
    assert order_data["billing_status"] == "PENDING"

    pending = client.get("/api/fiscal/pending-invoices")
    assert pending.status_code == 200, pending.text
    assert any(row["order_id"] == order_id for row in pending.json()["items"])

    session.expire_all()
    order = session.get(Order, order_id)
    stock_before = session.get(Product, part.id).stock
    tx_before = len(session.exec(select(InventoryTransaction)).all())
    order_count_before = len(session.exec(select(Order)).all())

    issued = client.post(f"/api/fiscal/orders/{order_id}/invoice", json={})
    assert issued.status_code == 200, issued.text
    doc = issued.json()["document"]
    assert doc["mock"] is True
    assert doc["fiscal_invoice_no"].startswith("MOCK-")
    assert doc["total_bs"] == order_data["total_bs"]

    session.expire_all()
    order = session.get(Order, order_id)
    assert order.document_kind == "INTERNAL_SALE"
    assert order.billing_status == "INVOICED_LATER"
    assert session.get(Product, part.id).stock == stock_before
    assert len(session.exec(select(InventoryTransaction)).all()) == tx_before
    assert len(session.exec(select(Order)).all()) == order_count_before

    pending = client.get("/api/fiscal/pending-invoices")
    assert not any(row["order_id"] == order_id for row in pending.json()["items"])

    duplicate = client.post(f"/api/fiscal/orders/{order_id}/invoice", json={})
    assert duplicate.status_code == 409, duplicate.text
    assert duplicate.json()["detail"]["code"] == "ORDER_ALREADY_INVOICED"


def test_request_invoice_endpoint_marks_pending(client: TestClient, session: Session):
    _setup(session)
    res = client.post("/api/pos/orders", json=_payload())
    order_id = res.json()["order_id"]

    req = client.post(f"/api/fiscal/orders/{order_id}/request")
    assert req.status_code == 200, req.text
    assert req.json()["billing_status"] == "PENDING"

    session.expire_all()
    assert session.get(Order, order_id).billing_status == "PENDING"


def test_fiscal_mode_setting_round_trip(client: TestClient):
    res = client.post(
        "/api/settings",
        json={
            "company_name": "TOS ERP",
            "rif": "J-00000000-0",
            "address": "Valencia",
            "phone": "+58",
            "fiscal_mode_enabled": True,
        },
    )
    assert res.status_code == 200, res.text
    current = client.get("/api/settings")
    assert current.status_code == 200
    assert current.json()["fiscal_mode_enabled"] is True
