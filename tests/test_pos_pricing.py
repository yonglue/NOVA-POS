from decimal import Decimal
from types import SimpleNamespace

import pytest
from fastapi import HTTPException

from app.services.pos_pricing import (
    normalize_discount_percent,
    normalize_price_tier,
    pick_catalog_price,
)


def _part(**kwargs):
    defaults = {
        "price": 100.0,
        "mayorista_price": 80.0,
        "taller_price": 75.0,
        "mayor3_price": 0.0,
    }
    defaults.update(kwargs)
    return SimpleNamespace(**defaults)


def test_normalize_discount_percent_valid():
    assert normalize_discount_percent(None) == Decimal("0.00")
    assert normalize_discount_percent("") == Decimal("0.00")
    assert normalize_discount_percent("12.345") == Decimal("12.35")
    assert normalize_discount_percent(100) == Decimal("100.00")


@pytest.mark.parametrize("bad", [-0.01, 100.01, "abc", "NaN", "Infinity"])
def test_normalize_discount_percent_invalid(bad):
    with pytest.raises(HTTPException) as exc:
        normalize_discount_percent(bad)
    assert exc.value.status_code == 400


def test_normalize_price_tier_aliases():
    assert normalize_price_tier("mayorista") == "Mayor 1"
    assert normalize_price_tier("Mayor 2") == "Mayor 2"
    assert normalize_price_tier("taller") == "Mayor 2"
    assert normalize_price_tier("mayor3") == "Mayor 3"
    assert normalize_price_tier("unknown-tier") == "Normal"
    assert normalize_price_tier(None) == "Normal"


def test_pick_catalog_price_respects_mode_and_fallback():
    part = _part()
    assert pick_catalog_price(part, "Mayor 1", sale_mode="detal") == Decimal("100.0")
    assert pick_catalog_price(part, "Mayor 1", sale_mode="fiscal") == Decimal("100.0")
    assert pick_catalog_price(part, "Mayor 1", sale_mode="mayor") == Decimal("80.0")
    assert pick_catalog_price(part, "taller", sale_mode="mayor") == Decimal("75.0")
    # mayor3_price <= 0 falls back to retail
    assert pick_catalog_price(part, "Mayor 3", sale_mode="mayor") == Decimal("100.0")
    # explicit price_tier overrides client_type
    assert pick_catalog_price(part, "Mayor 1", sale_mode="mayor", price_tier="Mayor 2") == Decimal("75.0")
