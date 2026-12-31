"""Pago Móvil 参考号本地防重与人工核验（不接银行接口）。"""

from decimal import Decimal
from types import SimpleNamespace

import pytest
from sqlmodel import select

from app.models import AuditLog, Order, Product
from app.routers import pos_orders as pos_router


REF = "PM-1234 5678"


def _payload(
    reference=REF,
    *,
    verified=True,
    pago_movil_bs=400.0,
    request_id=None,
):
    body = {
        "client_name": "Cliente General",
        "payment_method": "Pago_Movil" if pago_movil_bs > 0 else "Pago_Mixto",
        "sale_mode": "detal",
        "payment_reference": reference,
        "pago_movil_verified": verified,
        "payment_splits": {
            "cashUsd": 0,
            "cardPos": 0,
            "pagoMovil": pago_movil_bs,
            "cashBs": 0,
        },
        "items": [
            {
                "code": "TEST-PM-001",
                "name": "Pago Movil test",
                "brand": "GENERAL",
                "quantity": 1,
                "price": 10.0,
            }
        ],
    }
    if request_id:
        body["request_id"] = request_id
    return body


def _setup(session, monkeypatch):
    product = Product(
        code="TEST-PM-001",
        name="Pago Movil test",
        brand="GENERAL",
        stock=10,
        price=10.0,
        cost_price=1.0,
        tax_rate=0.0,
    )
    session.add(product)
    session.commit()
    monkeypatch.setattr(
        pos_router.fx,
        "get_effective_rate",
        lambda session=None, force_refresh=False: SimpleNamespace(
            rate=Decimal("40.0000"), stale=False
        ),
    )


def _orders(session):
    session.expire_all()
    return session.exec(select(Order).order_by(Order.id)).all()


def test_pago_movil_requires_reference(client, session, monkeypatch):
    _setup(session, monkeypatch)

    response = client.post("/api/pos/orders", json=_payload(""))
    assert response.status_code == 400, response.text
    assert response.json()["detail"]["code"] == "PAGO_MOVIL_REFERENCE_REQUIRED"
    assert _orders(session) == []


def test_pago_movil_rejects_invalid_reference(client, session, monkeypatch):
    _setup(session, monkeypatch)

    response = client.post("/api/pos/orders", json=_payload("ab"))
    assert response.status_code == 400, response.text
    assert response.json()["detail"]["code"] == "PAGO_MOVIL_REFERENCE_INVALID"
    assert _orders(session) == []


def test_pago_movil_requires_manual_verification(client, session, monkeypatch):
    _setup(session, monkeypatch)

    response = client.post(
        "/api/pos/orders", json=_payload(verified=False)
    )
    assert response.status_code == 400, response.text
    assert response.json()["detail"]["code"] == "PAGO_MOVIL_VERIFICATION_REQUIRED"
    assert _orders(session) == []


def test_pago_movil_saves_normalized_reference_and_verification(
    client, session, monkeypatch
):
    _setup(session, monkeypatch)

    response = client.post("/api/pos/orders", json=_payload("  pm-1234 5678  "))
    assert response.status_code == 200, response.text
    data = response.json()
    assert data["payment_reference"] == "pm-1234 5678"
    assert data["pago_movil_reference"] == "PM12345678"
    assert data["pago_movil_verified"] is True
    assert data["pago_movil_verified_by"]
    assert data["pago_movil_verified_at"]
    assert data["pago_movil_amount_bs"] == 400.0

    orders = _orders(session)
    assert len(orders) == 1
    order = orders[0]
    assert order.payment_reference == "pm-1234 5678"
    assert order.pago_movil_reference_norm == "PM12345678"
    assert order.pago_movil_amount_bs == 400.0
    assert order.pago_movil_verified is True
    assert order.pago_movil_verified_by == data["pago_movil_verified_by"]
    assert order.pago_movil_verified_at is not None

    audit = session.exec(
        select(AuditLog).where(AuditLog.action == "POS_PAGO_MOVIL_VERIFIED")
    ).all()
    assert len(audit) == 1
    assert "PM12345678" in audit[0].details


