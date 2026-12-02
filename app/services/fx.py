"""服务端权威汇率（全项目唯一入口）。

规则：
- auto 模式优先抓官方汇率；抓不到时只允许用进程内最后一次成功值，超过 72h 标记过期。
- manual 模式是管理员应急覆盖，必须带 source/updated_at，正常业务不默认走这里。
- 绝不把 DEFAULT_BCV_RATE 当成真实汇率参与计价；拿不到就是不可用。
"""
from __future__ import annotations

import threading
import time
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal, ROUND_HALF_UP

from app.i18n import t
from app.services.bcv import fetch_official_rate
from app.services.config_service import get_system_settings
from app.utils.timezone import VENEZUELA_TZ

CACHE_TTL_SECONDS = 300
FAILURE_TTL_SECONDS = 60
MAX_RATE_AGE_HOURS = 72

_HARD_CURRENCIES = {"USD", "USDT"}
_BS_CURRENCIES = {"BS", "VES"}

_lock = threading.Lock()
_cached: "RateSnapshot | None" = None
_cached_at: float = 0.0
_last_good: "RateSnapshot | None" = None


@dataclass(frozen=True)
class RateSnapshot:
    rate: Decimal
    source: str
    updated_at: datetime | None = None
    stale: bool = False


def now_ve() -> datetime:
    """委内瑞拉本地 naive 时间，和项目其它业务时间同口径。"""
    return datetime.now(VENEZUELA_TZ).replace(tzinfo=None)


def _quantize(value) -> Decimal:
    return Decimal(str(value)).quantize(Decimal("0.0001"), rounding=ROUND_HALF_UP)


def _age_hours(updated_at: datetime | None) -> float | None:
    if updated_at is None:
        return None
    value = updated_at
    if value.tzinfo is not None:
        value = value.astimezone(VENEZUELA_TZ).replace(tzinfo=None)
    return max(0.0, (now_ve() - value).total_seconds() / 3600.0)


def _snapshot(rate, source: str, updated_at: datetime | None) -> RateSnapshot:
    age = _age_hours(updated_at)
    stale = age is not None and age > MAX_RATE_AGE_HOURS
    return RateSnapshot(
        rate=_quantize(rate),
        source=source,
        updated_at=updated_at,
        stale=stale,
    )


def _unavailable() -> RateSnapshot:
    return RateSnapshot(rate=Decimal("0.0000"), source="unavailable", stale=True)


def _remember(snapshot: RateSnapshot) -> RateSnapshot:
    global _cached, _cached_at, _last_good
    with _lock:
        _cached = snapshot
        _cached_at = time.monotonic()
        if snapshot.rate > 0 and not snapshot.stale:
            _last_good = snapshot
    return snapshot


def _read_settings():
    """读设置失败不能拖垮汇率；返回 None 交给上层按不可用处理。"""
    try:
        return get_system_settings()
    except Exception as e:
        print(f"⚠️ 读取数据库汇率配置失败: {e}")
        return None


def _cached_value(force_refresh: bool) -> RateSnapshot | None:
    if force_refresh or _cached is None:
        return None
    ttl = FAILURE_TTL_SECONDS if _cached.rate <= 0 else CACHE_TTL_SECONDS
    if time.monotonic() - _cached_at < ttl:
        return _cached
    return None


def _last_good_value() -> RateSnapshot | None:
    if _last_good is None or _last_good.rate <= 0:
        return None
    snap = _snapshot(_last_good.rate, f"cache:{_last_good.source}", _last_good.updated_at)
    return snap if snap.rate > 0 else None


def get_effective_rate(force_refresh: bool = False) -> RateSnapshot:
    global _last_good

    cached = _cached_value(force_refresh)
    if cached is not None:
        return cached

    settings = _read_settings()
    if settings is not None and str(getattr(settings, "bcv_rate_mode", "auto") or "auto") == "manual":
        manual_rate = Decimal(str(getattr(settings, "bcv_rate", 0) or 0))
        updated_at = getattr(settings, "bcv_rate_updated_at", None)
        if manual_rate > 0:
            snap = _snapshot(manual_rate, "manual_override", updated_at)
            # 管理员手工值不按 72h 自动判过期；但保留更新时间给前端展示。
            snap = RateSnapshot(rate=snap.rate, source=snap.source, updated_at=updated_at, stale=False)
            _last_good = snap
            return _remember(snap)
        return _remember(RateSnapshot(Decimal("0.0000"), "manual_unavailable", updated_at, True))

    # auto 模式：官方优先，失败才看进程内最后一次成功值。
    official = fetch_official_rate()
    if official is not None and float(official) > 0:
        snap = _snapshot(official, "official", now_ve())
        _last_good = snap
        return _remember(snap)

    fallback = _last_good_value()
    if fallback is not None:
        return _remember(fallback)

    return _remember(_unavailable())


def invalidate_rate_cache() -> None:
    global _cached, _cached_at, _last_good
    with _lock:
        _cached = None
        _cached_at = 0.0
        _last_good = None


def to_usd(amount, currency: str) -> tuple[Decimal, RateSnapshot | None]:
    """把原币金额折算成 USD，返回 (金额, 用到的汇率快照)。"""
    cur = (currency or "USD").strip().upper()
    value = Decimal(str(amount))

    if cur in _HARD_CURRENCIES:
        return value.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP), None

    if cur in _BS_CURRENCIES:
        snapshot = get_effective_rate()
        if snapshot.rate <= 0 or snapshot.stale:
            raise ValueError(t("FX_RATE_UNAVAILABLE"))
        return (value / snapshot.rate).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP), snapshot

    raise ValueError(t("FX_UNSUPPORTED_CURRENCY", currency=currency))
