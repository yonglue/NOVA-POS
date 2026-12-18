"""每日 BCV 锁定汇率、未付单据接口与混合支付币种口径。"""

from decimal import Decimal

import pytest
from sqlmodel import Session, select

from app.models import Client, DailyExchangeRate, Order
from app.services import fx


@pytest.fixture(autouse=True)
def _reset_fx_cache():
    fx.invalidate_rate_cache()
    yield
    fx.invalidate_rate_cache()


@pytest.mark.no_drawer
def test_bcv_rate_locks_one_row_per_day(
    concurrent_client, concurrent_engine, monkeypatch
):
    monkeypatch.setattr(fx, "fetch_official_rate", lambda: 100.0)

    first = concurrent_client.get("/api/settings/bcv-rate").json()
    assert first["rate"] == 100.0
    assert first["locked"] is True
    assert first["source"] == "official"
    assert first["lock_date"] == fx.now_ve().strftime("%Y-%m-%d")

    # 同一天官网变成 120：自动刷新不得改当日锁定值。
    monkeypatch.setattr(fx, "fetch_official_rate", lambda: 120.0)
    fx.invalidate_rate_cache()
    second = concurrent_client.get("/api/settings/bcv-rate").json()
    assert second["rate"] == 100.0
    assert second["locked"] is True

    with Session(concurrent_engine) as session:
        rows = session.exec(select(DailyExchangeRate)).all()
        assert len(rows) == 1
        assert rows[0].rate == 100.0
        assert rows[0].kind == "bcv"
        assert rows[0].source == "official"


@pytest.mark.no_drawer
def test_bcv_reference_rate_is_display_only_until_next_day(
    concurrent_client, concurrent_engine, monkeypatch
):
    monkeypatch.setattr(fx, "fetch_official_rate", lambda: 100.0)
    first = concurrent_client.get("/api/settings/bcv-rate").json()
    assert first["rate"] == 100.0
    assert first["locked"] is True
    assert first["reference_rate"] is None

    # 同一天官网更新到 120：只刷新参考值，当日开单与锁定行保持 100。
    monkeypatch.setattr(fx, "fetch_official_rate", lambda: 120.0)
    refreshed = concurrent_client.get(
        "/api/settings/bcv-rate?force_refresh=true"
    ).json()
    assert refreshed["rate"] == 100.0
    assert refreshed["locked"] is True
    assert refreshed["reference_rate"] == 120.0

    amount, snapshot = fx.to_usd(1200, "BS")
    assert amount == Decimal("12.00")
    assert snapshot.rate == Decimal("100.0000")

    with Session(concurrent_engine) as session:
        rows = session.exec(select(DailyExchangeRate)).all()
        assert len(rows) == 1
        assert rows[0].rate == 100.0

    # 次日：旧日缓存失效，第一次取价锁定新一天的 120，参考值转为正式汇率。
    monkeypatch.setattr(fx, "_today_key", lambda: "2099-01-02")
    next_day = concurrent_client.get("/api/settings/bcv-rate").json()
    assert next_day["rate"] == 120.0
    assert next_day["locked"] is True
    assert next_day["lock_date"] == "2099-01-02"


@pytest.mark.no_drawer
def test_bcv_rate_history_lists_locked_days(
    concurrent_client, concurrent_engine, monkeypatch
):
    monkeypatch.setattr(fx, "fetch_official_rate", lambda: 100.0)
    concurrent_client.get("/api/settings/bcv-rate")

    with Session(concurrent_engine) as session:
        session.add(
            DailyExchangeRate(
                rate_date="2020-01-01", kind="bcv", rate=80.0,
                source="manual", operator="qa",
            )
        )
        session.commit()

    body = concurrent_client.get("/api/settings/bcv-rate/history?days=30").json()
    assert [row["date"] for row in body["items"]] == [
        fx.now_ve().strftime("%Y-%m-%d"),
        "2020-01-01",
    ]
    assert body["items"][0]["source"] == "official"
    assert body["items"][1]["source"] == "manual"
    assert body["items"][1]["operator"] == "qa"


