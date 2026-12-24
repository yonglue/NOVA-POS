"""JSON 版商品建档接口的契约测试。

对应第二轮改造：POST /api/parts/json、PUT /api/parts/{id}/json、
POST /api/parts/{id}/images。旧 multipart 端点（tests/test_parts_contract.py）
仍然保留，两边都跑。
"""

import json

VALID_JSON = {
    "code": "SKU-JSON-1",
    "name": "Producto JSON",
    "brand": "GENERAL",
    "category": "General",
    "stock": 0,
    "price": "10.00",
    "cost_price": "5.00",
    "mayor2_price": "0.00",
    "mayorista_price": "0.00",
    "tax_rate": "0.16",
    "bin_location": "A-1",
    "cross_references": "",
}


def test_create_via_json_returns_id(client):
    res = client.post("/api/parts/json", json=VALID_JSON)
    assert res.status_code == 200, res.text
    body = res.json()
    assert body["status"] == "success"
    assert "id" in body and body["id"] > 0


def test_json_create_and_update_persist_units(client):
    created = client.post(
        "/api/parts/json",
        json={
            **VALID_JSON,
            "code": "SKU-JSON-UNITS",
            "base_unit": "pieza",
            "packaging_unit": "caja",
            "packaging_qty": 24,
        },
    )
    assert created.status_code == 200, created.text
    part_id = created.json()["id"]

    updated = client.put(
        f"/api/parts/{part_id}/json",
        json={
            **VALID_JSON,
            "code": "SKU-JSON-UNITS",
            "base_unit": "unidad",
            "packaging_unit": "paquete",
            "packaging_qty": 12,
        },
    )
    assert updated.status_code == 200, updated.text

    part = next(
        item
        for item in client.get("/api/parts").json()
        if item["id"] == part_id
    )
    assert part["base_unit"] == "unidad"
    assert part["packaging_unit"] == "paquete"
    assert part["packaging_qty"] == 12


def test_json_update_keeps_cost_price_when_omitted(client):
    """核心语义：不传 cost_price = 保持原值（旧 multipart 端点过去会重置成 0）。"""
    created = client.post("/api/parts/json", json=VALID_JSON)
    pid = created.json()["id"]

    update_payload = {**VALID_JSON, "code": "SKU-JSON-1", "name": "改名", "cost_price": "5.00"}
    # 显式移除 cost_price，模拟"不动这一项"
    update_payload.pop("cost_price")

    res = client.put(f"/api/parts/{pid}/json", json=update_payload)
    assert res.status_code == 200, res.text

    detail = client.get(f"/api/parts?search=SKU-JSON-1").json()
    matched = [p for p in detail if p["code"] == "SKU-JSON-1"]
    assert matched, "应能查到刚更新的商品"
    assert abs(float(matched[0]["cost_price"]) - 5.0) < 0.01


def test_images_endpoint_saves_and_reports_count(client):
    created = client.post("/api/parts/json", json=VALID_JSON)
    pid = created.json()["id"]

    res = client.post(
        f"/api/parts/{pid}/images",
        files={"files": ("pic.png", b"\x89PNG\r\n\x1a\n", "image/png")},
    )
    assert res.status_code == 200, res.text
    body = res.json()
    assert body["status"] == "success"
    assert body["count"] == 1
    # 落盘文件名使用 UUID（避免路径穿越/覆盖），不应包含客户端原始文件名
    paths = json.loads(body["image_url"])
    assert len(paths) == 1
    assert paths[0].startswith("/uploads/")
    assert paths[0].endswith(".png")


def test_images_endpoint_rejects_empty_upload(client):
    created = client.post("/api/parts/json", json=VALID_JSON)
    pid = created.json()["id"]

    # 传一个后缀不在白名单的文件，_save_uploaded_files 会返回空列表
    res = client.post(
        f"/api/parts/{pid}/images",
        files={"files": ("bad.exe", b"binary", "application/octet-stream")},
    )
    assert res.status_code == 400, res.text

def test_invalid_decimal_returns_400_not_500(client):
    """金额字段传非数字 → 400（带字段名），不能是未捕获异常导致的 500。"""
    payload = {**VALID_JSON, "code": "SKU-BAD-DEC", "price": "abc"}
    res = client.post("/api/parts/json", json=payload)
    assert res.status_code == 400, res.text
    assert "price" in res.json()["detail"]


def test_create_rejects_zero_regular_price(client):
    """零售价 0 不能进商品主档；POS 的 0 价拦截不能成为唯一防线。"""
    payload = {**VALID_JSON, "code": "SKU-ZERO-PRICE", "price": "0.00"}
    res = client.post("/api/parts/json", json=payload)
    assert res.status_code == 400, res.text
    assert "precio" in res.json()["detail"].lower()


def test_update_rejects_zero_regular_price_and_keeps_old_value(client):
    created = client.post("/api/parts/json", json={**VALID_JSON, "code": "SKU-KEEP-PRICE"})
    assert created.status_code == 200, created.text
    pid = created.json()["id"]

    res = client.put(
        f"/api/parts/{pid}/json",
        json={
            **VALID_JSON,
            "code": "SKU-KEEP-PRICE",
            "name": "改名但价格非法",
            "price": "0.00",
        },
    )
    assert res.status_code == 400, res.text

    part = next(item for item in client.get("/api/parts").json() if item["id"] == pid)
    assert abs(float(part["price"]) - 10.0) < 0.01
    assert part["name"] == "Producto JSON"
