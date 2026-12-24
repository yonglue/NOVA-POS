"""商品批量建档（Inventario > Productos）契约测试。"""

import io

from sqlmodel import select

from app.models import InventoryTransaction, Product


def _item(**overrides):
    base = {
        "code": "BULK-001",
        "name": "Producto de ejemplo lote",
        "brand": "GENERAL",
        "category": "Filtros",
        "base_unit": "Unidad",
        "packaging_unit": "Caja",
        "packaging_qty": 10,
        "price": "12.50",
        "cost_price": "8.00",
        "tax_rate": "0.16",
    }
    base.update(overrides)
    return base


def test_bulk_create_starts_at_zero_stock_without_inventory_ledger(client, session):
    res = client.post(
        "/api/parts/bulk",
        json={
            "items": [
                _item(),
                _item(code="BULK-002", name="Artículo de ejemplo lote", packaging_unit="", packaging_qty=1),
            ]
        },
    )
    assert res.status_code == 200, res.text
    body = res.json()
    assert body["created_count"] == 2
    assert body["skipped_count"] == 0
    assert len(body["created"]) == 2

    products = session.exec(select(Product).where(Product.code.in_(["BULK-001", "BULK-002"]))).all()
    assert len(products) == 2
    for product in products:
        assert float(product.stock) == 0
        assert product.is_active is True
        assert product.internal_code
    tx = session.exec(
        select(InventoryTransaction).where(InventoryTransaction.part_code.in_(["BULK-001", "BULK-002"]))
    ).all()
    assert tx == []

    first = next(p for p in products if p.code == "BULK-001")
    assert first.packaging_unit == "Caja"
    assert first.packaging_qty == 10
    assert first.base_unit == "Unidad"
    assert abs(first.tax_rate - 0.16) < 1e-6


def test_bulk_create_skips_existing_pair_without_overwriting(client, session):
    existing = Product(
        code="BULK-EXIST",
        brand="GENERAL",
        internal_code="INT-EXIST-1",
        name="Nombre original",
        category="Original",
        stock=0,
        price=99.0,
        cost_price=50.0,
        tax_rate=0.16,
    )
    session.add(existing)
    session.commit()

    res = client.post(
        "/api/parts/bulk",
        json={
            "items": [
                _item(code="BULK-EXIST", name="Nombre nuevo", price="1.00", cost_price="0.50"),
                _item(code="BULK-NEW", name="Producto nuevo"),
            ]
        },
    )
    assert res.status_code == 200, res.text
    body = res.json()
    assert body["created_count"] == 1
    assert body["skipped_count"] == 1
    skipped = body["skipped"][0]
    assert skipped["reason"] == "existing"
    assert skipped["row"] == 1

    session.expire_all()
    kept = session.exec(select(Product).where(Product.code == "BULK-EXIST")).one()
    assert kept.name == "Nombre original"
    assert kept.category == "Original"
    assert kept.price == 99.0
    assert kept.cost_price == 50.0


def test_bulk_create_skips_duplicates_inside_batch_and_invalid_rows(client, session):
    res = client.post(
        "/api/parts/bulk",
        json={
            "items": [
                _item(code="BULK-DUP", brand="Marca Uno"),
                _item(code="BULK-DUP", brand="marca uno", name="Duplicado"),
                _item(code="", name="Sin código"),
                _item(code="BULK-BADPRICE", price="0"),
                _item(code="BULK-GOOD", name="Válido", price="5.00"),
            ]
        },
    )
    assert res.status_code == 200, res.text
    body = res.json()
    assert body["created_count"] == 2
    reasons = {row["row"]: row["reason"] for row in body["skipped"]}
    assert reasons[2] == "duplicate"
    assert reasons[3] == "missing_required"
    assert reasons[4] == "invalid"
    assert session.exec(select(Product).where(Product.code == "BULK-DUP")).all().__len__() == 1


def test_bulk_parse_maps_excel_csv_columns(client):
    csv_content = (
        "Código,Descripción,Marca,Categoría,Unidad,Empaque,Uds. por empaque,IVA (%),Costo,Margen (%),Precio regular\n"
        "P-100,Producto CSV,MARCA UNO,Varios,Unidad,Caja,12,16,4.20,35,\n"
        "P-101,Correa CSV,GENERAL,Motor,Unidad,,,8,4.50,35,7.50\n"
    ).encode("utf-8")
    res = client.post(
        "/api/parts/bulk/parse",
        files={"file": ("productos.csv", csv_content, "text/csv")},
    )
    assert res.status_code == 200, res.text
    rows = res.json()["rows"]
    assert len(rows) == 2
    first = rows[0]
    assert first["code"] == "P-100"
    assert first["name"] == "Producto CSV"
    assert first["brand"] == "MARCA UNO"
    assert first["base_unit"] == "Unidad"
    assert first["packaging_unit"] == "Caja"
    assert first["packaging_qty"] == 12
    assert abs(first["tax_rate"] - 0.16) < 1e-6
    assert first["cost_price"] == 4.2
    assert first["price"] == 5.67
    assert rows[1]["packaging_unit"] == ""
    assert rows[1]["price"] == 7.5


def test_bulk_template_downloads_xlsx(client):
    res = client.get("/api/parts/bulk/template")
    assert res.status_code == 200
    assert res.headers["content-type"].startswith(
        "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    )
    assert "Código" in res.content.decode("latin-1", errors="ignore") or len(res.content) > 1000
