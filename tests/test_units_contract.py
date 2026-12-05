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
