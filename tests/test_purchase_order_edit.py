import json
from sqlmodel import Session

from app.models import PurchaseOrder, Supplier


def _seed_pending_po(engine, po_no="PO-EDIT-001", status="PENDING", bcv_rate=52.5):
    with Session(engine) as s:
        sup = Supplier(name=f"Sup-{po_no}", payment_terms=15)
        s.add(sup)
        s.commit()
        s.refresh(sup)
        items = [
            {
                "code": "EDIT-001",
                "brand": "GENERAL",
                "name": "Original Part",
                "quantity": 5,
                "unit_price": 10.0,
            }
        ]
        po = PurchaseOrder(
            po_no=po_no,
            supplier_id=sup.id,
            status=status,
            base_amount_usd=50.0,
            total_amount_usd=50.0,
            payment_terms_days=15,
            bcv_rate=bcv_rate,
            items_json=json.dumps(items),
        )
        s.add(po)
        s.commit()
        s.refresh(po)
        return po.id, sup.id, sup.name


def test_update_pending_po_recalculates_totals_and_preserves_bcv(concurrent_client, concurrent_engine):
    po_id, _, _ = _seed_pending_po(concurrent_engine, "PO-EDIT-HAPPY", bcv_rate=54.2)

    with Session(concurrent_engine) as s:
        sup2 = Supplier(name="Sup-Updated", payment_terms=45)
        s.add(sup2)
        s.commit()
        s.refresh(sup2)
        sup2_id = sup2.id

    res = concurrent_client.put(
        f"/api/purchase-orders/{po_id}",
        json={
            "supplier_name": "Sup-Updated",
            "po_no": "PO-EDIT-HAPPY-REV",
            "expected_date": "2027-01-15",
            "supplier_invoice_no": "FAC-9988",
            "iva_amount_usd": 12.0,
            "igtf_amount_usd": 3.0,
            "notes": "Cantidad ajustada",
            "items": [
                {
                    "code": "EDIT-001",
                    "brand": "DENSO",
                    "name": "Updated Part A",
                    "quantity": 4,
                    "unit_price": 15.5,
                },
                {
                    "code": "EDIT-002",
                    "brand": "GENERAL",
                    "name": "Added Part B",
                    "quantity": 2,
                    "unit_price": 6.5,
                },
            ],
        },
    )
    assert res.status_code == 200, res.text
    body = res.json()
    assert body["po_id"] == po_id
    assert body["po_no"] == "PO-EDIT-HAPPY-REV"

    with Session(concurrent_engine) as s:
        po = s.get(PurchaseOrder, po_id)
        assert po.supplier_id == sup2_id
        assert po.payment_terms_days == 45
        assert po.base_amount_usd == 75.0  # 4*15.5 + 2*6.5 = 62 + 13
        assert po.iva_amount_usd == 12.0
        assert po.igtf_amount_usd == 3.0
        assert po.total_amount_usd == 90.0
        assert po.supplier_invoice_no == "FAC-9988"
        assert po.notes == "Cantidad ajustada"
        assert str(po.expected_date) == "2027-01-15"
        assert po.bcv_rate == 54.2  # snapshot preserved
        saved_items = json.loads(po.items_json)
        assert len(saved_items) == 2


def test_update_po_rejects_duplicate_items(concurrent_client, concurrent_engine):
    po_id, _, sup_name = _seed_pending_po(concurrent_engine, "PO-EDIT-DUP")
    res = concurrent_client.put(
        f"/api/purchase-orders/{po_id}",
        json={
            "supplier_name": sup_name,
            "items": [
                {"code": "DUP-1", "brand": "GEN", "name": "A", "quantity": 1, "unit_price": 5.0},
                {"code": "dup-1", "brand": "gen", "name": "B", "quantity": 2, "unit_price": 5.0},
            ],
        },
    )
    assert res.status_code == 400
    assert res.json()["detail"]["code"] == "PO_DUPLICATE_ITEM"


def test_update_po_rejects_non_pending_status(concurrent_client, concurrent_engine):
    for status in ("CANCELLED", "PARTIALLY_RECEIVED", "RECEIVED"):
        po_id, _, sup_name = _seed_pending_po(concurrent_engine, f"PO-EDIT-{status}", status=status)
        res = concurrent_client.put(
            f"/api/purchase-orders/{po_id}",
            json={
                "supplier_name": sup_name,
                "items": [
                    {"code": "X-1", "brand": "GENERAL", "name": "X", "quantity": 1, "unit_price": 1.0}
                ],
            },
        )
        assert res.status_code == 400, f"expected 400 for status {status}, got {res.status_code}"


def test_update_po_rejects_duplicate_po_no_and_404(concurrent_client, concurrent_engine):
    _seed_pending_po(concurrent_engine, "PO-EDIT-TAKEN")
    po_id, _, sup_name = _seed_pending_po(concurrent_engine, "PO-EDIT-MINE")

    dup = concurrent_client.put(
        f"/api/purchase-orders/{po_id}",
        json={
            "supplier_name": sup_name,
            "po_no": "PO-EDIT-TAKEN",
            "items": [
                {"code": "Y-1", "brand": "GENERAL", "name": "Y", "quantity": 1, "unit_price": 2.0}
            ],
        },
    )
    assert dup.status_code == 400

    missing = concurrent_client.put(
        "/api/purchase-orders/999999",
        json={
            "supplier_name": sup_name,
            "items": [
                {"code": "Y-1", "brand": "GENERAL", "name": "Y", "quantity": 1, "unit_price": 2.0}
            ],
        },
    )
    assert missing.status_code == 404
