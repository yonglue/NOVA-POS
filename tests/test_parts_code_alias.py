"""通用命名兼容层：外部可用 code 代替 oem 调 API，响应同时给出两者。"""

from fastapi.testclient import TestClient


def _payload(**overrides):
    data = {
        "name": "商品通用命名",
        "brand": "GENERAL",
        "category": "General",
        "stock": "3",
        "price": "10.00",
        "cost_price": "6.00",
        "tax_rate": "0.16",
    }
    data.update(overrides)
    return data


def test_create_with_code_and_read_back_both_names(client: TestClient):
    created = client.post("/api/parts/json", json=_payload(code="GEN-CODE-1"))
    assert created.status_code == 200, created.text
    part_id = created.json()["id"]

    rows = client.get("/api/parts").json()
    row = next(item for item in rows if item["id"] == part_id)
    assert row["oem"] == "GEN-CODE-1"
    assert row["code"] == "GEN-CODE-1"

    client.delete(f"/api/parts/{part_id}")


def test_legacy_oem_field_still_accepted(client: TestClient):
    created = client.post("/api/parts/json", json=_payload(oem="GEN-CODE-2"))
    assert created.status_code == 200, created.text
    part_id = created.json()["id"]

    rows = client.get("/api/parts").json()
    row = next(item for item in rows if item["id"] == part_id)
    assert row["oem"] == "GEN-CODE-2"
    assert row["code"] == "GEN-CODE-2"

    client.delete(f"/api/parts/{part_id}")
