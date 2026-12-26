"""商品导入：模板 19 列、扩展字段写入、Activo 与批量停用护栏。"""

import io

from openpyxl import load_workbook
from sqlmodel import select

from app.models import Product

HEADERS = (
    "Código,Nombre,Marca,Categoría,Stock,Precio Venta (USD),Costo (USD),"
    "Ubicación,Ref. Cruzada,IVA (%),Unidad Base,"
    "Unidad de Empaque,Unidades por empaque,Punto de reposición,Stock máximo,"
    "Precio Mayor 1 (USD),Precio Mayor 2 (USD),Precio Mayor 3 (USD),Activo"
)


def _post(client, body: str, query: str = ""):
    return client.post(
        f"/api/import/parts{query}",
        files={"file": ("parts.csv", body.encode("utf-8"), "text/csv")},
    )


def test_template_keeps_first_nine_columns_and_appends_new_ones(client):
    res = client.get("/api/export/template/parts")
    assert res.status_code == 200, res.text

    wb = load_workbook(io.BytesIO(res.content))
    headers = [cell.value for cell in wb.active[1]]
    assert headers[:9] == [
        "Código", "Nombre", "Marca", "Categoría", "Stock",
        "Precio Venta (USD)", "Costo (USD)", "Ubicación", "Referencia cruzada",
    ]
    assert headers[9:] == [
        "IVA (%)", "Unidad Base", "Unidad de Empaque",
        "Unidades por empaque", "Punto de reposición", "Stock máximo",
        "Precio Mayor 1 (USD)", "Precio Mayor 2 (USD)", "Precio Mayor 3 (USD)",
        "Activo",
    ]


def test_import_accepts_referencia_cruzada_header(client, session):
    body = "Código,Nombre,Referencia cruzada\nREF-1,Parte con referencia,REF-9\n"
    res = _post(client, body)
    assert res.status_code == 200, res.text
    assert res.json()["created_count"] == 1

    part = session.exec(select(Product).where(Product.code == "REF-1")).first()
    assert part is not None
    assert part.cross_references == "REF-9"


def test_import_writes_extended_columns(client, session):
    body = (
        HEADERS + "\n"
        "EXT-1,Tornillo,GENERAL,Ferreteria,7,12.50,8.00,B-2-1,REF-9,"
        "16,Unidad,Caja,24,3,120,11.00,10.00,9.50,Sí\n"
    )
    res = _post(client, body)
    assert res.status_code == 200, res.text
    assert res.json()["created_count"] == 1

    part = session.exec(select(Product).where(Product.code == "EXT-1")).first()
    assert part is not None
    assert part.cost_price == 8.0
    assert part.tax_rate == 0.16
    assert part.base_unit == "Unidad"
    assert part.packaging_unit == "Caja"
    assert part.packaging_qty == 24
    assert part.min_stock == 3
    assert part.max_stock == 120
    assert part.mayorista_price == 11.0
    assert part.mayor2_price == 10.0
    assert part.mayor3_price == 9.5
    assert part.is_active is True


def test_import_empty_category_falls_back_to_general(client, session):
    body = "Código,Nombre,Categoría\nGEN-1,Producto Genérico,\n"
    res = _post(client, body)
    assert res.status_code == 200, res.text

    part = session.exec(select(Product).where(Product.code == "GEN-1")).first()
    assert part is not None
    assert part.category == "General"


def test_import_deactivates_single_product(client, session):
    session.add(Product(
        code="OFF-1", name="Activo", brand="GENERAL", category="Test",
        stock=0, price=1.0, cost_price=0.5, tax_rate=0.16, is_active=True,
    ))
    session.commit()

    body = "Código,Nombre,Marca,Activo\nOFF-1,Activo,GENERAL,No\n"
    res = _post(client, body)
    assert res.status_code == 200, res.text
    assert res.json()["updated_count"] == 1

    session.expire_all()
    part = session.exec(select(Product).where(Product.code == "OFF-1")).first()
    assert part.is_active is False


def test_import_rejects_mass_deactivation_over_half(client, session):
    for i in range(3):
        session.add(Product(
            code=f"MASS-{i}", name=f"Activo {i}", brand="GENERAL", category="Test",
            stock=0, price=1.0, cost_price=0.5, tax_rate=0.16, is_active=True,
        ))
    session.commit()

    body = (
        "Código,Nombre,Marca,Activo\n"
        "MASS-0,Activo 0,GENERAL,No\n"
        "MASS-1,Activo 1,GENERAL,No\n"
    )
    res = _post(client, body)
    assert res.status_code == 400, res.text
    assert "50%" in res.json()["detail"]

    session.expire_all()
    actives = session.exec(
        select(Product).where(Product.code.in_(["MASS-0", "MASS-1"]))
    ).all()
    assert all(part.is_active for part in actives)


def test_import_rejects_non_finite_numbers(client, session):
    body = (
        "Código,Nombre,Precio Venta (USD),Costo (USD),IVA (%)\n"
        "NAN-1,Precio NaN,nan,1.0,16\n"
        "INF-1,Costo Inf,10.0,inf,16\n"
        "NINF-1,IVA -Inf,10.0,1.0,-inf\n"
    )
    res = _post(client, body)
    assert res.status_code == 200, res.text
    data = res.json()
    assert data["created_count"] == 0
    assert data["skipped_count"] == 3
    assert len(data["errors"]) == 3
    assert session.exec(
        select(Product).where(Product.code.in_(["NAN-1", "INF-1", "NINF-1"]))
    ).all() == []
