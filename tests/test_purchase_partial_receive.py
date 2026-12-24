import json
from sqlmodel import Session, select

from app.models import InventoryTransaction, Product, PurchaseOrder, Supplier, SupplierPaymentAllocation


def _create_po(engine, *, qty=10, price=10.0, **fields):
    with Session(engine) as s:
        supplier = Supplier(name=f"Sup-{qty}-{price}-{fields.get('expected_date','')}")
        s.add(supplier)
        s.commit()
        s.refresh(supplier)
        items = [{
            "code": "PARTIAL-001",
            "brand": "GENERAL",
            "name": "Partial Part",
            "quantity": qty,
            "unit_price": price,
        }]
        po = PurchaseOrder(
            po_no=f"PO-PARTIAL-{qty}-{price}",
            supplier_id=supplier.id,
            items_json=json.dumps(items),
            **fields,
        )
        s.add(po)
        s.commit()
        s.refresh(po)
        return po.id, supplier.id


def test_partial_receive_then_complete(concurrent_client, concurrent_engine):
    po_id, supplier_id = _create_po(concurrent_engine)

    first = concurrent_client.post(
        f"/api/purchase-orders/{po_id}/receive",
        json={"items": [{"code": "PARTIAL-001", "brand": "GENERAL", "quantity": 4}]},
    )
    assert first.status_code == 200, first.text

    with Session(concurrent_engine) as s:
        po = s.get(PurchaseOrder, po_id)
        assert po.status == "PARTIALLY_RECEIVED"
        assert abs(po.received_amount_usd - 40.0) < 0.01
        assert po.received_at is not None
        assert po.due_date is not None
        product = s.exec(select(Product).where(Product.code == "PARTIAL-001")).first()
        assert product.stock == 4
        assert abs(s.get(Supplier, supplier_id).debt_usd - 40.0) < 0.01
        txs = s.exec(
            select(InventoryTransaction).where(
                InventoryTransaction.part_code == "PARTIAL-001"
            )
        ).all()
        assert len(txs) == 1 and txs[0].quantity == 4

    second = concurrent_client.post(
        f"/api/purchase-orders/{po_id}/receive",
        json={"items": [{"code": "PARTIAL-001", "brand": "GENERAL", "quantity": 6}]},
    )
    assert second.status_code == 200, second.text

    with Session(concurrent_engine) as s:
        po = s.get(PurchaseOrder, po_id)
        assert po.status == "RECEIVED"
        assert abs(po.received_amount_usd - 100.0) < 0.01
        product = s.exec(select(Product).where(Product.code == "PARTIAL-001")).first()
        assert product.stock == 10
        assert abs(s.get(Supplier, supplier_id).debt_usd - 100.0) < 0.01
        received = json.loads(po.received_items_json)
        assert received[0]["received_quantity"] == 10


def test_partial_receive_cannot_exceed_pending(concurrent_client, concurrent_engine):
    po_id, _ = _create_po(concurrent_engine, qty=5)

    res = concurrent_client.post(
        f"/api/purchase-orders/{po_id}/receive",
        json={"items": [{"code": "PARTIAL-001", "brand": "GENERAL", "quantity": 6}]},
    )
    assert res.status_code == 400

    with Session(concurrent_engine) as s:
        assert s.exec(select(Product).where(Product.code == "PARTIAL-001")).first() is None
        po = s.get(PurchaseOrder, po_id)
        assert po.status == "PENDING"
        assert po.received_amount_usd == 0


def test_partial_receive_rejects_unknown_item(concurrent_client, concurrent_engine):
    po_id, _ = _create_po(concurrent_engine)
    res = concurrent_client.post(
        f"/api/purchase-orders/{po_id}/receive",
        json={"items": [{"code": "NOT-IN-PO", "brand": "GENERAL", "quantity": 1}]},
    )
    assert res.status_code == 400


def test_create_po_persists_metadata(concurrent_client, concurrent_engine):
    supplier_name = "Meta Supplier"
    payload = {
        "supplier_name": supplier_name,
        "expected_date": "2026-12-01",
        "payment_terms_days": 15,
        "supplier_invoice_no": "INV-001",
        "notes": "Entregar por la mañana",
        "items": [{
            "code": "META-001",
            "brand": "GENERAL",
            "name": "Meta Part",
            "quantity": 2,
            "unit_price": 5.0,
        }],
    }
    res = concurrent_client.post("/api/purchase-orders", json=payload)
    assert res.status_code == 200, res.text
    po_id = res.json()["po_id"]

    with Session(concurrent_engine) as s:
        po = s.get(PurchaseOrder, po_id)
        assert po.expected_date.isoformat() == "2026-12-01"
        assert po.payment_terms_days == 15
        assert po.supplier_invoice_no == "INV-001"
        assert po.notes == "Entregar por la mañana"

