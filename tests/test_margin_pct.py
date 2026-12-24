from app.deps import Actor
from app.models import Product
from app.services.data_visibility import serialize_product
from app.services.margin import markup_pct, gross_profit_usd
from app.services.report_analysis import _margin


def test_markup_pct_is_cost_basis():
    assert markup_pct(20, 10) == 100.0
    assert markup_pct(5, 10) == -50.0


def test_missing_cost_returns_none_not_infinite_markup():
    assert markup_pct(20, 0) is None
    assert markup_pct(0, 10) is None
    assert gross_profit_usd(20, 0) is None
    assert _margin(20, 0) is None


def test_serialize_product_keeps_profit_and_markup_consistent():
    actor = Actor(username="admin", role="super_admin", permissions=["*"])

    normal = serialize_product(Product(code="T1", name="Normal", price=20, cost_price=10), actor)
    assert normal["profit_usd"] == 10.0
    assert normal["profit_margin_pct"] == 100.0

    missing_cost = serialize_product(Product(code="T2", name="No cost", price=20, cost_price=0), actor)
    assert missing_cost["profit_usd"] is None
    assert missing_cost["profit_margin_pct"] is None
