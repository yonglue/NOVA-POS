"""每日 BCV 锁定汇率、未付单据接口与混合支付币种口径。"""

from datetime import datetime
from decimal import Decimal

import pytest
from sqlmodel import Session, select

from app.models import AdminUser, Client, DailyExchangeRate, Order
from app.security import create_access_token
from app.services import fx


def _auth_headers(engine) -> dict[str, str]:
    """为直调 get_current_actor 的 force_refresh 请求签发真实 Bearer Token。"""
    with Session(engine) as session:
        user = session.exec(
            select(AdminUser).where(AdminUser.username == "test_bot")
        ).first()
        if user is None:
            session.add(
                AdminUser(
                    username="test_bot",
                    password_hash="test-only-hash",
                    role="super_admin",
                    token_version=0,
                )
            )
            session.commit()
    token = create_access_token("test_bot", "super_admin", token_version=0)
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture(autouse=True)
def _reset_fx_cache(monkeypatch):
    fx.invalidate_rate_cache()
    # 固定到工作日 10:00，避免测试结果随当前是星期几/是否已过 16:00 变化。
    monkeypatch.setattr(fx, "now_ve", lambda: datetime(2026, 12, 15, 10, 0))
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

    # 工作日 16:00 后官网更新到 120：只作下一工作日参考值，当日开单与锁定行保持 100。
    monkeypatch.setattr(fx, "now_ve", lambda: datetime(2026, 12, 15, 16, 5))
    fx.invalidate_rate_cache()
    monkeypatch.setattr(fx, "fetch_official_rate", lambda: 120.0)
    refreshed = concurrent_client.get(
        "/api/settings/bcv-rate?force_refresh=true",
        headers=_auth_headers(concurrent_engine),
    ).json()
    assert refreshed["rate"] == 100.0
    assert refreshed["locked"] is True
    assert refreshed["reference_rate"] == 120.0
    assert refreshed["reference_effective_date"] == "2026-12-16"

    amount, snapshot = fx.to_usd(1200, "BS")
    assert amount == Decimal("12.00")
    assert snapshot.rate == Decimal("100.0000")

    with Session(concurrent_engine) as session:
        rows = session.exec(select(DailyExchangeRate)).all()
        assert len(rows) == 2
        by_day = {row.rate_date: row.rate for row in rows}
        assert by_day == {"2026-12-15": 100.0, "2026-12-16": 120.0}

    # 次日：旧日缓存失效，第一次取价使用已提前锁定的 120，不再是参考值。
    monkeypatch.setattr(fx, "now_ve", lambda: datetime(2026, 12, 16, 9, 0))
    fx.invalidate_rate_cache()
    next_day = concurrent_client.get("/api/settings/bcv-rate").json()
    assert next_day["rate"] == 120.0
    assert next_day["locked"] is True
    assert next_day["lock_date"] == "2026-12-16"
    assert next_day["reference_rate"] is None


@pytest.mark.no_drawer
def test_force_refresh_before_1600_does_not_expose_next_rate(
    concurrent_client, concurrent_engine, monkeypatch
):
    monkeypatch.setattr(fx, "fetch_official_rate", lambda: 100.0)
    concurrent_client.get("/api/settings/bcv-rate")
    monkeypatch.setattr(fx, "fetch_official_rate", lambda: 130.0)
    body = concurrent_client.get("/api/settings/bcv-rate?force_refresh=true", headers=_auth_headers(concurrent_engine)).json()
    assert body["rate"] == 100.0
    assert body["reference_rate"] is None
    with Session(concurrent_engine) as session:
        rows = session.exec(select(DailyExchangeRate)).all()
        assert len(rows) == 1
        assert rows[0].rate == 100.0


