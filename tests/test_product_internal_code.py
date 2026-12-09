"""P2 内部编码：商品建档、唯一性、搜索和编辑。"""
import json

BASE = {
    "oem": "INT-OEM-1",
    "name": "Producto interno",
    "brand": "GENERAL",
    "category": "General",
    "stock": 0,
    "price": "10.00",
    "cost_price": "5.00",
    "taller_price": "0.00",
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


def test_internal_code_is_normalized_and_searchable(client):
    res = client.post(
        "/api/parts/json",
        json={**BASE, "internal_code": " nova-001 "},
    )
    assert res.status_code == 200, res.text
    part_id = res.json()["id"]

    part = next(item for item in _parts(client) if item["id"] == part_id)
    assert part["internal_code"] == "NOVA-001"

    hits = _parts(client, "nova-001")
    assert any(item["id"] == part_id for item in hits)


def test_internal_code_must_be_unique(client):
    first = client.post(
        "/api/parts/json",
        json={**BASE, "oem": "INT-OEM-A", "internal_code": "NOVA-DUP"},
    )
    assert first.status_code == 200, first.text

    second = client.post(
        "/api/parts/json",
        json={**BASE, "oem": "INT-OEM-B", "internal_code": "nova-dup"},
    )
    assert second.status_code == 409, second.text
    detail = second.json()["detail"]
    assert "NOVA-DUP" in json.dumps(detail, ensure_ascii=False)


def test_internal_code_can_be_cleared_and_changed(client):
    created = client.post(
        "/api/parts/json",
        json={**BASE, "oem": "INT-OEM-C", "internal_code": "NOVA-C"},
    )
    assert created.status_code == 200, created.text
    part_id = created.json()["id"]

    changed = client.put(
        f"/api/parts/{part_id}/json",
        json={**BASE, "oem": "INT-OEM-C", "internal_code": "NOVA-C2"},
    )
    assert changed.status_code == 200, changed.text
    part = next(item for item in _parts(client) if item["id"] == part_id)
    assert part["internal_code"] == "NOVA-C2"

    cleared = client.put(
        f"/api/parts/{part_id}/json",
        json={**BASE, "oem": "INT-OEM-C", "internal_code": ""},
    )
    assert cleared.status_code == 200, cleared.text
    part = next(item for item in _parts(client) if item["id"] == part_id)
    assert part["internal_code"] in (None, "")


def test_duplicate_internal_code_on_update_is_rejected(client):
    first = client.post(
        "/api/parts/json",
        json={**BASE, "oem": "INT-OEM-D", "internal_code": "NOVA-D1"},
    )
    second = client.post(
        "/api/parts/json",
        json={**BASE, "oem": "INT-OEM-E", "internal_code": "NOVA-D2"},
    )
    assert first.status_code == 200 and second.status_code == 200

    res = client.put(
        f"/api/parts/{second.json()['id']}/json",
        json={**BASE, "oem": "INT-OEM-E", "internal_code": "NOVA-D1"},
    )
    assert res.status_code == 409, res.text


def test_internal_code_imports_from_csv(client):
    body = (
        "Código,Nombre,Marca,Stock,Precio Venta (USD),Código interno\n"
        "INT-CSV-1,Producto importado,GENERAL,0,10.00,IMP-001\n"
    )
    res = client.post(
        "/api/import/parts",
        files={"file": ("parts.csv", body.encode("utf-8"), "text/csv")},
    )
    assert res.status_code == 200, res.text
    assert res.json()["created_count"] == 1

    part = next(item for item in _parts(client) if item["oem"] == "INT-CSV-1")
    assert part["internal_code"] == "IMP-001"
