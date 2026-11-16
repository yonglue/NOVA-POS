"""商品删除：有历史流水必须归档，无历史才允许物理删除。"""
from fastapi.testclient import TestClient
from sqlmodel import Session, select

from app.models import InventoryTransaction, Product


def test_delete_part_with_history_archives(client: TestClient, session: Session):
    part = Product(oem="SOFT-DEL-1", name="有流水商品", brand="GENERAL", stock=5)
    session.add(part)
    session.commit()
    session.refresh(part)
    session.add(
        InventoryTransaction(
            part_id=part.id,
            part_oem=part.oem,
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
    part = Product(oem="SOFT-DEL-2", name="无流水商品", brand="GENERAL", stock=1)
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
