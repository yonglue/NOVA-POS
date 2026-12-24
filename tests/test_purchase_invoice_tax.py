"""采购 IVA 不可抵扣：计入库存成本与供应商应付。"""

from sqlmodel import Session, select

from app.models import InventoryTransaction, Product, PurchaseOrder, Supplier


def _create_po(client, *, po_no, qty=10, unit_price=10.0, iva=16.0, igtf=0.0):
    res = client.post(
        "/api/purchase-orders",
        json={
            "supplier_name": f"Proveedor IVA {po_no}",
            "po_no": po_no,
            "supplier_invoice_no": f"FAC-{po_no}",
            "iva_amount_usd": iva,
            "igtf_amount_usd": igtf,
            "items": [
                {
                    "code": po_no,
                    "brand": "GENERAL",
                    "name": f"Parte {po_no}",
                    "quantity": qty,
                    "unit_price": unit_price,
                }
            ],
        },
    )
    assert res.status_code == 200, res.text
    return res.json()["po_id"]


def test_purchase_iva_is_capitalized_and_payable(concurrent_client, concurrent_engine):
    po_id = _create_po(concurrent_client, po_no="IVA-PO-1", qty=10, unit_price=10.0, iva=16.0)

    with Session(concurrent_engine) as session:
        po = session.get(PurchaseOrder, po_id)
        assert po.base_amount_usd == 100.0
        assert po.iva_amount_usd == 16.0
        assert po.total_amount_usd == 116.0
        supplier = session.get(Supplier, po.supplier_id)

    res = concurrent_client.post(
        f"/api/purchase-orders/{po_id}/receive",
        json={"confirm_price_anomaly": True},
    )
    assert res.status_code == 200, res.text

    with Session(concurrent_engine) as session:
        po = session.get(PurchaseOrder, po_id)
        supplier = session.get(Supplier, po.supplier_id)
        part = session.exec(select(Product).where(Product.code == "IVA-PO-1")).first()
        tx = session.exec(
            select(InventoryTransaction).where(InventoryTransaction.part_id == part.id)
        ).first()
        assert po.received_amount_usd == 116.0
        assert supplier.debt_usd == 116.0
        # 不可抵扣 IVA 进入成本：10.00 底价 + 16% = 11.60
        assert abs(part.cost_price - 11.6) < 0.001
        assert abs(tx.unit_price - 11.6) < 0.001
        assert abs(tx.total_amount - 116.0) < 0.001


def test_purchase_igtf_is_capitalized_and_payable(concurrent_client, concurrent_engine):
    po_id = _create_po(
        concurrent_client, po_no="IGTF-PO-1", qty=10, unit_price=10.0, iva=16.0, igtf=4.0
    )

    with Session(concurrent_engine) as session:
        po = session.get(PurchaseOrder, po_id)
        assert po.base_amount_usd == 100.0
        assert po.iva_amount_usd == 16.0
        assert po.igtf_amount_usd == 4.0
        assert po.total_amount_usd == 120.0

    res = concurrent_client.post(
        f"/api/purchase-orders/{po_id}/receive",
        json={"confirm_price_anomaly": True},
    )
    assert res.status_code == 200, res.text

    with Session(concurrent_engine) as session:
        po = session.get(PurchaseOrder, po_id)
        supplier = session.get(Supplier, po.supplier_id)
        part = session.exec(select(Product).where(Product.code == "IGTF-PO-1")).first()
        tx = session.exec(
            select(InventoryTransaction).where(InventoryTransaction.part_id == part.id)
        ).first()
        assert po.igtf_amount_usd == 4.0
        assert po.received_amount_usd == 120.0
        assert supplier.debt_usd == 120.0
        # 不可抵扣 IVA/IGTF 进入成本：10.00 × (1 + 16% + 4%) = 12.00
        assert abs(part.cost_price - 12.0) < 0.001
        assert abs(tx.unit_price - 12.0) < 0.001
        assert abs(tx.total_amount - 120.0) < 0.001


def test_purchase_iva_allocated_on_partial_receive(concurrent_client, concurrent_engine):
    po_id = _create_po(concurrent_client, po_no="IVA-PO-2", qty=10, unit_price=10.0, iva=16.0)

    res = concurrent_client.post(
        f"/api/purchase-orders/{po_id}/receive",
        json={
            "confirm_price_anomaly": True,
            "items": [{"code": "IVA-PO-2", "brand": "GENERAL", "quantity": 4}],
        },
    )
    assert res.status_code == 200, res.text
    assert abs(res.json()["received_total_usd"] - 46.4) < 0.01

    with Session(concurrent_engine) as session:
        po = session.get(PurchaseOrder, po_id)
        supplier = session.get(Supplier, po.supplier_id)
        assert abs(po.received_amount_usd - 46.4) < 0.01
        assert abs(supplier.debt_usd - 46.4) < 0.01

    res = concurrent_client.post(
        f"/api/purchase-orders/{po_id}/receive",
        json={"confirm_price_anomaly": True},
    )
    assert res.status_code == 200, res.text
    with Session(concurrent_engine) as session:
        po = session.get(PurchaseOrder, po_id)
        supplier = session.get(Supplier, po.supplier_id)
        assert abs(po.received_amount_usd - 116.0) < 0.01
        assert abs(supplier.debt_usd - 116.0) < 0.01


def test_supplier_rif_roundtrip(concurrent_client):
    res = concurrent_client.post(
        "/api/suppliers",
        json={"name": "Proveedor RIF", "rif_or_cedula": "J-12345678-9"},
    )
    assert res.status_code == 200, res.text
    supplier = res.json()
    assert supplier["rif_or_cedula"] == "J-12345678-9"

    res = concurrent_client.put(
        "/api/suppliers/%s" % supplier["id"],
        json={"name": "Proveedor RIF", "rif_or_cedula": "J-98765432-1"},
    )
    assert res.status_code == 200, res.text
    assert res.json()["rif_or_cedula"] == "J-98765432-1"