def test_partial_receive_then_supplier_payment_fifo(concurrent_client, concurrent_engine):
    po_id, supplier_id = _create_po(concurrent_engine, qty=10, price=10.0)

    received = concurrent_client.post(
        f"/api/purchase-orders/{po_id}/receive",
        json={"items": [{"code": "PARTIAL-001", "brand": "GENERAL", "quantity": 4}]},
    )
    assert received.status_code == 200, received.text

    paid = concurrent_client.post(
        f"/api/suppliers/{supplier_id}/pay",
        json={
            "amount_paid": 15.0,
            "currency": "USD",
            "payment_method": "CASH_USD",
            "reference_no": "PAY-PARTIAL",
            "attachment_url": "/uploads/test.pdf",
        },
    )
    assert paid.status_code == 200, paid.text
    body = paid.json()
    assert abs(body["remaining_debt"] - 25.0) < 0.01
    assert body["allocations"][0]["po_no"].startswith("PO-PARTIAL-")
    assert body["allocations"][0]["status"] == "PARTIAL"
    assert abs(body["allocations"][0]["unpaid_remaining"] - 25.0) < 0.01

    with Session(concurrent_engine) as s:
        po = s.get(PurchaseOrder, po_id)
        assert abs(po.received_amount_usd - 40.0) < 0.01
        assert abs(po.paid_amount_usd - 15.0) < 0.01
        assert po.payment_status == "PARTIAL"
        assert abs(s.get(Supplier, supplier_id).debt_usd - 25.0) < 0.01
        allocation = s.exec(
            select(SupplierPaymentAllocation).where(
                SupplierPaymentAllocation.purchase_order_id == po_id
            )
        ).first()
        assert allocation is not None
        assert abs(allocation.amount_usd - 15.0) < 0.01

    aging = concurrent_client.get("/api/finance/aging-summary?side=ap")
    assert aging.status_code == 200, aging.text
    assert abs(aging.json()["total_debt"] - 25.0) < 0.01

    final_payment = concurrent_client.post(
        f"/api/suppliers/{supplier_id}/pay",
        json={
            "amount_paid": 25.0,
            "currency": "USD",
            "payment_method": "CASH_USD",
            "reference_no": "PAY-FINAL",
            "attachment_url": "/uploads/test.pdf",
        },
    )
    assert final_payment.status_code == 200, final_payment.text
    assert abs(final_payment.json()["remaining_debt"]) < 0.01

    with Session(concurrent_engine) as s:
        po = s.get(PurchaseOrder, po_id)
        assert po.payment_status == "PAID"
        assert abs(po.paid_amount_usd - 40.0) < 0.01
        assert abs(s.get(Supplier, supplier_id).debt_usd) < 0.01


def test_partial_receive_request_id_replays_and_rejects_changed_items(
    concurrent_client, concurrent_engine
):
    po_id, supplier_id = _create_po(concurrent_engine)

    payload = {
        "request_id": "receive-idem-001",
        "items": [{"code": "PARTIAL-001", "brand": "GENERAL", "quantity": 4}],
    }
    first = concurrent_client.post(f"/api/purchase-orders/{po_id}/receive", json=payload)
    retry = concurrent_client.post(f"/api/purchase-orders/{po_id}/receive", json=payload)
    changed = concurrent_client.post(
        f"/api/purchase-orders/{po_id}/receive",
        json={**payload, "items": [{"code": "PARTIAL-001", "brand": "GENERAL", "quantity": 5}]},
    )

    assert first.status_code == 200, first.text
    assert retry.status_code == 200, retry.text
    assert retry.json()["idempotent"] is True
    assert changed.status_code == 409, changed.text
    assert changed.json()["detail"]["code"] == "IDEMPOTENCY_CONFLICT"

    with Session(concurrent_engine) as s:
        po = s.get(PurchaseOrder, po_id)
        assert po.status == "PARTIALLY_RECEIVED"
        assert abs(po.received_amount_usd - 40.0) < 0.01
        product = s.exec(select(Product).where(Product.code == "PARTIAL-001")).first()
        assert product.stock == 4
        assert abs(s.get(Supplier, supplier_id).debt_usd - 40.0) < 0.01

