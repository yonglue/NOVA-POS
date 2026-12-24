import json
from sqlmodel import Session, select
from app.models import Supplier, PurchaseOrder, Product, InventoryTransaction

def test_receive_po_existing_part(concurrent_client, concurrent_engine):
    """测试已有商品的采购收货：库存增加 + 加权平均成本重算"""
    with Session(concurrent_engine) as s:
        sup = Supplier(name="Test Supplier")
        s.add(sup)
        s.commit(); s.refresh(sup)

        # 原库存 10，原成本 5.0
        part = Product(code="PO-001", name="Test Part", brand="GENERAL", stock=10, cost_price=5.0, price=15.0)
        s.add(part)
        s.commit()

        # 新进货 10 个，单价 10.0
        items = [{"code": "PO-001", "brand": "GENERAL", "name": "Test Part", "quantity": 10, "unit_price": 10.0}]
        po = PurchaseOrder(po_no="PO-TEST-1", supplier_id=sup.id, items_json=json.dumps(items))
        s.add(po)
        s.commit(); s.refresh(po)
        po_id = po.id
        sup_id = sup.id

    res = concurrent_client.post(f"/api/purchase-orders/{po_id}/receive", json={"confirm_price_anomaly": True})
    assert res.status_code == 200, res.text

    with Session(concurrent_engine) as s:
        p = s.exec(select(Product).where(Product.code == "PO-001")).first()
        assert p.stock == 20
        # 加权平均成本: (10*5 + 10*10) / 20 = 7.5
        assert abs(p.cost_price - 7.5) < 0.001

        # 供应商欠款应为 10 * 10 = 100
        sup_db = s.get(Supplier, sup_id)
        assert abs(sup_db.debt_usd - 100.0) < 0.01

        # PO 状态应更新
        po_db = s.get(PurchaseOrder, po_id)
        assert po_db.status == "RECEIVED"
        assert po_db.payment_status == "UNPAID"

        # 流水应记录
        tx = s.exec(select(InventoryTransaction).where(InventoryTransaction.part_id == p.id)).first()
        assert tx is not None
        assert tx.type == "PURCHASE_RECEIVE"
        assert tx.quantity == 10
        assert tx.operator == "test_bot"

    response = concurrent_client.get("/api/transactions?tx_type=IN")
    assert response.status_code == 200, response.text
    assert any(
        item["type"] == "PURCHASE_RECEIVE"
        and item["part_code"] == "PO-001"
        and item["operator"] == "test_bot"
        for item in response.json()["items"]
    )


def test_receive_po_new_part(concurrent_client, concurrent_engine):
    """测试新商品的采购收货：建档 + 售价置 0"""
    with Session(concurrent_engine) as s:
        sup = Supplier(name="New Part Supplier")
        s.add(sup)
        s.commit(); s.refresh(sup)

        items = [{"code": "PO-NEW", "brand": "GENERAL", "name": "Brand New Part", "quantity": 5, "unit_price": 20.0}]
        po = PurchaseOrder(po_no="PO-TEST-2", supplier_id=sup.id, items_json=json.dumps(items))
        s.add(po)
        s.commit(); s.refresh(po)
        po_id = po.id

    res = concurrent_client.post(f"/api/purchase-orders/{po_id}/receive", json={"confirm_price_anomaly": True})
    assert res.status_code == 200, res.text

    with Session(concurrent_engine) as s:
        p = s.exec(select(Product).where(Product.code == "PO-NEW")).first()
        assert p is not None
        assert p.stock == 5
        assert abs(p.cost_price - 20.0) < 0.01
        assert p.price == 0.0  # 新商品售价为 0，等待定价
        assert p.internal_code and p.internal_code.isdigit()


def test_receive_po_already_received(concurrent_client, concurrent_engine):
    """测试重复收货拦截"""
    with Session(concurrent_engine) as s:
        sup = Supplier(name="Dup Supplier")
        s.add(sup)
        s.commit(); s.refresh(sup)

        po = PurchaseOrder(po_no="PO-TEST-3", supplier_id=sup.id, items_json="[]", status="RECEIVED")
        s.add(po)
        s.commit(); s.refresh(po)
        po_id = po.id

    res = concurrent_client.post(f"/api/purchase-orders/{po_id}/receive")
    assert res.status_code == 400
