"""P2 内部编码：公司级自动序号从 1 开始，不允许手工指定。"""
BASE = {
    "code": "INT-SKU-1",
    "name": "Producto interno",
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


def _parts(client, query=""):
    suffix = f"?search={query}" if query else ""
    res = client.get(f"/api/parts{suffix}")
    assert res.status_code == 200, res.text
    return res.json()


def _create(client, code):
    res = client.post("/api/parts/json", json={**BASE, "code": code})
    assert res.status_code == 200, res.text
    return res.json()["id"]


def _part(client, part_id):
    return next(item for item in _parts(client) if item["id"] == part_id)


def test_internal_code_is_auto_assigned_and_increments(client):
    first_id = _create(client, "INT-AUTO-A")
    second_id = _create(client, "INT-AUTO-B")

    first = _part(client, first_id)
    second = _part(client, second_id)
    assert first["internal_code"].isdigit()
    assert second["internal_code"].isdigit()
    assert int(second["internal_code"]) == int(first["internal_code"]) + 1


def test_internal_code_cannot_be_overridden_manually(client):
    res = client.post(
        "/api/parts/json",
        json={**BASE, "code": "INT-MANUAL", "internal_code": "MANUAL-1"},
    )
    assert res.status_code == 200, res.text
    part = _part(client, res.json()["id"])
    assert part["internal_code"].isdigit()
    assert part["internal_code"] != "MANUAL-1"


def test_internal_code_is_searchable(client):
    part_id = _create(client, "INT-SEARCH")
    code = _part(client, part_id)["internal_code"]

    hits = _parts(client, code)
    assert any(item["id"] == part_id for item in hits)


def test_update_keeps_internal_code(client):
    part_id = _create(client, "INT-UPDATE")
    before = _part(client, part_id)["internal_code"]

    res = client.put(
        f"/api/parts/{part_id}/json",
        json={**BASE, "code": "INT-UPDATE", "name": "Nombre cambiado"},
    )
    assert res.status_code == 200, res.text
    after = _part(client, part_id)["internal_code"]
    assert after == before


def test_internal_code_auto_assigned_on_csv_import(client):
    body = (
        "Código,Nombre,Marca,Stock,Precio Venta (USD)\n"
        "INT-CSV-1,Producto importado,GENERAL,0,10.00\n"
    )
    res = client.post(
        "/api/import/parts",
        files={"file": ("parts.csv", body.encode("utf-8"), "text/csv")},
    )
    assert res.status_code == 200, res.text
    assert res.json()["created_count"] == 1

    part = next(item for item in _parts(client) if item["code"] == "INT-CSV-1")
    assert part["internal_code"].isdigit()
