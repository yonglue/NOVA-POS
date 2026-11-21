"""商品导入表头兼容：新模板用 Código，旧模板的 OEM 表头仍必须可用。"""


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
