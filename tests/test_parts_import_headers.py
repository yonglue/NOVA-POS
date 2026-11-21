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
