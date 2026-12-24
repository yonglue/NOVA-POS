"""四档价格：档位归一、取价回退、收银手选档落库。"""

import pytest
from sqlmodel import Session, select

from app.models import OrderItem, Product
from app.services.pos_checkout import normalize_price_tier, pick_catalog_price


@pytest.fixture(autouse=True)
def _open_drawer(request):
    """结账用例需要已点钞开班的抽屉；纯单元测试直接跳过。"""
    if "concurrent_client" not in request.fixturenames:
        return
    from tests.shift_helpers import open_cash_shift

    open_cash_shift(request.getfixturevalue("concurrent_client"))


def _part(**overrides):
    values = dict(
        code="TIER-TEST",
        name="Producto con tarifas",
        brand="GENERAL",
        stock=10,
        price=100.0,
        cost_price=50.0,
        tax_rate=0.16,
        mayorista_price=90.0,
        mayor2_price=80.0,
        mayor3_price=70.0,
    )
    values.update(overrides)
    return Product(**values)


def test_normalize_price_tier_accepts_legacy_values():
    assert normalize_price_tier("Regular") == "Normal"
    assert normalize_price_tier("Mayorista") == "Mayor 1"
    assert normalize_price_tier("Especial") == "Mayor 2"
    assert normalize_price_tier("Mayor 2") == "Mayor 2"
    assert normalize_price_tier("Mayor 3") == "Mayor 3"
    assert normalize_price_tier(None) == "Normal"


def test_pick_catalog_price_four_tiers():
    part = _part()
    assert pick_catalog_price(part, "Normal") == 100.0
    assert pick_catalog_price(part, "Mayor 1") == 90.0
    assert pick_catalog_price(part, "Mayor 2") == 80.0
    assert pick_catalog_price(part, "Mayor 3") == 70.0
    # 明细行手选档优先于客户类型
    assert pick_catalog_price(part, "Normal", price_tier="Mayor 3") == 70.0


def test_pick_catalog_price_falls_back_to_retail_when_tier_is_zero():
    part = _part(mayor3_price=0)
    assert pick_catalog_price(part, "Mayor 3") == 100.0


def _payload(
    code: str,
    price: float,
    price_tier: str | None = None,
    sale_mode: str = "detal",
):
    item = {
        "code": code,
        "name": "Producto con tarifas",
        "brand": "GENERAL",
        "quantity": 1,
        "price": price,
    }
    if price_tier:
        item["price_tier"] = price_tier
    return {
        "client_name": "Cliente General",
        "sale_mode": sale_mode,
        "items": [item],
        "payment_method": "Cash_USD",
        "bcv_rate": 100.0,
        "igtf_amount": 0.0,
        "payment_splits": None,
    }


def test_checkout_uses_manual_price_tier_and_records_it(concurrent_client, concurrent_engine):
    with Session(concurrent_engine) as s:
        s.add(_part(code="TIER-M3"))
        s.commit()

    res = concurrent_client.post(
        "/api/pos/orders",
        json=_payload("TIER-M3", 70.0, "Mayor 3", sale_mode="mayor"),
    )
    assert res.status_code == 200, res.text

    with Session(concurrent_engine) as s:
        order_id = res.json()["order_id"]
        line = s.exec(select(OrderItem).where(OrderItem.order_id == order_id)).first()
        assert line is not None
        assert line.price_tier == "Mayor 3"
        assert abs(line.catalog_price_usd - 70.0) < 0.01


def test_checkout_detal_ignores_manual_tier(concurrent_client, concurrent_engine):
    """Detal 只能 Normal；即使客户端伪造 Mayor 3，也按零售价并记 Normal。"""
    with Session(concurrent_engine) as s:
        s.add(_part(code="TIER-DETAL"))
        s.commit()

    res = concurrent_client.post(
        "/api/pos/orders",
        json=_payload("TIER-DETAL", 100.0, "Mayor 3", sale_mode="detal"),
    )
    assert res.status_code == 200, res.text

    with Session(concurrent_engine) as s:
        order_id = res.json()["order_id"]
        line = s.exec(select(OrderItem).where(OrderItem.order_id == order_id)).first()
        assert line is not None
        assert line.price_tier == "Normal"
        assert abs(line.catalog_price_usd - 100.0) < 0.01
        assert abs(line.price_usd - 100.0) < 0.01


def test_checkout_manual_tier_price_mismatch_requires_approval(
    concurrent_client, concurrent_engine
):
    with Session(concurrent_engine) as s:
        s.add(_part(code="TIER-MISMATCH"))
        s.commit()

    # 选 Mayor 3 却按 Normal 100 收款 = 手工改价，必须管理员授权
    res = concurrent_client.post(
        "/api/pos/orders",
        json=_payload("TIER-MISMATCH", 100.0, "Mayor 3", sale_mode="mayor"),
    )
    assert res.status_code == 403, res.text
    assert res.json()["detail"]["code"] == "PRICE_APPROVAL_REQUIRED"
