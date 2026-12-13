"""通用路径别名：/api/products 与历史 /api/parts 等价。"""

from fastapi.testclient import TestClient


def test_products_path_reads_same_payload(client: TestClient):
    legacy = client.get("/api/parts")
    generic = client.get("/api/products")
    assert legacy.status_code == 200, legacy.text
    assert generic.status_code == 200, generic.text
    assert generic.json() == legacy.json()


def test_products_path_creates_and_is_visible_via_legacy_path(client: TestClient):
    payload = {
        "name": "别名路径商品",
        "brand": "GENERAL",
        "category": "General",
        "stock": "1",
        "price": "5.00",
        "cost_price": "3.00",
        "tax_rate": "0.16",
        "code": "ALIAS-1",
    }
    created = client.post("/api/products/json", json=payload)
    assert created.status_code == 200, created.text
    part_id = created.json()["id"]

    rows = client.get("/api/parts?limit=1000").json()
    assert any(row["id"] == part_id for row in rows)

    # 子路径与写操作同样可走新路径
    stock = client.get(f"/api/products/{part_id}/initial-stock")
    assert stock.status_code == 200, stock.text

    client.delete(f"/api/products/{part_id}")
