"""非现金收款必须落参考号：卡/Pago Móvil 没有参考号直接拒绝。"""

from decimal import Decimal
from types import SimpleNamespace

from sqlmodel import select

from app.models import Order, Product
from app.routers import pos as pos_router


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
                "oem": "TEST-REF-001",
                "name": "参考号测试件",
                "brand": "GENERAL",
                "quantity": 1,
                "price": 10.0,
            }
        ],
    }


def test_non_cash_payment_requires_reference(client, session, monkeypatch):
    part = Product(
        oem="TEST-REF-001",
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
        lambda: SimpleNamespace(rate=Decimal("40.0000"), stale=False),
    )

    rejected = client.post("/api/pos/orders", json=_payload(""))
    assert rejected.status_code == 400, rejected.text
    assert "referencia" in rejected.json()["detail"].lower()

    accepted = client.post("/api/pos/orders", json=_payload("CARD-E2E-001"))
    assert accepted.status_code == 200, accepted.text
    session.expire_all()
    order = session.exec(
        select(Order).where(Order.payment_reference == "CARD-E2E-001")
    ).first()
    assert order is not None
