"""补货建议纯规则：安全库存、目标库存与成本价估算。"""

from decimal import Decimal
from types import SimpleNamespace

from app.services.procurement_suggestions import build_suggestions, suggested_quantity


def _product(**overrides):
    base = dict(
        id=1,
        code="A-1",
        name="Filtro",
        brand="GENERAL",
        category="Motor",
        stock=2,
        min_stock=5,
        price=10.0,
        cost_price=6.0,
    )
    base.update(overrides)
    return SimpleNamespace(**base)


def test_uses_min_stock_and_doubles_it():
    quantity = suggested_quantity(_product(stock=2, min_stock=5))

    # 目标 = max(5*2, 2+20) = 22，补 20
    assert quantity == 20


def test_falls_back_to_threshold_when_min_stock_missing():
    quantity = suggested_quantity(_product(stock=1, min_stock=0), threshold=3)

    # 目标 = max(3*2, 1+20) = 21，补 20
    assert quantity == 20


def test_no_suggestion_above_safe_stock():
    assert suggested_quantity(_product(stock=10, min_stock=5)) == 0


def test_small_target_still_at_least_twenty():
    assert suggested_quantity(_product(stock=0, min_stock=1)) == 20


def test_build_suggestions_uses_cost_price_and_sorts_by_stock():
    products = [
        _product(id=1, stock=4, min_stock=5, cost_price=6.5, price=99),
        _product(id=2, stock=1, min_stock=5, cost_price=2, price=99),
        _product(id=3, stock=50, min_stock=5),
    ]

    rows = build_suggestions(products)

    assert [row["id"] for row in rows] == [2, 1]
    assert rows[0]["suggested_qty"] == 20
    assert rows[0]["cost_price"] == 2.0
    assert rows[0]["estimated_cost"] == float(Decimal("2") * 20)
    # 预估金额只认成本价，绝不拿售价
    assert rows[0]["estimated_cost"] != float(Decimal(str(rows[0]["unit_price"])) * 20)
