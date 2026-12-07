"""商品导入条码链路：写入、文件内重复、与库内冲突、同商品更新。"""

from sqlmodel import select

from app.models import Product


def _post(client, body: str, query: str = ""):
    return client.post(
        f"/api/import/parts{query}",
        files={"file": ("parts.csv", body.encode("utf-8"), "text/csv")},
    )


def _csv(*rows: str) -> str:
    return "Código,Nombre,Marca,Stock,Código de barras\n" + "\n".join(rows) + "\n"


def test_import_writes_barcode(client, session):
    res = _post(client, _csv("BAR-1,Producto con barra,GENERAL,3,7501234567890"))
    assert res.status_code == 200, res.text
    assert res.json()["created_count"] == 1

    part = session.exec(select(Product).where(Product.oem == "BAR-1")).first()
    assert part is not None
    assert part.barcode == "7501234567890"


def test_duplicate_barcode_in_file_returns_409(client, session):
    res = _post(
        client,
        _csv(
            "BAR-D1,Producto Uno,GENERAL,0,SAME-CODE",
            "BAR-D2,Producto Dos,GENERAL,0,SAME-CODE",
        ),
    )
    assert res.status_code == 409, res.text
    assert "SAME-CODE" in str(res.json()["detail"])

    assert session.exec(select(Product).where(Product.oem == "BAR-D1")).first() is None
    assert session.exec(select(Product).where(Product.oem == "BAR-D2")).first() is None


def test_duplicate_barcode_against_existing_returns_409(client, session):
    session.add(Product(
        oem="BAR-EXIST", name="Existente", brand="GENERAL", category="Test",
        stock=0, price=1.0, cost_price=0.5, tax_rate=0.16, barcode="PRE-CODE",
    ))
    session.commit()

    res = _post(client, _csv("BAR-NEW,Producto Nuevo,GENERAL,0,PRE-CODE"))
    assert res.status_code == 409, res.text
    assert "PRE-CODE" in str(res.json()["detail"])
    assert session.exec(select(Product).where(Product.oem == "BAR-NEW")).first() is None


def test_update_same_product_keeps_barcode(client, session):
    session.add(Product(
        oem="BAR-UPD", name="Original", brand="GENERAL", category="Test",
        stock=0, price=1.0, cost_price=0.5, tax_rate=0.16, barcode="KEEP-CODE",
    ))
    session.commit()

    res = _post(client, _csv("BAR-UPD,Actualizado,GENERAL,0,KEEP-CODE"))
    assert res.status_code == 200, res.text
    assert res.json()["updated_count"] == 1

    part = session.exec(select(Product).where(Product.oem == "BAR-UPD")).first()
    assert part.name == "Actualizado"
    assert part.barcode == "KEEP-CODE"


def test_empty_barcodes_do_not_conflict(client, session):
    res = _post(
        client,
        _csv(
            "BAR-E1,Producto Uno,GENERAL,0,",
            "BAR-E2,Producto Dos,GENERAL,0,",
        ),
    )
    assert res.status_code == 200, res.text
    assert res.json()["created_count"] == 2


def test_create_part_api_barcode_and_duplicate(client, session):
    payload = {
        "oem": "BAR-API-1", "name": "Api Uno", "brand": "GENERAL",
        "category": "Test", "stock": 0, "price": "10.00", "cost_price": "5.00",
        "tax_rate": "0.16", "barcode": "API-CODE",
    }
    res = client.post("/api/parts/json", json=payload)
    assert res.status_code == 200, res.text
    part = session.exec(select(Product).where(Product.oem == "BAR-API-1")).first()
    assert part is not None and part.barcode == "API-CODE"

    dup = client.post("/api/parts/json", json={**payload, "oem": "BAR-API-2"})
    assert dup.status_code == 409, dup.text
