from decimal import Decimal
from sqlmodel import Session, select
from app.models import Product


def _form(**over):
    base = {
        "code": "TEST-SKU-1", "name": "测试件", "brand": "GENERAL",
        "category": "Test", "stock": 10, "price": "100.00",
        "cost_price": "60.00", "tax_rate": "0.16",
    }
    base.update(over)
    return base


def test_create_part_success(concurrent_client, concurrent_engine):
    res = concurrent_client.post("/api/parts/json", json=_form())
    assert res.status_code == 200, res.text
    assert res.json()["status"] == "success"

    with Session(concurrent_engine) as s:
        p = s.exec(select(Product).where(Product.code == "TEST-SKU-1")).first()
        assert p is not None
        assert p.stock == 10
        assert p.price == 100.0
        assert p.cost_price == 60.0
        assert p.tax_rate == 0.16


def test_create_part_duplicate_code_brand(concurrent_client):
    res1 = concurrent_client.post("/api/parts/json", json=_form(code="DUP-编码"))
    assert res1.status_code == 200

    res2 = concurrent_client.post("/api/parts/json", json=_form(code="DUP-编码"))
    assert res2.status_code == 409


def test_create_part_missing_field(concurrent_client):
    res = concurrent_client.post("/api/parts/json", json={"code": "X"})
    assert res.status_code == 422
