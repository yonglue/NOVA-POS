"""供应商付款流程：到期日排序、手动核销、凭证必传、付款统计。"""

from datetime import datetime, timezone

from sqlmodel import select

from app.models import PurchaseOrder, Supplier, SupplierPaymentAllocation, SupplierPaymentRecord


def _supplier(session, name, debt):
    sup = Supplier(name=name, debt_usd=debt)
    session.add(sup)
    session.commit()
    session.refresh(sup)
    return sup


def _po(session, supplier, no, total, due):
    po = PurchaseOrder(
        po_no=no,
        supplier_id=supplier.id,
        supplier_name=supplier.name,
        status="RECEIVED",
        payment_status="UNPAID",
        total_amount_usd=total,
        received_amount_usd=total,
        due_date=due,
        items_json="[]",
    )
    session.add(po)
    session.commit()
    session.refresh(po)
    return po


def test_auto_allocation_orders_by_due_date(client, session):
    sup = _supplier(session, "Pago Auto", 300.0)
    later = _po(session, sup, "PO-AUTO-LATE", 200.0, datetime(2026, 12, 10))
    earlier = _po(session, sup, "PO-AUTO-EARLY", 100.0, datetime(2026, 12, 5))

    res = client.post(
        f"/api/suppliers/{sup.id}/pay",
        json={
            "amount_paid": 150.0,
            "currency": "USD",
            "payment_method": "Cash_USD",
            "attachment_url": "/uploads/test.pdf",
        },
    )
    assert res.status_code == 200, res.text
    body = res.json()
    assert body["allocations"][0]["po_no"] == earlier.po_no
    assert body["allocations"][0]["amount"] == 100.0
    assert body["allocations"][1]["po_no"] == later.po_no
    assert body["allocations"][1]["amount"] == 50.0


def test_manual_allocation_and_history(client, session):
    sup = _supplier(session, "Pago Manual", 300.0)
    first = _po(session, sup, "PO-MAN-1", 100.0, datetime(2026, 12, 5))
    second = _po(session, sup, "PO-MAN-2", 200.0, datetime(2026, 12, 10))

    res = client.post(
        f"/api/suppliers/{sup.id}/pay",
        json={
            "amount_paid": 100.0,
            "currency": "USD",
            "payment_method": "Zelle",
            "allocation_mode": "MANUAL",
            "allocations": [{"purchase_order_id": second.id, "amount_usd": 100.0}],
            "attachment_url": "/uploads/test.pdf",
            "reference_no": "ZELLE-001",
        },
    )
    assert res.status_code == 200, res.text
    assert res.json()["allocation_mode"] == "MANUAL"

    session.expire_all()
    assert session.get(PurchaseOrder, first.id).paid_amount_usd == 0.0
    assert session.get(PurchaseOrder, second.id).paid_amount_usd == 100.0
    allocation = session.exec(
        select(SupplierPaymentAllocation).where(
            SupplierPaymentAllocation.purchase_order_id == second.id
        )
    ).one()
    assert allocation.allocation_type == "MANUAL"

    history = client.get(f"/api/suppliers/{sup.id}/payments")
    assert history.status_code == 200, history.text
    data = history.json()
    assert data["summary"]["payment_count"] == 1
    assert data["method_totals"][0]["payment_method"] == "Zelle"
    assert data["payments"][0]["attachment_url"] == "/uploads/test.pdf"


def test_manual_sum_must_match_payment(client, session):
    sup = _supplier(session, "Pago Manual Mismatch", 100.0)
    po = _po(session, sup, "PO-MAN-MISMATCH", 100.0, datetime(2026, 12, 5))
    res = client.post(
        f"/api/suppliers/{sup.id}/pay",
        json={
            "amount_paid": 100.0,
            "currency": "USD",
            "allocation_mode": "MANUAL",
            "allocations": [{"purchase_order_id": po.id, "amount_usd": 50.0}],
            "attachment_url": "/uploads/test.pdf",
        },
    )
    assert res.status_code == 400, res.text


def test_payment_requires_attachment(client, session):
    sup = _supplier(session, "Pago Sin Comprobante", 50.0)
    res = client.post(
        f"/api/suppliers/{sup.id}/pay",
        json={"amount_paid": 50.0, "currency": "USD"},
    )
    assert res.status_code == 422, res.text


def test_supplier_open_orders_sorted_by_due_date(client, session):
    sup = _supplier(session, "Open Orders Due", 300.0)
    _po(session, sup, "PO-OPEN-LATE", 200.0, datetime(2026, 12, 10))
    _po(session, sup, "PO-OPEN-EARLY", 100.0, datetime(2026, 12, 5))
    res = client.get(f"/api/suppliers/{sup.id}/open-purchase-orders")
    assert res.status_code == 200, res.text
    assert [row["po_no"] for row in res.json()] == ["PO-OPEN-EARLY", "PO-OPEN-LATE"]


def test_supplier_payment_upload_requires_pdf_or_image(client):
    res = client.post(
        "/api/suppliers/payment-attachment",
        files={"file": ("proof.txt", b"not allowed", "text/plain")},
    )
    assert res.status_code == 400, res.text
