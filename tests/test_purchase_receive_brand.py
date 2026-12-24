"""收货时 编码 品牌歧义的回归测试。

背景：purchase_receive.process_part_receive 原本在 (code, brand) 匹配不到时
静默新建商品，导致同一 编码 的库存分散到多条记录（与 parts._ensure_unique_code_brand
和 pos.resolve_part 的语义不一致）。此文件锁定修复后的行为。
"""
import json
from sqlmodel import Session, select
from app.models import Supplier, PurchaseOrder, Product


def test_receive_po_brand_mismatch_rejected(concurrent_client, concurrent_engine):
    """同一 编码 已存在其他品牌 → 收货 400，不新建商品，原库存不变。"""
    with Session(concurrent_engine) as s:
        sup = Supplier(name="Brand Conflict Supplier")
        s.add(sup); s.commit(); s.refresh(sup)

        part = Product(code="PO-BRAND-1", name="Original", brand="TEST",
                        stock=10, cost_price=5.0, price=15.0)
        s.add(part); s.commit(); s.refresh(part)
        pid = part.id

        items = [{"code": "PO-BRAND-1", "brand": "GENERAL", "name": "Conflict",
                  "quantity": 100, "unit_price": 5.0}]
        po = PurchaseOrder(po_no="PO-BRAND-CONFLICT", supplier_id=sup.id,
                           items_json=json.dumps(items))
        s.add(po); s.commit(); s.refresh(po)
        po_id = po.id

    res = concurrent_client.post(f"/api/purchase-orders/{po_id}/receive")
    assert res.status_code == 400, res.text
    assert "PO-BRAND-1" in res.text, "错误消息应包含冲突的 编码"

    with Session(concurrent_engine) as s:
        all_parts = s.exec(select(Product).where(Product.code == "PO-BRAND-1")).all()
        assert len(all_parts) == 1, f"不应新建商品，实际 {len(all_parts)} 条"
        assert all_parts[0].id == pid
        assert all_parts[0].stock == 10, "原商品库存不应改变"
        po_db = s.get(PurchaseOrder, po_id)
        assert po_db.status != "RECEIVED"


def test_receive_po_brand_match_ok(concurrent_client, concurrent_engine):
    """同一 编码 品牌匹配 → 正常入库，且 received_at 被写入。"""
    with Session(concurrent_engine) as s:
        sup = Supplier(name="Brand Match Supplier")
        s.add(sup); s.commit(); s.refresh(sup)

        part = Product(code="PO-BRAND-2", name="Match", brand="TEST",
                        stock=10, cost_price=5.0, price=15.0)
        s.add(part); s.commit(); s.refresh(part)
        pid = part.id

        items = [{"code": "PO-BRAND-2", "brand": "TEST", "name": "Match",
                  "quantity": 10, "unit_price": 10.0}]
        po = PurchaseOrder(po_no="PO-BRAND-OK", supplier_id=sup.id,
                           items_json=json.dumps(items))
        s.add(po); s.commit(); s.refresh(po)
        po_id = po.id

    res = concurrent_client.post(f"/api/purchase-orders/{po_id}/receive", json={"confirm_price_anomaly": True})
    assert res.status_code == 200, res.text

    with Session(concurrent_engine) as s:
        p = s.get(Product, pid)
        assert p.stock == 20
        assert abs(p.cost_price - 7.5) < 0.001   # (10*5 + 10*10)/20
        po_db = s.get(PurchaseOrder, po_id)
        assert po_db.status == "RECEIVED"
        assert po_db.received_at is not None, "received_at 应被写入"


def test_receive_po_ledger_balance_matches_stock(concurrent_client, concurrent_engine):
    """收货后流水 balance_after 必须等于商品当前 stock（计划书第二层恒等式）。

    覆盖两条分支：
    - if 分支（复用已有商品）：曾因 synchronize_session=False 导致 balance_after=0
    - else 分支（新建商品）：验证是否同样正确
    """
    from app.models import InventoryTransaction

    # --- if 分支：已有商品，库存 10，进 100 ---
    with Session(concurrent_engine) as s:
        sup = Supplier(name="Ledger Sup A")
        s.add(sup); s.commit(); s.refresh(sup)
        part = Product(code="LEDGER-IF", name="IfBranch", brand="GENERAL",
                        stock=10, cost_price=5.0, price=15.0)
        s.add(part); s.commit(); s.refresh(part)
        pid = part.id
        items = [{"code": "LEDGER-IF", "brand": "GENERAL", "name": "IfBranch",
                  "quantity": 100, "unit_price": 5.0}]
        po = PurchaseOrder(po_no="PO-LEDGER-IF", supplier_id=sup.id,
                           items_json=json.dumps(items))
        s.add(po); s.commit(); s.refresh(po); po_id = po.id

    res = concurrent_client.post(f"/api/purchase-orders/{po_id}/receive", json={"confirm_price_anomaly": True})
    assert res.status_code == 200, res.text
    with Session(concurrent_engine) as s:
        p = s.get(Product, pid)
        tx = s.exec(select(InventoryTransaction)
                    .where(InventoryTransaction.part_id == pid)
                    .order_by(InventoryTransaction.id.desc())).first()
        assert p.stock == 110
        assert tx.balance_after == 110, \
            f"if 分支 balance_after={tx.balance_after} 与 stock={p.stock} 不一致"

    # --- else 分支：全新商品 ---
    with Session(concurrent_engine) as s:
        sup = Supplier(name="Ledger Sup B")
        s.add(sup); s.commit(); s.refresh(sup)
        items = [{"code": "LEDGER-ELSE", "brand": "GENERAL", "name": "ElseBranch",
                  "quantity": 50, "unit_price": 4.0}]
        po = PurchaseOrder(po_no="PO-LEDGER-ELSE", supplier_id=sup.id,
                           items_json=json.dumps(items))
        s.add(po); s.commit(); s.refresh(po); po_id = po.id

    res = concurrent_client.post(f"/api/purchase-orders/{po_id}/receive", json={"confirm_price_anomaly": True})
    assert res.status_code == 200, res.text
    with Session(concurrent_engine) as s:
        p = s.exec(select(Product).where(Product.code == "LEDGER-ELSE")).first()
        assert p is not None and p.stock == 50
        tx = s.exec(select(InventoryTransaction)
                    .where(InventoryTransaction.part_id == p.id)
                    .order_by(InventoryTransaction.id.desc())).first()
        assert tx is not None, "else 分支必须写流水且 part_id 关联到新商品"
        assert tx.balance_after == 50, \
            f"else 分支 balance_after={tx.balance_after} 与 stock={p.stock} 不一致"
