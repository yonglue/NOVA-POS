from sqlmodel import Session
from app.models import InventoryTransaction
from datetime import datetime

def test_get_transactions_list(concurrent_client, concurrent_engine):
    with Session(concurrent_engine) as session:
        tx1 = InventoryTransaction(type="IN", part_oem="A1", part_name="Item A", quantity=10, unit_price=5.0, total_amount=50.0, customer_or_supplier="S1", timestamp=datetime.now())
        tx2 = InventoryTransaction(type="OUT", part_oem="A1", part_name="Item A", quantity=2, unit_price=5.0, total_amount=10.0, customer_or_supplier="C1", timestamp=datetime.now())
        session.add(tx1)
        session.add(tx2)
        session.commit()

    # 1. 全量查询
    res = concurrent_client.get("/api/transactions")
    assert res.status_code == 200
    data = res.json()
    assert data["total"] == 2
    assert len(data["items"]) == 2
    
    # 汇总校验：总入 50，总出 10
    assert data["summary"]["in_total"] == 50.0
    assert data["summary"]["out_total"] == 10.0

    # 2. 过滤 OUT
    res = concurrent_client.get("/api/transactions?tx_type=OUT")
    assert res.status_code == 200
    data = res.json()
    assert data["total"] == 1
    assert data["items"][0]["customer_or_supplier"] == "C1"

    # 3. 智能搜索 (按 OEM "A-1" 匹配 "A1")
    res = concurrent_client.get("/api/transactions?q=A-1")
    assert res.status_code == 200
    data = res.json()
    assert data["total"] == 2
