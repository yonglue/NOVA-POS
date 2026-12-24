from datetime import date, datetime, timezone
import json
from sqlmodel import Session, select

from app.deps import Actor, get_current_actor
from app.main import app
from app.models import (
    AuditLog,
    PurchaseOrder,
    Supplier,
    SupplierPaymentRecord,
)
from app.services.aging import get_ap_aging


def _seed_supplier_with_po_and_payment(
    concurrent_client,
    engine,
    *,
    po_no="PO-VOID-001",
    po_total=100.0,
    pay_amount=60.0,
):
    now_utc = datetime.now(timezone.utc).replace(tzinfo=None)
    with Session(engine) as s:
        sup = Supplier(name=f"Sup-{po_no}", debt_usd=po_total)
        s.add(sup)
        s.commit()
        s.refresh(sup)
        po = PurchaseOrder(
            po_no=po_no,
            supplier_id=sup.id,
            status="RECEIVED",
            base_amount_usd=po_total,
            total_amount_usd=po_total,
            received_amount_usd=po_total,
            paid_amount_usd=0.0,
            payment_status="UNPAID",
            received_at=now_utc,
            due_date=now_utc,
            items_json=json.dumps([{
                "code": f"SKU-{po_no}",
                "brand": "GENERAL",
                "name": "Part",
                "quantity": 1,
                "unit_price": po_total,
            }]),
        )
        s.add(po)
        s.commit()
        s.refresh(po)
        sup_id, po_id = sup.id, po.id

    pay_res = concurrent_client.post(
        f"/api/suppliers/{sup_id}/pay",
        json={
            "amount_paid": pay_amount,
            "currency": "USD",
            "payment_method": "Cash_USD",
            "allocation_mode": "AUTO",
            "attachment_url": "/uploads/test-proof.png",
            "attachment_name": "proof.png",
            "request_id": f"pay-{po_no}-{int(pay_amount)}",
        },
    )
    assert pay_res.status_code == 200, pay_res.text
    payment_id = pay_res.json()["payment_id"]
    return sup_id, po_id, payment_id


def test_void_supplier_payment_reverts_po_and_debt_and_aging(
    concurrent_client, concurrent_engine
):
    sup_id, po_id, payment_id = _seed_supplier_with_po_and_payment(
        concurrent_client,
        concurrent_engine,
        po_no="PO-VOID-PART",
        po_total=100.0,
        pay_amount=60.0,
    )

    # Confirm aging sees unpaid = 40 before void
    with Session(concurrent_engine) as s:
        aging_before = get_ap_aging(s, date.today())
        row_before = next(
            e for e in aging_before["entities"] if e["supplier_id"] == sup_id
        )
        assert abs(row_before["total_debt"] - 40.0) < 0.01

    void_res = concurrent_client.post(
        f"/api/suppliers/payments/{payment_id}/void",
        json={"reason": "Error de registro"},
    )
    assert void_res.status_code == 200, void_res.text
    body = void_res.json()
    assert body["payment_id"] == payment_id
    assert abs(body["restored_debt_usd"] - 60.0) < 0.01
    assert abs(body["remaining_debt"] - 100.0) < 0.01

    # Verify DB state & audit log
    with Session(concurrent_engine) as s:
        sup = s.get(Supplier, sup_id)
        po = s.get(PurchaseOrder, po_id)
        payment = s.get(SupplierPaymentRecord, payment_id)
        audit = s.exec(
            select(AuditLog).where(AuditLog.action == "VOID_SUPPLIER_PAYMENT")
        ).all()
        assert abs(sup.debt_usd - 100.0) < 0.01
        assert abs(po.paid_amount_usd - 0.0) < 0.01
        assert po.payment_status == "UNPAID"
        assert payment.voided_at is not None
        assert payment.void_reason == "Error de registro"
        assert len(audit) >= 1

        aging_after = get_ap_aging(s, date.today())
        row_after = next(
            e for e in aging_after["entities"] if e["supplier_id"] == sup_id
        )
        assert abs(row_after["total_debt"] - 100.0) < 0.01

    # Verify payment history excludes voided payment from totals but retains record
    hist = concurrent_client.get(f"/api/suppliers/{sup_id}/payments")
    assert hist.status_code == 200, hist.text
    hdata = hist.json()
    assert hdata["summary"]["paid_total_usd"] == 0.0
    assert hdata["summary"]["payment_count"] == 0
    assert hdata["method_totals"] == []
    assert len(hdata["payments"]) == 1
    assert hdata["payments"][0]["voided"] is True
    assert hdata["payments"][0]["void_reason"] == "Error de registro"

    # Double void returns 409
    dup = concurrent_client.post(
        f"/api/suppliers/payments/{payment_id}/void",
        json={"reason": "Intentar de nuevo"},
    )
    assert dup.status_code == 409


def test_void_supplier_payment_full_to_unpaid(concurrent_client, concurrent_engine):
    sup_id, po_id, payment_id = _seed_supplier_with_po_and_payment(
        concurrent_client,
        concurrent_engine,
        po_no="PO-VOID-FULL",
        po_total=80.0,
        pay_amount=80.0,
    )
    with Session(concurrent_engine) as s:
        assert s.get(PurchaseOrder, po_id).payment_status == "PAID"

    void_res = concurrent_client.post(
        f"/api/suppliers/payments/{payment_id}/void",
        json={"reason": "Pago duplicado"},
    )
    assert void_res.status_code == 200, void_res.text

    with Session(concurrent_engine) as s:
        assert abs(s.get(Supplier, sup_id).debt_usd - 80.0) < 0.01
        po = s.get(PurchaseOrder, po_id)
        assert po.payment_status == "UNPAID"
        assert abs(po.paid_amount_usd - 0.0) < 0.01


def test_void_supplier_payment_requires_admin(concurrent_client, concurrent_engine):
    _sup_id, _po_id, payment_id = _seed_supplier_with_po_and_payment(
        concurrent_client,
        concurrent_engine,
        po_no="PO-VOID-403",
        po_total=50.0,
        pay_amount=25.0,
    )

    prev = app.dependency_overrides.get(get_current_actor)
    app.dependency_overrides[get_current_actor] = lambda: Actor(
        username="staff1", role="staff", permissions=["procurement:pay"]
    )
    try:
        res = concurrent_client.post(
            f"/api/suppliers/payments/{payment_id}/void",
            json={"reason": "Sin permiso"},
        )
        assert res.status_code == 403
    finally:
        if prev is None:
            app.dependency_overrides.pop(get_current_actor, None)
        else:
            app.dependency_overrides[get_current_actor] = prev
