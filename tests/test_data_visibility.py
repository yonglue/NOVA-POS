"""字段级权限回归：匿名 401、成本/利润裁剪、成本写入保护。"""

import json
from datetime import datetime

from fastapi.testclient import TestClient
from sqlmodel import Session

from app.deps import Actor, get_current_actor
from app.main import app
from app.models import Order, OrderItem, Product, PurchaseOrder, Supplier, _VENEZUELA_TZ


def _act_as(actor: Actor) -> None:
    app.dependency_overrides[get_current_actor] = lambda: actor


def test_financial_endpoints_require_login(real_auth_client: TestClient):
    for path in (
        "/api/dashboard/stats",
        "/api/financial/analytics",
        "/api/sales/overview",
        "/api/reports/dashboard-summary",
        "/api/reports/trend-7days",
    ):
        response = real_auth_client.get(path)
        assert response.status_code == 401, path


def test_dashboard_staff_has_no_profit_or_inventory_cost(
    client: TestClient, session: Session
):
    session.add(Product(code="VIS-1", name="Vis", stock=10, cost_price=5, price=10))
    session.add(
        Order(
            order_no="VIS-ORDER",
            client_name="C",
            operator="u",
            payment_method="Cash_USD",
            total_usd=20,
            total_bs=200,
            bcv_rate=10,
            base_amount_usd=20,
            status="COMPLETED",
            payment_status="PAID",
            created_at=datetime.now(_VENEZUELA_TZ).replace(tzinfo=None),
        )
    )
    session.commit()

    _act_as(Actor(username="staff", role="staff", permissions=["pos:access", "parts:view"]))
    response = client.get("/api/dashboard/stats")
    assert response.status_code == 200
    data = response.json()
    assert "todayProfitUSD" not in data
    assert "total_inventory_usd" not in data
    assert "totalAssetUSD" not in data
    # 没有 financial:view 时连营业额都不下发，而不是返回 0 假装有数据。
    assert "todaySalesUSD" not in data
    assert "todayCollectedUSD" not in data
    assert data["todayOrderCount"] == 1


def test_supplier_debt_masked_for_warehouse(client: TestClient, session: Session):
    session.add(Supplier(name="Proveedor Visible", debt_usd=120.5, credit_limit=500))
    session.commit()

    _act_as(Actor(username="warehouse", role="warehouse", permissions=["procurement:view"]))
    response = client.get("/api/suppliers")
    assert response.status_code == 200
    row = response.json()[0]
    assert "debt_usd" not in row
    assert "credit_limit" not in row
    assert client.get("/api/suppliers/aging-report").status_code == 403
    report = client.get("/api/reports/center/suppliers")
    assert report.status_code == 200
    assert all(col.get("key") != "debt_usd" for col in report.json()["columns"])
    assert all("debt_usd" not in item for item in report.json().get("rows", []))

    _act_as(
        Actor(
            username="manager",
            role="manager",
            permissions=["procurement:view", "financial:view"],
        )
    )
    response = client.get("/api/suppliers")
    assert response.status_code == 200
    row = response.json()[0]
    assert row["debt_usd"] == 120.5
    assert client.get("/api/suppliers/aging-report").status_code == 200


def test_dashboard_manager_keeps_profit_and_cost(client: TestClient, session: Session):
    session.add(Product(code="VIS-2", name="Vis2", stock=10, cost_price=5, price=10))
    session.commit()

    _act_as(
        Actor(
            username="manager",
            role="manager",
            permissions=["financial:view", "data:cost_view", "data:profit_view"],
        )
    )
    response = client.get("/api/dashboard/stats")
    assert response.status_code == 200
    data = response.json()
    assert data["todayProfitUSD"] == 0.0
    assert data["totalAssetUSD"] == 50.0


def test_parts_cost_masked_for_staff(client: TestClient, session: Session):
    session.add(Product(code="VIS-3", name="Vis3", stock=10, cost_price=5, price=10))
    session.commit()

    _act_as(Actor(username="staff", role="staff", permissions=["parts:view"]))
    response = client.get("/api/parts")
    assert response.status_code == 200
    item = response.json()[0]
    assert "cost_price" not in item
    assert "profit_usd" not in item

    _act_as(
        Actor(
            username="manager",
            role="manager",
            permissions=["parts:view", "data:cost_view", "data:profit_view"],
        )
    )
    item = client.get("/api/parts").json()[0]
    assert item["cost_price"] == 5.0
    assert item["profit_usd"] == 5.0


