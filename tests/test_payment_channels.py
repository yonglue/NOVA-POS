"""固定内置 Cashea 支付渠道：只读接口、结账校验与班次汇总口径。"""

from decimal import Decimal
from types import SimpleNamespace

import pytest
from sqlmodel import select

from app.models import Order, PaymentChannel, Product
from app.routers import pos_orders as pos_router


ITEM = {
    "code": "TEST-CH-001",
    "name": "Canal personalizado",
    "brand": "GENERAL",
    "quantity": 1,
    "price": 10.0,
}


def _setup(session, monkeypatch):
    product = Product(
        code="TEST-CH-001",
        name="Canal personalizado",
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


def _cashea(client):
    response = client.get("/api/payment-channels")
    assert response.status_code == 200, response.text
    items = response.json()["items"]
    assert len(items) == 1
    return items[0]


def _order_payload(split_key, amount_bs=400.0, reference="", **extra):
    return {
        "client_name": "Cliente General",
        "payment_method": "Pago_Mixto",
        "sale_mode": "detal",
        "payment_reference": reference,
        "payment_splits": {split_key: amount_bs},
        "items": [ITEM],
        **extra,
    }


@pytest.fixture(autouse=True)
def _open_drawer(request):
    from tests.shift_helpers import open_cash_shift

    open_cash_shift(request.getfixturevalue("client"))


def test_payment_channels_endpoint_is_readonly_builtin_cashea(client, session):
    channel = _cashea(client)
    assert channel["name"] == "Cashea"
    assert channel["currency"] == "Bs"
    assert channel["requires_reference"] is True
    assert channel["is_active"] is True
    assert channel["split_key"] == f"custom_{channel['id']}"

    # 不再开放后台新增/编辑/停用
    created = client.post("/api/payment-channels", json={"name": "Zinli"})
    assert created.status_code != 200
    updated = client.put(
        f"/api/payment-channels/{channel['id']}",
        json={"name": "Otra", "is_active": False},
    )
    assert updated.status_code != 200

    # 即使库里曾被改名/停用，读取时也会收敛回固定内置口径
    channel_id = channel["id"]
    session.expire_all()
    row = session.get(PaymentChannel, channel_id)
    row.is_active = False
    row.requires_reference = False
    session.add(row)
    session.commit()
    refreshed = _cashea(client)
    assert refreshed["id"] == channel_id
    assert refreshed["name"] == "Cashea"
    assert refreshed["is_active"] is True
    assert refreshed["requires_reference"] is True


def test_pure_cashea_order_uses_name_and_saves_snapshot(client, session, monkeypatch):
    _setup(session, monkeypatch)
    channel = _cashea(client)
    key = channel["split_key"]

    response = client.post(
        "/api/pos/orders",
        json=_order_payload(key, 400.0, reference="CAS-0001"),
    )
    assert response.status_code == 200, response.text
    data = response.json()
    assert data["custom_payment_channels"] == {key: "Cashea"}

    session.expire_all()
    order = session.exec(select(Order)).one()
    assert order.payment_method == "Cashea"
    assert order.paid_amount_usd == 10.0
    assert order.payment_status == "PAID"
    assert order.custom_payment_labels == f'{{"{key}": "Cashea"}}'

    current = client.get("/api/pos/shifts/current")
    assert current.status_code == 200, current.text
    summary = current.json()["summary"]
    drawer = summary["expected_cash_drawer"]
    assert drawer["other"] == 10.0
    assert drawer["cashUsd"] == 0.0
    assert drawer["cashBs"] == 0.0
    assert summary["summary"]["expected_total_usd"] == 10.0


def test_cashea_requires_reference_always(client, session, monkeypatch):
    _setup(session, monkeypatch)
    channel = _cashea(client)

    response = client.post(
        "/api/pos/orders",
        json=_order_payload(channel["split_key"], 400.0, reference=""),
    )
    assert response.status_code == 400, response.text
    detail = response.json()["detail"]
    assert detail["code"] == "PAYMENT_CHANNEL_REFERENCE_REQUIRED"
    assert detail["message"] == "Indique la referencia para el canal seleccionado."
    session.expire_all()
    assert session.exec(select(Order)).all() == []


def test_mixed_cashea_plus_cash_and_unknown_channel_rejected(client, session, monkeypatch):
    _setup(session, monkeypatch)
    channel = _cashea(client)

    mixed = client.post(
        "/api/pos/orders",
        json={
            "client_name": "Cliente General",
            "payment_method": "Pago_Mixto",
            "sale_mode": "detal",
            "payment_reference": "CAS-MIX-01",
            "payment_splits": {channel["split_key"]: 200.0, "cashBs": 200.0},
            "items": [ITEM],
        },
    )
    assert mixed.status_code == 200, mixed.text
    assert mixed.json()["custom_payment_channels"] == {
        channel["split_key"]: "Cashea"
    }
    session.expire_all()
    mixed_order = session.exec(
        select(Order).where(Order.order_no == mixed.json()["order_no"])
    ).one()
    assert mixed_order.payment_method == "Pago_Mixto"

    unknown = client.post(
        "/api/pos/orders",
        json=_order_payload("custom_99999", 400.0, reference="CAS-999"),
    )
    assert unknown.status_code == 400, unknown.text
    assert unknown.json()["detail"]["code"] == "PAYMENT_CHANNEL_NOT_FOUND"
    session.expire_all()
    assert len(session.exec(select(Order)).all()) == 1


def test_legacy_inactive_cashea_still_syncs_queued_offline_order(client, session, monkeypatch):
    _setup(session, monkeypatch)
    channel = _cashea(client)
    session.expire_all()
    row = session.get(PaymentChannel, channel["id"])
    row.is_active = False
    session.add(row)
    session.commit()

    synced = client.post(
        "/api/pos/orders",
        json=_order_payload(channel["split_key"], 400.0, reference="CAS-OFF-1"),
    )
    assert synced.status_code == 200, synced.text
    session.expire_all()
    synced_order = session.exec(
        select(Order).where(Order.order_no == synced.json()["order_no"])
    ).one()
    assert synced_order.payment_method == "Cashea"


def test_ensure_builtin_cashea_uses_caller_transaction(session):
    """默认不提交：收银事务回滚时，临时补齐的 Cashea 一起回滚。"""
    from sqlmodel import Session
    from app.services.payment_channels import ensure_builtin_cashea_channel

    marker = PaymentChannel(name="NoCommit-Marker", currency="Bs")
    session.add(marker)
    session.flush()
    ensure_builtin_cashea_channel(session)
    assert session.exec(
        select(PaymentChannel).where(
            PaymentChannel.name == "NoCommit-Marker"
        )
    ).first() is not None
    session.rollback()

    with Session(session.get_bind()) as fresh:
        assert fresh.exec(
            select(PaymentChannel).where(
                PaymentChannel.name == "NoCommit-Marker"
            )
        ).first() is None
