"""汇率服务测试（fx.py / bcv.py）。

风险点：BCV 抓取失败是必然事件（网络/接口变更），兜底逻辑错了会导致
所有 BS 计价全错，且事后无法察觉——价格"看起来正常"，只是汇率错了。
"""
from decimal import Decimal
from types import SimpleNamespace

import pytest

from app.config import DEFAULT_BCV_RATE
from app.services import fx
from app.services.bcv import get_official_rate
from app.services.fx import RateSnapshot, get_effective_rate, to_usd


@pytest.fixture(autouse=True)
def _reset_fx_cache():
    """每个测试前后清掉模块级缓存，避免测试间串。"""
    fx._cached = None
    fx._cached_at = 0.0
    yield
    fx._cached = None
    fx._cached_at = 0.0


def _no_db_settings():
    raise RuntimeError("no settings in db")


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


# ──────────────────────── get_effective_rate：三层降级 ────────────────────────

def test_db_rate_wins_over_online(monkeypatch):
    """数据库有手动汇率 → 用它，不打在线接口。"""
    monkeypatch.setattr(
        "app.services.fx.get_system_settings",
        lambda: SimpleNamespace(bcv_rate=40.0),
    )
    monkeypatch.setattr(
        "app.services.fx.get_official_rate",
        lambda: pytest.fail("数据库有汇率时不应调用在线接口"),
    )

    snap = get_effective_rate()
    assert snap.source == "database_settings"
    assert snap.rate == Decimal("40.0000")


def test_falls_back_to_online_when_no_db_rate(monkeypatch):
    """数据库无配置 → 用在线汇率，source=dolarapi。"""
    monkeypatch.setattr("app.services.fx.get_system_settings", _no_db_settings)
    monkeypatch.setattr("app.services.fx.get_official_rate", lambda: 45.0)

    snap = get_effective_rate()
    assert snap.source == "dolarapi"
    assert snap.rate == Decimal("45.0000")


def test_online_failure_marks_fallback(monkeypatch):
    """在线抓取失败（get_official_rate 内部降级返回默认值）→ source=fallback。"""
    monkeypatch.setattr("app.services.fx.get_system_settings", _no_db_settings)
    monkeypatch.setattr(
        "app.services.fx.get_official_rate", lambda: DEFAULT_BCV_RATE
    )

    snap = get_effective_rate()
    assert snap.source == "fallback"
    assert snap.rate == Decimal(str(DEFAULT_BCV_RATE)).quantize(Decimal("0.0001"))
    assert snap.rate > 0, "兜底汇率必须 > 0，否则 to_usd 会抛"


def test_bs_currency_converts_with_db_rate(monkeypatch):
    """BS → USD 折算：100 BS / 40 = 2.50 USD。"""
    monkeypatch.setattr(
        "app.services.fx.get_system_settings",
        lambda: SimpleNamespace(bcv_rate=40.0),
    )

    usd, snap = to_usd(100, "BS")
    assert usd == Decimal("2.50")
    assert snap.source == "database_settings"


def test_zero_rate_rejected_in_to_usd(monkeypatch):
    """汇率 <= 0 时 to_usd 必须抛，不能除零/产生 Infinity。"""
    monkeypatch.setattr("app.services.fx.get_system_settings", _no_db_settings)
    monkeypatch.setattr("app.services.fx.get_official_rate", lambda: 0.0)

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
    monkeypatch.setattr("app.services.fx.get_official_rate", _fake_rate)

    to_usd(100, "BS")
    to_usd(100, "BS")
    assert calls["n"] == 1, f"在线接口应只调 1 次，实际 {calls['n']} 次"


def test_invalidate_cache_rereads_db_immediately(monkeypatch):
    """手动改汇率后调用 invalidate，下一次必须立刻读到新值。"""
    rates = {"value": 40.0}
    monkeypatch.setattr(
        "app.services.fx.get_system_settings",
        lambda: SimpleNamespace(bcv_rate=rates["value"]),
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
    monkeypatch.setattr("app.services.fx.get_official_rate", _fake_rate)

    get_effective_rate()
    get_effective_rate(force_refresh=True)
    assert calls["n"] == 2


# ──────────────────────── bcv.get_official_rate 本身 ────────────────────────

def test_official_rate_parses_promedio(monkeypatch):
    class _Resp:
        status_code = 200

        def json(self):
            return {"promedio": 45.678}

    monkeypatch.setattr("app.services.bcv.requests.get", lambda *a, **k: _Resp())
    assert get_official_rate() == 45.68


def test_official_rate_network_failure_returns_default(monkeypatch):
    def _boom(*a, **k):
        raise RuntimeError("network down")

    monkeypatch.setattr("app.services.bcv.requests.get", _boom)
    assert get_official_rate() == round(DEFAULT_BCV_RATE, 2)


def test_official_rate_non_200_returns_default(monkeypatch):
    class _Resp:
        status_code = 503

        def json(self):
            return {}

    monkeypatch.setattr("app.services.bcv.requests.get", lambda *a, **k: _Resp())
    assert get_official_rate() == round(DEFAULT_BCV_RATE, 2)