def test_pos_order_items_cost_masked_for_cashier(client: TestClient, session: Session):
    order = Order(
        order_no="VIS-POS",
        client_name="C",
        operator="u",
        payment_method="Cash_USD",
        total_usd=20,
        total_bs=200,
        bcv_rate=10,
        base_amount_usd=20,
        status="COMPLETED",
        payment_status="PAID",
        created_at=datetime.now(_VENEZUELA_TZ).replace(tzinfo=None),
    )
    session.add(order)
    session.flush()
    session.add(
        OrderItem(
            order_id=order.id,
            code="VIS-4",
            name="Vis4",
            quantity=2,
            price_usd=10,
            subtotal_usd=20,
            cost_price_usd=5,
        )
    )
    session.commit()

    _act_as(Actor(username="u", role="cashier", permissions=["pos:access"]))
    response = client.get("/api/pos/orders")
    assert response.status_code == 200
    item = response.json()[0]["items"][0]
    assert "cost_price" not in item

    _act_as(
        Actor(
            username="manager",
            role="manager",
            permissions=["pos:access", "data:cost_view", "sales:history_all"],
        )
    )
    item = client.get("/api/pos/orders").json()[0]["items"][0]
    assert item["cost_price"] == 5.0


def test_purchase_order_masks_amounts_and_unit_prices(
    client: TestClient, session: Session
):
    supplier = Supplier(name="VIS Supplier")
    session.add(supplier)
    session.flush()
    items = [{"code": "VIS-5", "name": "Vis5", "brand": "GENERAL", "quantity": 3, "unit_price": 4.5}]
    session.add(
        PurchaseOrder(
            po_no="VIS-PO",
            supplier_id=supplier.id,
            status="PENDING",
            total_amount_usd=13.5,
            items_json=json.dumps(items),
        )
    )
    session.commit()

    _act_as(Actor(username="warehouse", role="warehouse", permissions=["procurement:view"]))
    response = client.get("/api/purchase-orders")
    assert response.status_code == 200
    order = response.json()[0]
    assert "total_amount_usd" not in order
    assert "received_amount_usd" not in order
    assert order["items_count"] == 1
    assert "unit_price" not in json.loads(order["items_json"])[0]

    _act_as(
        Actor(
            username="manager",
            role="manager",
            permissions=["procurement:view", "data:cost_view"],
        )
    )
    order = client.get("/api/purchase-orders").json()[0]
    assert order["total_amount_usd"] == 13.5
    assert json.loads(order["items_json"])[0]["unit_price"] == 4.5


def test_part_update_without_cost_permission_keeps_original(
    client: TestClient, session: Session
):
    part = Product(code="VIS-6", name="Vis6", stock=1, cost_price=5, price=10)
    session.add(part)
    session.commit()

    _act_as(Actor(username="manager", role="manager", permissions=["parts:manage"]))
    payload = {
        "code": part.code,
        "name": part.name,
        "brand": part.brand,
        "category": part.category,
        "stock": float(part.stock),
        "price": "12",
        "cost_price": "999",
        "tax_rate": "0.16",
        "bin_location": part.bin_location,
        "cross_references": "",
    }
    response = client.put(f"/api/parts/{part.id}/json", json=payload)
    assert response.status_code == 200
    session.refresh(part)
    assert part.cost_price == 5.0
    assert part.price == 12.0


def test_sensitive_api_has_no_store(client: TestClient, session: Session):
    _act_as(
        Actor(
            username="manager",
            role="manager",
            permissions=["financial:view", "data:profit_view"],
        )
    )
    response = client.get("/api/reports/dashboard-summary")
    assert response.status_code == 200
    assert "no-store" in response.headers.get("cache-control", "")


def test_dashboard_summary_requires_financial_view(client: TestClient):
    _act_as(Actor(username="staff", role="staff", permissions=["data:profit_view"]))
    assert client.get("/api/reports/dashboard-summary").status_code == 403
    assert client.get("/api/reports/trend-7days").status_code == 403


