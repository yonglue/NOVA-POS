"""商品补货线与最大库存：创建、更新、区间校验。"""

from sqlmodel import select

from app.models import Product


def _create_payload(**overrides):
    payload = {
        "code": "STK-1", "name": "Producto Stock", "brand": "GENERAL",
        "category": "Test", "stock": 0, "price": "10.00", "cost_price": "5.00",
        "tax_rate": "0.16", "bin_location": "", "cross_references": "",
        "base_unit": "Unidad", "packaging_unit": "Unidad", "packaging_qty": 1,
        "min_stock": 5, "max_stock": 50,
    }
    payload.update(overrides)
    return payload


def test_create_part_with_stock_range(client, session):
    res = client.post("/api/parts/json", json=_create_payload())
    assert res.status_code == 200, res.text

    part = session.exec(select(Product).where(Product.code == "STK-1")).first()
    assert part is not None
    assert part.min_stock == 5
    assert part.max_stock == 50


def test_create_part_without_max_stock_uses_default(client, session):
    """商品表单已移除 Stock máximo；只传补货线时仍能建档。"""
    payload = _create_payload(code="STK-NOMAX", min_stock=10000)
    payload.pop("max_stock")
    res = client.post("/api/parts/json", json=payload)
    assert res.status_code == 200, res.text

    part = session.exec(select(Product).where(Product.code == "STK-NOMAX")).first()
    assert part is not None
    assert part.min_stock == 10000
    assert part.max_stock == 9999


def test_create_part_rejects_inverted_stock_range(client):
    res = client.post("/api/parts/json", json=_create_payload(min_stock=80, max_stock=10))
    assert res.status_code == 400, res.text


def test_update_part_stock_range(client, session):
    assert client.post("/api/parts/json", json=_create_payload(code="STK-UPD")).status_code == 200
    part = session.exec(select(Product).where(Product.code == "STK-UPD")).first()

    payload = {
        "code": "STK-UPD", "name": "Producto Stock", "brand": "GENERAL",
        "category": "Test", "stock": float(part.stock), "price": "10.00",
        "tax_rate": "0.16", "bin_location": "", "cross_references": "",
        "base_unit": "Unidad", "packaging_unit": "Unidad", "packaging_qty": 1,
        "min_stock": 8, "max_stock": 80,
    }
    res = client.put(f"/api/parts/{part.id}/json", json=payload)
    assert res.status_code == 200, res.text

    session.refresh(part)
    assert part.min_stock == 8
    assert part.max_stock == 80


def test_update_part_rejects_inverted_range(client, session):
    assert client.post("/api/parts/json", json=_create_payload(code="STK-BAD")).status_code == 200
    part = session.exec(select(Product).where(Product.code == "STK-BAD")).first()

    payload = {
        "code": "STK-BAD", "name": "Producto Stock", "brand": "GENERAL",
        "category": "Test", "stock": float(part.stock), "price": "10.00",
        "tax_rate": "0.16", "min_stock": 100, "max_stock": 10,
    }
    res = client.put(f"/api/parts/{part.id}/json", json=payload)
    assert res.status_code == 400, res.text


def test_update_without_range_keeps_values(client, session):
    assert client.post("/api/parts/json", json=_create_payload(code="STK-KEEP")).status_code == 200
    part = session.exec(select(Product).where(Product.code == "STK-KEEP")).first()

    payload = {
        "code": "STK-KEEP", "name": "Renombrado", "brand": "GENERAL",
        "category": "Test", "stock": float(part.stock), "price": "12.00",
        "tax_rate": "0.16",
    }
    res = client.put(f"/api/parts/{part.id}/json", json=payload)
    assert res.status_code == 200, res.text
    session.refresh(part)
    assert part.min_stock == 5
    assert part.max_stock == 50
    assert part.name == "Renombrado"
