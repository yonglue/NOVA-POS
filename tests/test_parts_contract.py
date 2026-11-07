"""商品建档接口的契约测试。

固化两条容易被误判的行为：
1. 必填字段传空串时，FastAPI/Pydantic v2 报的是 missing（不是 invalid），
   前端必须把 detail[] 渲染出来，否则只能看到 [object Object]。
2. 金额字段传非数字时必须 400，不能是未捕获异常导致的 500。
"""

VALID_FORM = {
    "oem": "OEM-CONTRACT-1",
    "name": "Producto de prueba",
    "brand": "GENERAL",
    "category": "General",
    "stock": "0",
    "price": "10.00",
    "cost_price": "5.00",
    "taller_price": "0.00",
    "mayorista_price": "0.00",
    "tax_rate": "0.16",
    "barcode": "",
    "bin_location": "A-1",
    "cross_references": "",
}


def test_create_part_ok(client):
    res = client.post("/api/parts", data=VALID_FORM)
    assert res.status_code == 200, res.text


def test_empty_required_field_reports_missing_loc(client):
    payload = {**VALID_FORM, "oem": "OEM-CONTRACT-2", "stock": ""}
    res = client.post("/api/parts", data=payload)
    assert res.status_code == 422, res.text
    detail = res.json()["detail"]
    assert detail[0]["type"] == "missing"
    assert detail[0]["loc"] == ["body", "stock"]


def test_invalid_decimal_returns_400_not_500(client):
    payload = {**VALID_FORM, "oem": "OEM-CONTRACT-3", "price": "abc"}
    res = client.post("/api/parts", data=payload)
    assert res.status_code == 400, res.text
    assert "price" in res.json()["detail"]
