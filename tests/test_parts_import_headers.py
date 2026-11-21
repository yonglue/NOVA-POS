"""商品导入表头兼容、行校验和编码归一化。"""

from sqlmodel import select
from app.models import Product


def _csv(header: str) -> bytes:
    return (
        f"{header},Nombre,Marca,Categoría,Stock,Precio Venta (USD)\n"
        "TEST-CODE-1,Martillo,GENERAL,Ferreteria,5,10.00\n"
    ).encode("utf-8")


def test_import_parts_accepts_new_codigo_header(client):
    res = client.post(
        "/api/import/parts?dry_run=true",
        files={"file": ("parts.csv", _csv("Código"), "text/csv")},
    )
    assert res.status_code == 200, res.text
    body = res.json()
    assert body["preview"][0]["oem"] == "TEST-CODE-1"


def test_import_parts_accepts_legacy_oem_header(client):
    res = client.post(
        "/api/import/parts?dry_run=true",
        files={"file": ("parts.csv", _csv("N° OEM"), "text/csv")},
    )
    assert res.status_code == 200, res.text
    body = res.json()
    assert body["preview"][0]["oem"] == "TEST-CODE-1"


def _post(client, body: str, filename: str = "parts.csv", query: str = "?dry_run=true"):
    return client.post(
        f"/api/import/parts{query}",
        files={"file": (filename, body.encode("utf-8"), "text/csv")},
    )


def test_import_parts_accepts_case_and_accent_variants(client):
    for header in ("código", "CODIGO", "Codigo Producto", "Referencia"):
        res = _post(client, f"{header},Nombre\nTEST-{header},Martillo\n")
        assert res.status_code == 200, (header, res.text)
        assert res.json()["created_count"] == 1


def test_import_parts_accepts_semicolon_csv(client):
    res = _post(
        client,
        "Código;Nombre;Stock;Precio Venta (USD)\nTEST-SEMI;Martillo;3;10,50\n",
    )
    assert res.status_code == 200, res.text
    assert res.json()["created_count"] == 1


def test_import_parts_requires_name_header(client):
    res = _post(client, "Código,Marca\nTEST-NONAME,GENERAL\n")
    assert res.status_code == 400, res.text
    assert "Nombre" in res.json()["detail"]


def test_import_parts_rejects_invalid_number_row(client):
    res = _post(client, "Código,Nombre,Precio Venta (USD)\nTEST-BAD,Clavo,abc\n")
    assert res.status_code == 200, res.text
    body = res.json()
    assert body["has_errors"] is True
    assert body["created_count"] == 0
    assert body["skipped_count"] == 1
    assert "Precio Venta" in body["errors"][0]


def test_import_parts_rejects_negative_stock_row(client):
    res = _post(client, "Código,Nombre,Stock\nTEST-NEG,Clavo,-5\n")
    assert res.status_code == 200, res.text
    body = res.json()
    assert body["created_count"] == 0
    assert body["skipped_count"] == 1
    assert "Stock" in body["errors"][0]


def test_import_parts_blocks_duplicate_rows_in_file(client):
    res = _post(
        client,
        "Código,Nombre,Marca\nTEST-DUP,Producto A,GENERAL\nTEST-DUP,Producto B,GENERAL\n",
    )
    assert res.status_code == 200, res.text
    body = res.json()
    assert body["created_count"] == 1
    assert body["updated_count"] == 0
    assert body["skipped_count"] == 1
    assert "repetido" in body["errors"][0]


def test_import_parts_returns_partial_import_status(client):
    res = _post(
        client,
        "Código,Nombre,Precio Venta (USD)\nTEST-OK,Martillo,10\nTEST-FAIL,Clavo,abc\n",
        query="",
    )
    assert res.status_code == 200, res.text
    body = res.json()
    assert body["created_count"] == 1
    assert body["skipped_count"] == 1
    assert body["status"] == "success_with_errors"


def test_import_parts_rejects_legacy_xls(client):
    res = _post(client, "not a real xls", filename="parts.xls")
    assert res.status_code == 400, res.text
    assert ".xlsx" in res.json()["detail"]


def test_import_parts_uppercases_new_code(client):
    res = _post(client, "Código,Nombre,Marca\nlower-code,Martillo,general\n")
    assert res.status_code == 200, res.text
    row = res.json()["preview"][0]
    assert row["oem"] == "LOWER-CODE"
    assert row["brand"] == "GENERAL"


def test_import_parts_matches_existing_code_case_insensitively(client, session):
    session.add(Product(
        oem="abc-1", name="Existente", brand="general", category="Test",
        stock=0, price=1.0, cost_price=0.5, tax_rate=0.16,
    ))
    session.commit()
    res = _post(client, "Código,Nombre,Marca\nABC-1,Actualizado,GENERAL\n")
    assert res.status_code == 200, res.text
    body = res.json()
    assert body["created_count"] == 0
    assert body["updated_count"] == 1


def test_create_part_normalizes_code_and_brand(client, session):
    payload = {
        "oem": "lower-manual-1", "name": "Manual", "brand": "general",
        "category": "Test", "stock": 0, "price": "10.00", "cost_price": "5.00",
        "tax_rate": "0.16",
    }
    res = client.post("/api/parts/json", json=payload)
    assert res.status_code == 200, res.text
    part = session.exec(select(Product).where(Product.oem == "LOWER-MANUAL-1")).first()
    assert part is not None
    assert part.brand == "GENERAL"

    duplicate = client.post("/api/parts/json", json={**payload, "oem": "LOWER-MANUAL-1", "brand": "GENERAL"})
    assert duplicate.status_code == 409
