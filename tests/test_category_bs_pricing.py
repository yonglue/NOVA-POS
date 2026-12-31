"""分类级 Bs 汇率与取整：规则校验、分类接口、结账 total_bs 与 Bs 收款结算。"""

from decimal import Decimal
from types import SimpleNamespace

from app.models import Category, Product
from app.services import bs_pricing


def test_round_bs_and_usd_to_bs():
    assert bs_pricing.round_bs(Decimal("123.456"), 0) == Decimal("123.46")
    assert bs_pricing.round_bs(Decimal("99.5"), 1) == Decimal("100.00")
    assert bs_pricing.round_bs(Decimal("1234.4"), 10) == Decimal("1230.00")
    assert bs_pricing.usd_to_bs(Decimal("1.99"), Decimal("50"), 1) == Decimal("100.00")
    # 非法步长与汇率
    for bad in (3, 2.5, -1, "x"):
        try:
            bs_pricing.normalize_rounding_step(bad)
        except ValueError:
            pass
        else:
            raise AssertionError(f"step {bad!r} should be rejected")
    assert bs_pricing.normalize_rounding_step("0.5") == 0.5
    assert bs_pricing.normalize_exchange_rate(0) == 0
    assert bs_pricing.normalize_exchange_rate("52.5") == 52.5


def test_category_bs_rules_crud_and_rules_endpoint(client, session):
    created = client.post(
        "/api/categories",
        json={"name": "Bebidas frias", "exchange_rate": 52.5, "bs_rounding_step": 1},
    )
    assert created.status_code == 200, created.text
    body = created.json()
    assert body["exchange_rate"] == 52.5
    assert body["bs_rounding_step"] == 1.0

    # 非法取整步长被拒绝
    bad = client.put(
        f"/api/categories/{body['id']}",
        json={"name": "Bebidas frias", "bs_rounding_step": 3},
    )
    assert bad.status_code == 400

    updated = client.put(
        f"/api/categories/{body['id']}",
        json={"name": "Bebidas frias", "exchange_rate": 0, "bs_rounding_step": 0.5},
    )
    assert updated.status_code == 200, updated.text
    assert updated.json()["exchange_rate"] == 0
    assert updated.json()["bs_rounding_step"] == 0.5

    rules = client.get("/api/categories/bs-rules")
    assert rules.status_code == 200, rules.text
    entry = rules.json()["categories"]["Bebidas frias"]
    assert entry == {"exchange_rate": 0.0, "rounding_step": 0.5}

    listing = client.get("/api/categories").json()
    row = next(c for c in listing if c["name"] == "Bebidas frias")
    assert row["bs_rounding_step"] == 0.5


def test_checkout_total_bs_uses_category_rate_and_rounding(client, session, monkeypatch):
    monkeypatch.setattr(
        "app.routers.pos_orders.fx.get_effective_rate",
        lambda session=None, force_refresh=False: SimpleNamespace(
            rate=Decimal("100"), stale=False
        ),
    )
    session.add(Category(name="Bebidas", exchange_rate=50.0, bs_rounding_step=1.0))
    session.add(
        Product(
            code="BS-BEBIDA",
            name="Refresco",
            brand="GENERAL",
            category="Bebidas",
            stock=10,
            price=1.99,
            cost_price=1.0,
            tax_rate=0.0,
        )
    )
    session.add(
        Product(
            code="BS-GEN",
            name="Articulo general",
            brand="GENERAL",
            category="General",
            stock=10,
            price=10.0,
            cost_price=5.0,
            tax_rate=0.0,
        )
    )
    session.commit()

    payload = {
        "client_name": "Cliente general",
        "payment_method": "Cash_Bs",
        "payment_splits": {
            "cashUsd": 0,
            "cardPos": 0,
            "biopago": 0,
            "pagoMovil": 0,
            "cashBs": 1100,
        },
        "items": [
            {
                "code": "BS-BEBIDA",
                "name": "Refresco",
                "brand": "GENERAL",
                "quantity": 1,
                "price": 1.99,
            },
            {
                "code": "BS-GEN",
                "name": "Articulo general",
                "brand": "GENERAL",
                "quantity": 1,
                "price": 10.0,
            },
        ],
    }
    from tests.shift_helpers import open_cash_shift

    open_cash_shift(client)
    res = client.post("/api/pos/orders", json=payload)
    assert res.status_code == 200, res.text
    data = res.json()
    # 饮料：1.99 × 50 = 99.5 → 取整到 1 = 100；通用：10 × 100 = 1000；合计 1100
    assert abs(data["total_bs"] - 1100.0) < 0.001, data
    assert abs(data["total_usd"] - 11.99) < 0.001, data
    # 按屏幕 Bs 总额 1100 用 Bs 现金付款应恰好结清
    assert data["payment_status"] == "PAID", data
    assert abs(data["paid_amount_usd"] - 11.99) < 0.02, data
    # 订单仍记录全局 BCV 汇率作为审计快照
    assert abs(data["bcv_rate"] - 100.0) < 0.001, data

    # 少付 1 Bs（1099）必须仍有欠款/被拒（零售不允许挂账）
    short_payload = dict(payload, payment_splits={**payload["payment_splits"], "cashBs": 1099})
    short = client.post("/api/pos/orders", json=short_payload)
    assert short.status_code == 400, short.text