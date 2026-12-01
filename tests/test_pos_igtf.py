from decimal import Decimal

import pytest
from fastapi import HTTPException

from app.services import pos_checkout


def test_igtf_is_three_percent_of_foreign_cash_portion():
    assert pos_checkout.calculate_igtf(
        Decimal("100.00"), "Cash_USD", {"cashUsd": 100}, rate=Decimal("0.03")
    ) == Decimal("3.00")
    # 客户多付美元，税基仍然只到商品净额，不按找零前的现金全额计税。
    assert pos_checkout.calculate_igtf(
        Decimal("100.00"), "Cash_USD", {"cashUsd": 1000}, rate=Decimal("0.03")
    ) == Decimal("3.00")


def test_igtf_does_not_tax_bolivares_or_mixed_non_usd():
    assert pos_checkout.calculate_igtf(
        Decimal("100.00"), "Cash_Bs", {"cashBs": 9000}, rate=Decimal("0.03")
    ) == Decimal("0.00")
    assert pos_checkout.calculate_igtf(
        Decimal("100.00"), "Pago_Mixto", {"cashUsd": 0, "cashBs": 9000}, rate=Decimal("0.03")
    ) == Decimal("0.00")


def test_igtf_without_splits_treats_cash_usd_as_full_payment():
    assert pos_checkout.calculate_igtf(
        Decimal("50.00"), "Cash_USD", None, rate=Decimal("0.03")
    ) == Decimal("1.50")


def test_igtf_client_value_must_match_server_calculation():
    with pytest.raises(HTTPException):
        pos_checkout.validate_igtf(Decimal("0.00"), Decimal("3.00"))
    assert pos_checkout.validate_igtf(Decimal("3.00"), Decimal("3.00")) == Decimal("3.00")


def test_pos_order_rejects_client_modified_igtf(
    client, session, monkeypatch
):
    import app.config as config
    from app.models import Product

    monkeypatch.setattr(config, "IGTF_RATE", 0.03)
    part = Product(
        oem="IGTF-API-1",
        name="Producto IGTF",
        brand="GENERAL",
        stock=5,
        price=100.0,
        cost_price=50.0,
        tax_rate=0.0,
    )
    session.add(part)
    session.commit()

    base = {
        "client_name": "Consumidor final",
        "payment_method": "Cash_USD",
        "sale_mode": "detal",
        "payment_splits": {"cashUsd": 103},
        "items": [{
            "oem": "IGTF-API-1",
            "name": "Producto IGTF",
            "brand": "GENERAL",
            "quantity": 1,
            "price": 100.0,
            "unit_code": "base",
        }],
    }
    res = client.post("/api/pos/orders", json={**base, "igtf_amount": 0})
    assert res.status_code == 400, res.text
    assert "IGTF" in res.text

    res = client.post("/api/pos/orders", json={**base, "igtf_amount": 3})
    assert res.status_code == 200, res.text
    data = res.json()
    assert data["igtf_amount_usd"] == 3.0
    assert data["total_usd"] == 103.0
