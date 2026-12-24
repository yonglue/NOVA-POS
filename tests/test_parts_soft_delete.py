"""商品删除：有库存先归零；有历史归档；无历史才允许物理删除。"""
from fastapi.testclient import TestClient
from sqlmodel import Session, select

from app.models import InventoryTransaction, Product


def test_delete_part_with_stock_is_rejected(client: TestClient, session: Session):
    """货还在仓库时不能删，否则库存凭空消失、没有出库流水。"""
    part = Product(code="SOFT-DEL-STOCK", name="有库存商品", brand="GENERAL", stock=3)
    session.add(part)
    session.commit()
    session.refresh(part)
    part_id = part.id

    res = client.delete(f"/api/parts/{part_id}")
    assert res.status_code == 400, res.text
    assert "stock" in res.json()["detail"].lower()

    session.expire_all()
    kept = session.get(Product, part_id)
    assert kept is not None
    # 也没有被偷偷归档
    assert kept.is_active is True


def test_delete_part_with_history_archives(client: TestClient, session: Session):
    part = Product(code="SOFT-DEL-1", name="有流水商品", brand="GENERAL", stock=0)
    session.add(part)
    session.commit()
    session.refresh(part)
    session.add(
        InventoryTransaction(
            part_id=part.id,
            part_code=part.code,
            part_name=part.name,
            type="IN",
            quantity=1,
            unit_price=1.0,
            total_amount=1.0,
            customer_or_supplier="test",
        )
    )
    session.commit()
    part_id = part.id

    res = client.delete(f"/api/parts/{part_id}")
    assert res.status_code == 200, res.text
    body = res.json()
    assert body["status"] == "archived"
    assert "归档" in body["message"]

    session.expire_all()
    archived = session.get(Product, part_id)
    assert archived is not None
    assert archived.is_active is False
    # 默认列表和搜索都不应再出现
    assert all(p["id"] != part_id for p in client.get("/api/parts").json())
    assert all(
        p["id"] != part_id
        for p in client.get("/api/parts/search", params={"q": "SOFT-DEL-1"}).json()
    )
    # 历史流水仍在
    assert session.exec(
        select(InventoryTransaction).where(
            InventoryTransaction.part_id == part_id
        )
    ).first() is not None


def test_delete_part_without_history_physically_deletes(
    client: TestClient, session: Session
):
    part = Product(code="SOFT-DEL-2", name="无流水商品", brand="GENERAL", stock=0)
    session.add(part)
    session.commit()
    session.refresh(part)
    part_id = part.id

    res = client.delete(f"/api/parts/{part_id}")
    assert res.status_code == 200, res.text
    body = res.json()
    assert body["status"] == "deleted"
    assert "彻底删除" in body["message"]

    session.expire_all()
    assert session.get(Product, part_id) is None


def test_archived_product_excluded_from_inventory_value(
    client: TestClient, session: Session
):
    """归档商品（历史数据里可能还带 stock）不能再计入任何库存汇总。"""
    archived = Product(
        code="ARCH-STAT-1",
        name="归档商品",
        brand="GENERAL",
        stock=10,
        cost_price=5.0,
        price=8.0,
        is_active=False,
    )
    session.add(archived)
    session.commit()

    stats = client.get("/api/dashboard/stats").json()
    assert stats["totalAssetUSD"] == 0.0
    assert stats["total_retail_usd"] == 0.0
    assert stats["total_skus"] == 0

    paginated = client.get("/api/parts/paginated").json()
    assert paginated["total"] == 0
    assert paginated["stats"]["total_skus"] == 0
    assert paginated["stats"]["total_value"] == 0.0


def test_archived_list_and_restore(client: TestClient, session: Session):
    """归档商品不再混在主列表，但能在“已归档”里找到并恢复。"""
    archived = Product(
        code="ARCH-RESTORE-1",
        name="可恢复商品",
        brand="GENERAL",
        stock=0,
        cost_price=3.0,
        price=9.0,
        is_active=False,
    )
    session.add(archived)
    session.commit()
    session.refresh(archived)

    rows = client.get("/api/parts/archived").json()
    assert any(row["id"] == archived.id for row in rows)
    assert all(row["id"] != archived.id for row in client.get("/api/parts").json())

    res = client.post(f"/api/parts/{archived.id}/restore")
    assert res.status_code == 200, res.text
    assert res.json()["status"] == "restored"

    session.expire_all()
    restored = session.get(Product, archived.id)
    assert restored is not None
    assert restored.is_active is True
    assert all(row["id"] != archived.id for row in client.get("/api/parts/archived").json())
    assert any(row["id"] == archived.id for row in client.get("/api/parts").json())

    # 再恢复一次是幂等的，不报错也不重复写
    again = client.post(f"/api/parts/{archived.id}/restore")
    assert again.status_code == 200, again.text
    assert again.json()["status"] == "active"
