"""通用单位接口的响应契约。

回归：PUT /api/units/{id} 过去在 commit 后直接返回 ORM 对象，
FastAPI 把它序列化成 `{}`；数据库已更新，但调用方拿不到新值。
"""


def test_update_unit_returns_updated_object(client):
    created = client.post("/api/units", json={"name": "Unidad PUT"})
    assert created.status_code == 200, created.text
    unit_id = created.json()["id"]

    updated = client.put(
        f"/api/units/{unit_id}",
        json={"name": "Unidad PUT editada"},
    )
    assert updated.status_code == 200, updated.text
    body = updated.json()
    assert body["id"] == unit_id
    assert body["name"] == "Unidad PUT editada"

    listed = client.get("/api/units")
    assert listed.status_code == 200, listed.text
    row = next(item for item in listed.json() if item["id"] == unit_id)
    assert row["name"] == "Unidad PUT editada"


def test_update_missing_unit_returns_404(client):
    response = client.put("/api/units/999999", json={"name": "No existe"})
    assert response.status_code == 404


def _part_payload(code, base_unit, stock):
    return {
        "code": code,
        "name": "Producto decimal",
        "brand": "GENERAL",
        "category": "Test",
        "stock": stock,
        "price": "2.00",
        "cost_price": "1.00",
        "tax_rate": "0.16",
        "bin_location": "",
        "cross_references": "",
        "base_unit": base_unit,
        "packaging_unit": base_unit,
        "packaging_qty": 1,
        "min_stock": 0,
        "max_stock": 99,
    }


def test_unit_decimal_flag_roundtrip_and_guard(client):
    created = client.post(
        "/api/units",
        json={"name": "LitroGuard", "allows_decimal": True},
    )
    assert created.status_code == 200, created.text
    unit = created.json()
    assert unit["allows_decimal"] is True

    part = client.post(
        "/api/parts/json",
        json=_part_payload("DEC-GUARD-1", "LitroGuard", 2.5),
    )
    assert part.status_code == 200, part.text

    blocked = client.put(
        f"/api/units/{unit['id']}",
        json={"name": "LitroGuard", "allows_decimal": False},
    )
    assert blocked.status_code == 409, blocked.text
    assert blocked.json()["detail"]["code"] == "UNIT_HAS_DECIMAL_STOCK"

    # 把库存改成整数后允许关闭；旧客户端只传 name 时也不能重置开关。
    part_id = part.json()["id"]
    updated_part = client.put(
        f"/api/parts/{part_id}/json",
        json=_part_payload("DEC-GUARD-1", "LitroGuard", 2),
    )
    assert updated_part.status_code == 200, updated_part.text

    renamed = client.put(
        f"/api/units/{unit['id']}",
        json={"name": "LitroGuard rename"},
    )
    assert renamed.status_code == 200, renamed.text
    assert renamed.json()["allows_decimal"] is True

    disabled = client.put(
        f"/api/units/{unit['id']}",
        json={"name": "LitroGuard rename", "allows_decimal": False},
    )
    assert disabled.status_code == 200, disabled.text
    assert disabled.json()["allows_decimal"] is False
