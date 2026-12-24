"""电子支付参考号改为选填：不填可正常结账，填了要原样落库。"""

import pytest
from decimal import Decimal
from types import SimpleNamespace

from sqlmodel import select

from app.models import Order, Product
from app.routers import pos_orders as pos_router


def _payload(reference=""):
    return {
        "client_name": "Cliente General",
        "payment_method": "Pago_Mixto",
        "sale_mode": "detal",
        "payment_reference": reference,
        "payment_splits": {
            "cashUsd": 0,
            "cardPos": 400,
            "pagoMovil": 0,
            "cashBs": 0,
        },
        "items": [
            {
                "code": "TEST-REF-001",
                "name": "参考号测试件",
                "brand": "GENERAL",
                "quantity": 1,
                "price": 10.0,
            }
        ],
    }


def _setup(session, monkeypatch):
    part = Product(
        code="TEST-REF-001",
        name="参考号测试件",
        brand="GENERAL",
        stock=10,
        price=10.0,
        cost_price=1.0,
        tax_rate=0.0,
    )
    session.add(part)
    session.commit()
    monkeypatch.setattr(
        pos_router.fx,
        "get_effective_rate",
        lambda session=None, force_refresh=False: SimpleNamespace(
            rate=Decimal("40.0000"), stale=False
        ),
    )


def test_non_cash_payment_allows_missing_reference(client, session, monkeypatch):
    _setup(session, monkeypatch)

    response = client.post("/api/pos/orders", json=_payload(""))
    assert response.status_code == 200, response.text

    session.expire_all()
    order = session.exec(select(Order).order_by(Order.id.desc())).first()
    assert order is not None
    assert order.payment_reference is None


def test_non_cash_payment_keeps_reference_when_provided(client, session, monkeypatch):
    _setup(session, monkeypatch)

    response = client.post("/api/pos/orders", json=_payload("CARD-E2E-001"))
    assert response.status_code == 200, response.text

    session.expire_all()
    order = session.exec(
        select(Order).where(Order.payment_reference == "CARD-E2E-001")
    ).first()
    assert order is not None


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