@pytest.mark.no_drawer
def test_manual_bcv_rate_overrides_today_and_keeps_operator(
    concurrent_client, concurrent_engine, monkeypatch
):
    monkeypatch.setattr(fx, "fetch_official_rate", lambda: 100.0)
    concurrent_client.get("/api/settings/bcv-rate")

    res = concurrent_client.post("/api/settings/bcv-rate", json={"rate": 215.5})
    assert res.status_code == 200, res.text
    assert res.json()["rate"] == 215.5

    with Session(concurrent_engine) as session:
        rows = session.exec(select(DailyExchangeRate)).all()
        assert len(rows) == 1
        assert rows[0].rate == 215.5
        assert rows[0].source == "manual"
        assert rows[0].operator == "test_bot"

    body = concurrent_client.get("/api/settings/bcv-rate").json()
    assert body["rate"] == 215.5
    assert body["source"] == "manual_override"


@pytest.mark.no_drawer
def test_bcv_rate_rejects_invalid_values(concurrent_client):
    assert (
        concurrent_client.post("/api/settings/bcv-rate", json={"rate": 0}).status_code
        == 400
    )
    assert (
        concurrent_client.post("/api/settings/bcv-rate", json={"rate": -5}).status_code
        == 400
    )


def test_open_orders_expose_invoice_rate(concurrent_client, concurrent_engine):
    with Session(concurrent_engine) as session:
        client_row = Client(name="FERRETERIA ABIERTA", debt=15.0)
        session.add(client_row)
        session.commit()
        session.refresh(client_row)
        client_id = client_row.id

        session.add(
            Order(
                order_no="OPEN-1",
                client_id=client_id,
                client_name="FERRETERIA ABIERTA",
                operator="qa",
                payment_method="Cash_USD",
                bcv_rate=100.0,
                total_usd=10.0,
                total_bs=1000.0,
                paid_amount_usd=4.0,
                paid_at_sale_usd=0.0,
                payment_status="PARTIAL",
                status="COMPLETED",
            )
        )
        session.add(
            Order(
                order_no="PAID-1",
                client_id=client_id,
                client_name="FERRETERIA ABIERTA",
                operator="qa",
                payment_method="Cash_USD",
                bcv_rate=100.0,
                total_usd=5.0,
                total_bs=500.0,
                paid_amount_usd=5.0,
                paid_at_sale_usd=0.0,
                payment_status="PAID",
                status="COMPLETED",
            )
        )
        session.commit()

    res = concurrent_client.get(f"/api/clients/{client_id}/open-orders")
    assert res.status_code == 200, res.text
    orders = res.json()["orders"]
    assert len(orders) == 1
    assert orders[0]["order_no"] == "OPEN-1"
    assert orders[0]["unpaid_usd"] == 6.0
    assert orders[0]["bcv_rate"] == 100.0


def test_mixed_payment_uses_declared_currency(
    concurrent_client, concurrent_engine, monkeypatch
):
    """Bs 行按 Bs 折美元，USD 行直加；卡片金额不会被当成美元。"""
    from decimal import Decimal
    from types import SimpleNamespace

    monkeypatch.setattr(
        "app.services.fx.get_effective_rate",
        lambda session=None, force_refresh=False: SimpleNamespace(
            rate=Decimal("1000"), stale=False
        ),
    )

    with Session(concurrent_engine) as session:
        client_row = Client(name="PAGO MIXTO", debt=10.0)
        session.add(client_row)
        session.commit()
        session.refresh(client_row)
        client_id = client_row.id

    res = concurrent_client.post(
        "/api/clients/repay",
        json={
            "client_id": client_id,
            "client_name": "PAGO MIXTO",
            "payment_method": "Pago_Mixto",
            "currency": "USD",
            "bcv_rate": 1000.0,
            "splits": [
                {"method": "CARD_POS", "amount": 5000, "currency": "BS"},
                {"method": "CASH_USD", "amount": 5, "currency": "USD"},
            ],
        },
    )
    assert res.status_code == 200, res.text
    assert abs(res.json()["amount_usd_equivalent"] - 10.0) < 0.01
    assert abs(res.json()["remaining_debt"]) < 0.01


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
