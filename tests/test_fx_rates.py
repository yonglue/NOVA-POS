"""汇率服务测试（fx.py / bcv.py）。

核心约定：
- auto 模式官方优先，数据库旧值不再抢占；
- 官方抓不到时，只允许用进程内最后一次成功值，超过 72h 标记过期；
- 没有可信汇率就是 0/不可用，绝不把 DEFAULT_BCV_RATE 当真实价。
"""
from datetime import datetime, timedelta
from decimal import Decimal
from types import SimpleNamespace

import pytest

from app.config import DEFAULT_BCV_RATE
from app.services import fx
from app.services.bcv import fetch_official_rate, get_official_rate
from app.services.fx import RateSnapshot, get_effective_rate, to_usd, VENEZUELA_TZ


@pytest.fixture(autouse=True)
def _reset_fx_cache():
    """每个测试前后清掉模块级缓存/最后成功值，避免测试间串。"""
    def _clear():
        fx._cached = None
        fx._cached_at = 0.0
        fx._last_good = None

    _clear()
    yield
    _clear()


def _no_db_settings():
    raise RuntimeError("no settings in db")


def _manual_settings(rate: float):
    return SimpleNamespace(
        bcv_rate=rate,
        bcv_rate_mode="manual",
        bcv_rate_updated_at=None,
    )


# ──────────────────────── to_usd：硬货币与非法货币 ────────────────────────

def test_hard_currency_returns_without_rate():
    """USD / USDT 是硬货币：不查汇率，snapshot 为 None。"""
    usd, snap = to_usd(100, "USD")
    assert usd == Decimal("100.00")
    assert snap is None

    usdt, snap2 = to_usd(50.5, "usdt")
    assert usdt == Decimal("50.50")
    assert snap2 is None


def test_unsupported_currency_rejected():
    with pytest.raises(ValueError):
        to_usd(100, "EUR")


# ──────────────────────── get_effective_rate：官方优先 / 手工覆盖 ────────────────────────

def test_official_rate_wins_over_database_seed(monkeypatch):
    """auto 模式：数据库里的旧 36.5 不能覆盖官方价。"""
    monkeypatch.setattr(
        "app.services.fx.get_system_settings",
        lambda: SimpleNamespace(
            bcv_rate=36.5,
            bcv_rate_mode="auto",
            bcv_rate_updated_at=None,
        ),
    )
    monkeypatch.setattr("app.services.fx.fetch_official_rate", lambda: 45.0)

    snap = get_effective_rate()
    assert snap.source == "official"
    assert snap.rate == Decimal("45.0000")
    assert snap.stale is False


def test_manual_mode_wins_and_skips_online(monkeypatch):
    """manual 模式是管理员应急覆盖：不抓在线。"""
    monkeypatch.setattr(
        "app.services.fx.get_system_settings",
        lambda: _manual_settings(40.0),
    )
    monkeypatch.setattr(
        "app.services.fx.fetch_official_rate",
        lambda: pytest.fail("manual 模式不应调用在线接口"),
    )

    snap = get_effective_rate()
    assert snap.source == "manual_override"
    assert snap.rate == Decimal("40.0000")
    assert snap.stale is False


def test_official_failure_without_cache_is_unavailable(monkeypatch):
    """官方抓不到且没有最后成功值 → 0/不可用，不再伪装成 876.7976。"""
    monkeypatch.setattr("app.services.fx.get_system_settings", _no_db_settings)
    monkeypatch.setattr("app.services.fx.fetch_official_rate", lambda: None)

    snap = get_effective_rate()
    assert snap.rate == Decimal("0.0000")
    assert snap.source == "unavailable"
    assert snap.stale is True


def test_bs_currency_converts_with_manual_rate(monkeypatch):
    """BS → USD 折算：100 BS / 40 = 2.50 USD。"""
    monkeypatch.setattr(
        "app.services.fx.get_system_settings",
        lambda: _manual_settings(40.0),
    )

    usd, snap = to_usd(100, "BS")
    assert usd == Decimal("2.50")
    assert snap.source == "manual_override"


def test_zero_rate_rejected_in_to_usd(monkeypatch):
    """汇率 <= 0 时 to_usd 必须抛，不能除零/产生 Infinity。"""
    monkeypatch.setattr("app.services.fx.get_system_settings", _no_db_settings)
    monkeypatch.setattr("app.services.fx.fetch_official_rate", lambda: None)

    with pytest.raises(ValueError):
        to_usd(100, "BS")


def test_last_good_cache_used_when_official_fails(monkeypatch):
    """第一次成功后，官方临时失败：继续用最后成功值，并标记来源 cache。"""
    monkeypatch.setattr("app.services.fx.get_system_settings", _no_db_settings)
    values = {"rate": 50.0}
    monkeypatch.setattr(
        "app.services.fx.fetch_official_rate",
        lambda: values["rate"],
    )

    first = get_effective_rate()
    assert first.source == "official"

    values["rate"] = None
    second = get_effective_rate(force_refresh=True)
    assert second.rate == Decimal("50.0000")
    assert second.source == "cache:official"
    assert second.stale is False


