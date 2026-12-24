import json
from decimal import Decimal
from sqlmodel import Session, select

from app.models import InventoryTransaction, Product, PurchaseOrder, Supplier


def _seed_and_receive(concurrent_client, engine, *, qty=10, price=10.0, iva=0.0, igtf=0.0, po_no="PO-RET-001"):
    base = qty * price
    total = base + iva + igtf
    with Session(engine) as s:
        sup = Supplier(name=f"Sup-{po_no}")
        s.add(sup)
        s.commit()
        s.refresh(sup)
        po = PurchaseOrder(
            po_no=po_no,
            supplier_id=sup.id,
            base_amount_usd=base,
            iva_amount_usd=iva,
            igtf_amount_usd=igtf,
            total_amount_usd=total,
            items_json=json.dumps([{
                "code": f"SKU-{po_no}",
                "brand": "GENERAL",
                "name": f"Part {po_no}",
                "quantity": qty,
                "unit_price": price,
            }]),
        )
        s.add(po)
        s.commit()
        s.refresh(po)
        po_id, sup_id = po.id, sup.id

    rec = concurrent_client.post(f"/api/purchase-orders/{po_id}/receive", json={})
    assert rec.status_code == 200, rec.text
    return po_id, sup_id, f"SKU-{po_no}"


def test_partial_and_full_purchase_return(concurrent_client, concurrent_engine):
    po_id, sup_id, code = _seed_and_receive(
        concurrent_client, concurrent_engine, qty=10, price=10.0, iva=10.0, po_no="PO-RET-FULL"
    )

    # Return 4 of 10 (base 40 + 10% tax = 44)
    r1 = concurrent_client.post(
        f"/api/purchase-orders/{po_id}/return",
        json={
            "items": [{"code": code, "brand": "GENERAL", "quantity": 4}],
            "reason": "Pieza dañada",
            "request_id": "ret-req-1",
        },
    )
    assert r1.status_code == 200, r1.text
    assert r1.json()["po_status"] == "PARTIALLY_RECEIVED"
    assert abs(r1.json()["returned_now_usd"] - 44.0) < 0.01
    assert abs(r1.json()["received_total_usd"] - 66.0) < 0.01

    # Idempotent replay
    r1_dup = concurrent_client.post(
        f"/api/purchase-orders/{po_id}/return",
        json={
            "items": [{"code": code, "brand": "GENERAL", "quantity": 4}],
            "reason": "Pieza dañada",
            "request_id": "ret-req-1",
        },
    )
    assert r1_dup.status_code == 200
    assert r1_dup.json() == {**r1.json(), "idempotent": True}

    with Session(concurrent_engine) as s:
        part = s.exec(select(Product).where(Product.code == code)).first()
        sup = s.get(Supplier, sup_id)
        txs = s.exec(
            select(InventoryTransaction).where(
                InventoryTransaction.part_code == code,
                InventoryTransaction.type == "PURCHASE_RETURN",
            )
        ).all()
        assert Decimal(str(part.stock)) == Decimal("6")
        assert abs(sup.debt_usd - 66.0) < 0.01
        assert len(txs) == 1
        assert Decimal(str(txs[0].quantity)) == Decimal("-4")

    # Return remaining 6 -> status reverts to PENDING, stock 0, debt 0
    r2 = concurrent_client.post(
        f"/api/purchase-orders/{po_id}/return",
        json={"items": [{"code": code, "brand": "GENERAL", "quantity": 6}]},
    )
    assert r2.status_code == 200, r2.text
    assert r2.json()["po_status"] == "PENDING"
    assert abs(r2.json()["received_total_usd"]) < 0.01


def test_return_rejects_excess_and_insufficient_stock(concurrent_client, concurrent_engine):
    po_id, _, code = _seed_and_receive(
        concurrent_client, concurrent_engine, qty=5, price=10.0, po_no="PO-RET-GUARD"
    )

    excess = concurrent_client.post(
        f"/api/purchase-orders/{po_id}/return",
        json={"items": [{"code": code, "brand": "GENERAL", "quantity": 6}]},
    )
    assert excess.status_code == 400

    # Reduce stock below return request (simulate sold units)
    with Session(concurrent_engine) as s:
        part = s.exec(select(Product).where(Product.code == code)).first()
        part.stock = Decimal("2")
        s.add(part)
        s.commit()

    short_stock = concurrent_client.post(
        f"/api/purchase-orders/{po_id}/return",
        json={"items": [{"code": code, "brand": "GENERAL", "quantity": 3}]},
    )
    assert short_stock.status_code == 409


def test_return_rejects_pending_po(concurrent_client, concurrent_engine):
    with Session(concurrent_engine) as s:
        sup = Supplier(name="Sup-Pending-Ret")
        s.add(sup)
        s.commit()
        s.refresh(sup)
        po = PurchaseOrder(
            po_no="PO-RET-PEND",
            supplier_id=sup.id,
            status="PENDING",
            items_json=json.dumps([{"code": "P-1", "brand": "GENERAL", "name": "P1", "quantity": 2, "unit_price": 5.0}]),
        )
        s.add(po)
        s.commit()
        s.refresh(po)
        po_id = po.id

    res = concurrent_client.post(
        f"/api/purchase-orders/{po_id}/return",
        json={"items": [{"code": "P-1", "brand": "GENERAL", "quantity": 1}]},
    )
    assert res.status_code == 400
