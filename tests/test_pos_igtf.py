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


def _seed_igtf_product(session):
    from app.models import Product

    part = Product(
        code="IGTF-API-1",
        name="Producto IGTF",
        brand="GENERAL",
        stock=5,
        price=100.0,
        cost_price=50.0,
        tax_rate=0.0,
    )
    session.add(part)
    session.commit()


def _igtf_payload(**overrides):
    payload = {
        "client_name": "Consumidor final",
        "payment_method": "Cash_USD",
        "sale_mode": "detal",
        "document_kind": "INTERNAL_SALE",
        "payment_splits": {"cashUsd": 103},
        "items": [{
            "code": "IGTF-API-1",
            "name": "Producto IGTF",
            "brand": "GENERAL",
            "quantity": 1,
            "price": 100.0,
            "unit_code": "base",
        }],
    }
    payload.update(overrides)
    return payload


def test_internal_sale_never_charges_igtf(client, session):
    """内部销售/送货单不进入 IGTF；客户端硬塞 IGTF 也要被拒绝。"""
    _seed_igtf_product(session)

    res = client.post(
        "/api/pos/orders", json=_igtf_payload(igtf_amount=0)
    )
    assert res.status_code == 200, res.text
    data = res.json()
    assert data["igtf_amount_usd"] == 0.0
    assert data["total_usd"] == 100.0

    res = client.post(
        "/api/pos/orders", json=_igtf_payload(igtf_amount=3)
    )
    assert res.status_code == 400, res.text
    assert "IGTF" in res.text


def test_fiscal_invoice_charges_igtf(client, session, monkeypatch):
    """只有税控财政发票对现金美元计征 3% IGTF。"""
    import app.config as config

    from app.models import Client

    monkeypatch.setattr(config, "IGTF_RATE", 0.03)
    _seed_igtf_product(session)
    buyer = Client(name="Cliente IGTF", rif_or_cedula="J-12345678-9")
    session.add(buyer)
    session.commit()
    session.refresh(buyer)

    res = client.post(
        "/api/pos/orders",
        json=_igtf_payload(
            document_kind="FISCAL_INVOICE",
            igtf_amount=3,
            client_id=buyer.id,
            client_name=buyer.name,
            client_rif="J-12345678-9",
        ),
    )
    assert res.status_code == 200, res.text
    data = res.json()
    assert data["igtf_amount_usd"] == 3.0
    assert data["total_usd"] == 103.0


@pytest.fixture(autouse=True)
def _open_drawer(request):
    """4.12.0 起不再自动开班：这些用例都假定抽屉已开，先点钞开班。"""
    if request.node.get_closest_marker("no_drawer"):
        return
    from tests.shift_helpers import open_cash_shift

    if "concurrent_client" in request.fixturenames:
        open_cash_shift(request.getfixturevalue("concurrent_client"))
    else:
        open_cash_shift(request.getfixturevalue("client"))