def test_report_center_hides_cost_and_profit(client: TestClient, session: Session):
    order = Order(
        order_no="VIS-REPORT",
        client_name="C",
        operator="u",
        payment_method="Cash_USD",
        total_usd=20,
        total_bs=200,
        bcv_rate=10,
        base_amount_usd=20,
        status="COMPLETED",
        payment_status="PAID",
        created_at=datetime.now(_VENEZUELA_TZ).replace(tzinfo=None),
    )
    session.add(order)
    session.flush()
    session.add(
        OrderItem(
            order_id=order.id,
            code="VIS-7",
            name="Vis7",
            quantity=2,
            price_usd=10,
            subtotal_usd=20,
            cost_price_usd=5,
        )
    )
    session.add(Product(code="VIS-8", name="Vis8", stock=2, cost_price=5, price=10))
    session.commit()

    _act_as(Actor(username="finance", role="staff", permissions=["financial:view"]))
    summary = client.get("/api/reports/center/summary").json()
    assert "gross_profit" not in summary["summary"]
    assert "net_profit" not in summary["summary"]
    assert "inventory_cost" not in summary["summary"]

    sales = client.get("/api/reports/center/sales?report=daily").json()
    assert all(col["key"] not in {"cost", "profit", "margin"} for col in sales["columns"])
    assert all("cost" not in row and "profit" not in row for row in sales["rows"])

    _act_as(
        Actor(
            username="manager",
            role="manager",
            permissions=["financial:view", "data:cost_view", "data:profit_view"],
        )
    )
    summary = client.get("/api/reports/center/summary").json()
    assert summary["summary"]["gross_profit"] > 0
    assert summary["summary"]["inventory_cost"] == 10.0
    sales = client.get("/api/reports/center/sales?report=daily").json()
    assert any(col["key"] == "cost" for col in sales["columns"])
    assert sales["rows"][0]["cost"] == 10.0


def test_report_export_blocks_sensitive_columns_without_permission(
    client: TestClient, session: Session
):
    session.add(Product(code="VIS-9", name="Vis9", stock=2, cost_price=5, price=10))
    session.commit()

    _act_as(Actor(username="staff", role="staff", permissions=["parts:view"]))
    response = client.get("/api/export/reportes?section=inventory&format=csv")
    assert response.status_code == 403

    _act_as(
        Actor(
            username="manager",
            role="manager",
            permissions=["parts:view", "data:cost_view", "data:profit_view"],
        )
    )
    response = client.get("/api/export/reportes?section=inventory&format=csv")
    assert response.status_code == 200
    assert "text/csv" in response.headers.get("content-type", "")


def test_parts_and_financial_exports_require_field_permissions(
    client: TestClient, session: Session
):
    session.add(Product(code="VIS-10", name="Vis10", stock=2, cost_price=5, price=10))
    session.commit()

    _act_as(Actor(username="staff", role="staff", permissions=["parts:view"]))
    assert client.get("/api/export/parts?format=csv").status_code == 403

    _act_as(
        Actor(
            username="manager",
            role="manager",
            permissions=["parts:view", "data:cost_view"],
        )
    )
    assert client.get("/api/export/parts?format=csv").status_code == 200

    _act_as(Actor(username="finance", role="staff", permissions=["financial:view"]))
    assert client.get("/api/export/financial?format=csv").status_code == 403

    _act_as(
        Actor(
            username="manager",
            role="manager",
            permissions=["financial:view", "data:cost_view", "data:profit_view"],
        )
    )
    assert client.get("/api/export/financial?format=csv").status_code == 200


def test_transaction_history_hides_prices_without_cost_permission(
    client: TestClient, session: Session
):
    from app.models import InventoryTransaction

    session.add(
        InventoryTransaction(
            part_code="VIS-TX",
            part_name="Vis Tx",
            type="IN",
            quantity=2,
            unit_price=5,
            total_amount=10,
            customer_or_supplier="",
            operator="u",
        )
    )
    session.commit()

    _act_as(Actor(username="cashier", role="cashier", permissions=["transactions:history"]))
    response = client.get("/api/transactions")
    assert response.status_code == 200
    item = response.json()["items"][0]
    assert "unit_price" not in item
    assert "total_amount" not in item
    assert response.json()["summary"] == {}

    _act_as(
        Actor(
            username="manager",
            role="manager",
            permissions=["transactions:history", "data:cost_view"],
        )
    )
    item = client.get("/api/transactions").json()["items"][0]
    assert item["unit_price"] == 5.0
    assert item["total_amount"] == 10.0