def test_duplicate_pago_movil_reference_rejected_even_with_different_format(
    client, session, monkeypatch
):
    _setup(session, monkeypatch)

    first = client.post("/api/pos/orders", json=_payload(REF))
    assert first.status_code == 200, first.text
    first_order_no = first.json()["order_no"]

    # 不同分隔/大小写，标准化后仍是同一参考号。
    second = client.post("/api/pos/orders", json=_payload("pm12345678"))
    assert second.status_code == 409, second.text
    detail = second.json()["detail"]
    assert detail["code"] == "PAGO_MOVIL_REFERENCE_DUPLICATE"
    assert detail["order_no"] == first_order_no
    assert first_order_no in detail["message"]

    # 第二次被拒不能扣库存或落单。
    orders = _orders(session)
    assert len(orders) == 1
    product = session.exec(select(Product).where(Product.code == "TEST-PM-001")).first()
    assert product.stock == 9


def test_idempotent_retry_of_same_pago_movil_order_replays_not_duplicate(
    client, session, monkeypatch
):
    _setup(session, monkeypatch)

    first = client.post(
        "/api/pos/orders", json=_payload(REF, request_id="pm-idem-001")
    )
    retry = client.post(
        "/api/pos/orders", json=_payload(REF, request_id="pm-idem-001")
    )
    assert first.status_code == 200, first.text
    assert retry.status_code == 200, retry.text
    assert retry.json()["idempotent"] is True
    assert retry.json()["order_no"] == first.json()["order_no"]
    assert len(_orders(session)) == 1


def test_check_reference_endpoint_reports_invalid_unused_and_duplicate(
    client, session, monkeypatch
):
    _setup(session, monkeypatch)

    empty = client.get("/api/pos/pago-movil/check-reference", params={"reference": ""})
    assert empty.status_code == 200, empty.text
    assert empty.json()["valid"] is False
    assert empty.json()["code"] == "PAGO_MOVIL_REFERENCE_REQUIRED"

    invalid = client.get(
        "/api/pos/pago-movil/check-reference", params={"reference": "ab"}
    )
    assert invalid.status_code == 200, invalid.text
    assert invalid.json()["valid"] is False
    assert invalid.json()["code"] == "PAGO_MOVIL_REFERENCE_INVALID"

    unused = client.get(
        "/api/pos/pago-movil/check-reference", params={"reference": REF}
    )
    assert unused.status_code == 200, unused.text
    assert unused.json()["valid"] is True
    assert unused.json()["duplicate"] is False
    assert unused.json()["normalized"] == "PM12345678"

    created = client.post("/api/pos/orders", json=_payload(REF))
    assert created.status_code == 200, created.text

    duplicate = client.get(
        "/api/pos/pago-movil/check-reference", params={"reference": "pm12345678"}
    )
    assert duplicate.status_code == 200, duplicate.text
    body = duplicate.json()
    assert body["valid"] is True
    assert body["duplicate"] is True
    assert body["order"]["order_no"] == created.json()["order_no"]
    assert body["order"]["pago_movil_verified"] is True


def test_non_pago_movil_payment_keeps_reference_optional_and_unverified(
    client, session, monkeypatch
):
    _setup(session, monkeypatch)

    response = client.post(
        "/api/pos/orders",
        json={
            "client_name": "Cliente General",
            "payment_method": "Card_POS",
            "sale_mode": "detal",
            "payment_reference": "",
            "payment_splits": {"cardPos": 400.0},
            "items": [
                {
                    "code": "TEST-PM-001",
                    "name": "Pago Movil test",
                    "brand": "GENERAL",
                    "quantity": 1,
                    "price": 10.0,
                }
            ],
        },
    )
    assert response.status_code == 200, response.text
    data = response.json()
    assert data["pago_movil_reference"] is None
    assert data["pago_movil_verified"] is False
    assert data["pago_movil_verified_at"] is None
    order = _orders(session)[0]
    assert order.payment_reference is None
    assert order.pago_movil_reference_norm is None
    assert order.pago_movil_verified is False


@pytest.fixture(autouse=True)
def _open_drawer(request):
    if request.node.get_closest_marker("no_drawer"):
        return
    from tests.shift_helpers import open_cash_shift

    open_cash_shift(request.getfixturevalue("client"))
