import csv
import io

from sqlmodel import Session
from app.models import InventoryTransaction
from datetime import datetime

def test_get_transactions_list(concurrent_client, concurrent_engine):
    with Session(concurrent_engine) as session:
        tx1 = InventoryTransaction(type="IN", part_code="A1", part_name="Item A", quantity=10, unit_price=5.0, total_amount=50.0, customer_or_supplier="S1", timestamp=datetime.now())
        tx2 = InventoryTransaction(type="OUT", part_code="A1", part_name="Item A", quantity=2, unit_price=5.0, total_amount=10.0, customer_or_supplier="C1", timestamp=datetime.now())
        tx3 = InventoryTransaction(type="PURCHASE_RECEIVE", part_code="B1", part_name="Item B", quantity=4, unit_price=5.0, total_amount=20.0, customer_or_supplier="S2", operator="receiver", timestamp=datetime.now())
        session.add(tx1)
        session.add(tx2)
        session.add(tx3)
        session.commit()

    # 1. 全量查询
    res = concurrent_client.get("/api/transactions")
    assert res.status_code == 200
    data = res.json()
    assert data["total"] == 3
    assert len(data["items"]) == 3
    
    # 汇总校验：两种收货类型均计入入库
    assert data["summary"]["in_total"] == 70.0
    assert data["summary"]["out_total"] == 10.0

    # 2. 过滤 OUT 与 IN
    res = concurrent_client.get("/api/transactions?tx_type=OUT")
    assert res.status_code == 200
    data = res.json()
    assert data["total"] == 1
    assert data["items"][0]["customer_or_supplier"] == "C1"

    res = concurrent_client.get("/api/transactions?tx_type=IN")
    assert res.status_code == 200
    data = res.json()
    assert data["total"] == 2
    assert {item["type"] for item in data["items"]} == {"IN", "PURCHASE_RECEIVE"}

    # 3. 智能搜索 (按 编码 "A-1" 匹配 "A1")
    res = concurrent_client.get("/api/transactions?q=A-1")
    assert res.status_code == 200
    data = res.json()
    assert data["total"] == 2


def test_export_transactions_filters_type_and_includes_operator(
    concurrent_client, concurrent_engine
):
    with Session(concurrent_engine) as session:
        session.add_all(
            [
                InventoryTransaction(
                    type="PURCHASE_RECEIVE",
                    part_code="IN-1",
                    part_name="Received item",
                    quantity=3,
                    unit_price=4.0,
                    total_amount=12.0,
                    customer_or_supplier="Supplier",
                    operator="warehouse_user",
                    timestamp=datetime.now(),
                ),
                InventoryTransaction(
                    type="OUT",
                    part_code="OUT-1",
                    part_name="Sold item",
                    quantity=1,
                    unit_price=8.0,
                    total_amount=8.0,
                    customer_or_supplier="Customer",
                    operator="cashier_user",
                    timestamp=datetime.now(),
                ),
            ]
        )
        session.commit()

    response = concurrent_client.get("/api/export/transactions?tx_type=IN&lang=en")
    assert response.status_code == 200
    rows = list(csv.reader(io.StringIO(response.text.lstrip("\ufeff"))))
    assert rows[0][-1] == "Operator"
    assert "Operation" not in rows[0]
    assert len(rows) == 2
    assert rows[1][2] == "IN-1"
    assert float(rows[1][4]) == 3.0
    assert rows[1][-1] == "warehouse_user"

    response = concurrent_client.get("/api/export/transactions?tx_type=OUT&lang=en")
    assert response.status_code == 200
    rows = list(csv.reader(io.StringIO(response.text.lstrip("\ufeff"))))
    assert "Operation" not in rows[0]
    assert len(rows) == 2
    assert rows[1][2] == "OUT-1"
    assert float(rows[1][4]) == 1.0

    response = concurrent_client.get("/api/export/transactions?kind=in&lang=en")
    assert response.status_code == 200
    rows = list(csv.reader(io.StringIO(response.text.lstrip("\ufeff"))))
    assert "Operation" not in rows[0]
    assert len(rows) == 2
    assert rows[1][2] == "IN-1"
    assert float(rows[1][4]) == 3.0


def test_export_transactions_uses_venezuela_day_and_local_timestamp(
    concurrent_client, concurrent_engine
):
    with Session(concurrent_engine) as session:
        session.add(
            InventoryTransaction(
                type="IN",
                part_code="TZ-1",
                part_name="Zona horaria",
                quantity=1,
                unit_price=1.0,
                total_amount=1.0,
                customer_or_supplier="Proveedor",
                timestamp=datetime(2026, 11, 2, 2, 0, 0),  # 2026-11-01 22:00 Caracas
            )
        )
        session.commit()

    res = concurrent_client.get(
        "/api/export/transactions",
        params={
            "start_date": "2026-11-01",
            "end_date": "2026-11-01",
            "format": "csv",
            "lang": "en",
        },
    )
    assert res.status_code == 200, res.text
    rows = list(csv.reader(io.StringIO(res.text.lstrip("\ufeff"))))
    assert len(rows) >= 2
    assert rows[1][1] == "2026-11-01 22:00"