def test_last_good_cache_older_than_72h_is_stale_and_blocks_bs(monkeypatch):
    """最后成功值超过 72h：仍可展示，但 stale=True，BS 计价必须拒绝。"""
    monkeypatch.setattr("app.services.fx.get_system_settings", _no_db_settings)
    monkeypatch.setattr("app.services.fx.fetch_official_rate", lambda: None)
    fx._last_good = RateSnapshot(
        rate=Decimal("50.0000"),
        source="official",
        updated_at=datetime.now(VENEZUELA_TZ).replace(tzinfo=None) - timedelta(hours=100),
    )

    snap = get_effective_rate(force_refresh=True)
    assert snap.rate == Decimal("50.0000")
    assert snap.stale is True

    with pytest.raises(ValueError):
        to_usd(100, "BS")


# ──────────────────────── 缓存行为 ────────────────────────

def test_cache_prevents_repeated_online_calls(monkeypatch):
    """5 分钟 TTL 内，第二次调用不再打在线接口。"""
    calls = {"n": 0}

    def _fake_rate():
        calls["n"] += 1
        return 50.0

    monkeypatch.setattr("app.services.fx.get_system_settings", _no_db_settings)
    monkeypatch.setattr("app.services.fx.fetch_official_rate", _fake_rate)

    to_usd(100, "BS")
    to_usd(100, "BS")
    assert calls["n"] == 1, f"在线接口应只调 1 次，实际 {calls['n']} 次"


def test_invalidate_cache_rereads_manual_immediately(monkeypatch):
    """手动改汇率后调用 invalidate，下一次必须立刻读到新值。"""
    rates = {"value": 40.0}
    monkeypatch.setattr(
        "app.services.fx.get_system_settings",
        lambda: _manual_settings(rates["value"]),
    )

    assert get_effective_rate().rate == Decimal("40.0000")
    rates["value"] = 41.0
    # TTL 内仍是缓存值
    assert get_effective_rate().rate == Decimal("40.0000")

    fx.invalidate_rate_cache()
    assert get_effective_rate().rate == Decimal("41.0000")


def test_force_refresh_bypasses_cache(monkeypatch):
    calls = {"n": 0}

    def _fake_rate():
        calls["n"] += 1
        return 50.0

    monkeypatch.setattr("app.services.fx.get_system_settings", _no_db_settings)
    monkeypatch.setattr("app.services.fx.fetch_official_rate", _fake_rate)

    get_effective_rate()
    get_effective_rate(force_refresh=True)
    assert calls["n"] == 2


# ──────────────────────── bcv.fetch_official_rate 本身 ────────────────────────

def test_official_website_is_primary_and_keeps_4_decimals(monkeypatch):
    monkeypatch.setattr(
        "app.services.bcv.scrape_bcv_rate",
        lambda: {"rate": 928.5454, "source": "BCV Live Official (curl_cffi)"},
    )
    monkeypatch.setattr(
        "app.services.bcv.requests.get",
        lambda *a, **k: pytest.fail("官网抓到时不应调用 dolarapi"),
    )
    assert fetch_official_rate() == 928.5454


def test_official_rate_falls_back_to_dolarapi(monkeypatch):
    class _Resp:
        status_code = 200

        def json(self):
            return {"promedio": 45.678}

    monkeypatch.setattr(
        "app.services.bcv.scrape_bcv_rate",
        lambda: {"rate": 0, "source": "Fallback Cache"},
    )
    monkeypatch.setattr("app.services.bcv.requests.get", lambda *a, **k: _Resp())
    assert fetch_official_rate() == 45.678


def test_official_rate_network_failure_returns_none(monkeypatch):
    def _boom(*a, **k):
        raise RuntimeError("network down")

    monkeypatch.setattr("app.services.bcv.requests.get", _boom)
    # 把第二层 BCV 官网抓取也堵掉，测试不能真联网。
    monkeypatch.setattr(
        "app.services.bcv.scrape_bcv_rate",
        lambda: {"rate": 0, "source": "Fallback Cache"},
    )
    assert fetch_official_rate() is None
    assert get_official_rate() == round(DEFAULT_BCV_RATE, 4)


def test_official_rate_non_200_returns_none(monkeypatch):
    class _Resp:
        status_code = 503

        def json(self):
            return {}

    monkeypatch.setattr("app.services.bcv.requests.get", lambda *a, **k: _Resp())
    monkeypatch.setattr(
        "app.services.bcv.scrape_bcv_rate",
        lambda: {"rate": 0, "source": "Fallback Cache"},
    )
    assert fetch_official_rate() is None
    assert get_official_rate() == round(DEFAULT_BCV_RATE, 4)