@pytest.mark.no_drawer
def test_friday_1600_update_waits_for_monday_and_weekend_keeps_friday_rate(
    concurrent_client, concurrent_engine, monkeypatch
):
    def at(dt):
        monkeypatch.setattr(fx, "now_ve", lambda: dt)
        fx.invalidate_rate_cache()

    # 周四上午锁定周四生效值 100；周四 16:05 发布 110，写入周五生效行。
    at(datetime(2026, 12, 17, 10, 0))
    monkeypatch.setattr(fx, "fetch_official_rate", lambda: 100.0)
    thu = concurrent_client.get("/api/settings/bcv-rate").json()
    assert thu["rate"] == 100.0
    assert thu["lock_date"] == "2026-12-17"

    at(datetime(2026, 12, 17, 16, 5))
    monkeypatch.setattr(fx, "fetch_official_rate", lambda: 110.0)
    thu_evening = concurrent_client.get(
        "/api/settings/bcv-rate?force_refresh=true",
        headers=_auth_headers(concurrent_engine),
    ).json()
    assert thu_evening["rate"] == 100.0
    assert thu_evening["reference_rate"] == 110.0
    assert thu_evening["reference_effective_date"] == "2026-12-18"

    # 周五全天生效 110（周四发布值）。
    at(datetime(2026, 12, 18, 9, 0))
    fri = concurrent_client.get("/api/settings/bcv-rate").json()
    assert fri["rate"] == 110.0
    assert fri["lock_date"] == "2026-12-18"
    assert fri["reference_rate"] is None

    # 周五 16:05 官网更新 220：不能写进周五，必须写成下周一 2026-12-21 生效行。
    at(datetime(2026, 12, 18, 16, 5))
    monkeypatch.setattr(fx, "fetch_official_rate", lambda: 220.0)
    fri_evening = concurrent_client.get(
        "/api/settings/bcv-rate?force_refresh=true",
        headers=_auth_headers(concurrent_engine),
    ).json()
    assert fri_evening["rate"] == 110.0
    assert fri_evening["reference_rate"] == 220.0
    assert fri_evening["reference_effective_date"] == "2026-12-21"

    with Session(concurrent_engine) as session:
        rows = session.exec(select(DailyExchangeRate)).all()
        by_day = {row.rate_date: row.rate for row in rows}
        assert by_day == {
            "2026-12-17": 100.0,
            "2026-12-18": 110.0,
            "2026-12-21": 220.0,
        }

    # 周六、周日官网仍显示周五 16:00 的 220，但当天必须继续用周五生效值 110。
    for weekend_day in ("2026-12-19", "2026-12-20"):
        at(datetime.fromisoformat(weekend_day + "T10:00:00"))
        weekend = concurrent_client.get(
            "/api/settings/bcv-rate?force_refresh=true",
            headers=_auth_headers(concurrent_engine),
        ).json()
        assert weekend["rate"] == 110.0
        assert weekend["locked"] is True
        assert weekend["lock_date"] == weekend_day
        assert weekend["reference_rate"] == 220.0
        assert weekend["reference_effective_date"] == "2026-12-21"

    # 周一直接启用周五 16:00 发布并预先锁定的 220，且不因提前写入而标记过期。
    at(datetime(2026, 12, 21, 9, 0))
    monkeypatch.setattr(fx, "fetch_official_rate", lambda: 220.0)
    mon = concurrent_client.get("/api/settings/bcv-rate").json()
    assert mon["rate"] == 220.0
    assert mon["locked"] is True
    assert mon["stale"] is False
    assert mon["lock_date"] == "2026-12-21"
    assert mon["reference_rate"] is None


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


@pytest.mark.no_drawer
def test_legacy_weekend_official_lock_is_repaired_to_friday_effective_rate(
    concurrent_client, concurrent_engine, monkeypatch
):
    """旧版本周六 00:00 会把周五 16:00 发布值误锁为周六；读取时应自动纠正。"""
    def at(dt):
        monkeypatch.setattr(fx, "now_ve", lambda: dt)
        fx.invalidate_rate_cache()

    at(datetime(2026, 12, 18, 9, 0))
    monkeypatch.setattr(fx, "fetch_official_rate", lambda: 110.0)
    fri = concurrent_client.get("/api/settings/bcv-rate").json()
    assert fri["rate"] == 110.0
    assert fri["lock_date"] == "2026-12-18"

    # 模拟旧逻辑留下的错误周末行：周六、周日都被写成周五 16:00 的 220。
    with Session(concurrent_engine) as session:
        for weekend_day in ("2026-12-19", "2026-12-20"):
            session.add(
                DailyExchangeRate(
                    rate_date=weekend_day,
                    kind="bcv",
                    rate=220.0,
                    source="official",
                    operator="sistema",
                )
            )
        session.commit()

    at(datetime(2026, 12, 19, 10, 0))
    monkeypatch.setattr(fx, "fetch_official_rate", lambda: 220.0)
    sat = concurrent_client.get("/api/settings/bcv-rate?force_refresh=true", headers=_auth_headers(concurrent_engine)).json()
    assert sat["rate"] == 110.0
    assert sat["lock_date"] == "2026-12-19"
    assert sat["locked"] is True
    assert sat["stale"] is False
    assert sat["reference_rate"] == 220.0
    assert sat["reference_effective_date"] == "2026-12-21"

    at(datetime(2026, 12, 20, 10, 0))
    sun = concurrent_client.get("/api/settings/bcv-rate?force_refresh=true", headers=_auth_headers(concurrent_engine)).json()
    assert sun["rate"] == 110.0
    assert sun["lock_date"] == "2026-12-20"
    assert sun["reference_rate"] == 220.0
    assert sun["reference_effective_date"] == "2026-12-21"

    with Session(concurrent_engine) as session:
        rows = session.exec(select(DailyExchangeRate)).all()
        by_day = {row.rate_date: row.rate for row in rows}
        assert by_day == {
            "2026-12-18": 110.0,
            "2026-12-19": 110.0,
            "2026-12-20": 110.0,
            "2026-12-21": 220.0,
        }


@pytest.mark.no_drawer
def test_bcv_rate_force_refresh_requires_auth(concurrent_client, monkeypatch):
    monkeypatch.setattr(fx, "fetch_official_rate", lambda: 100.0)
    ok = concurrent_client.get("/api/settings/bcv-rate")
    assert ok.status_code == 200
    assert ok.json()["rate"] == 100.0

    denied = concurrent_client.get("/api/settings/bcv-rate?force_refresh=true")
    assert denied.status_code == 401
