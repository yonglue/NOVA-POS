"""服务端权威汇率（全项目唯一入口）。

规则：
- 每个委内瑞拉业务日锁定一条 BCV 官方值：当天第一次成功取到后写库，
  之后自动刷新只更新“参考值”，不再改动当日锁定值。关账、报表、开单都用锁定值。
- auto 模式优先抓官方汇率；抓不到时只允许用进程内最后一次成功值，超过 72h 标记过期。
- manual 模式是管理员应急覆盖，必须带 source/updated_at，正常业务不默认走这里。
- 绝不把 DEFAULT_BCV_RATE 当成真实汇率参与计价；拿不到就是不可用。
"""
from __future__ import annotations

import threading
import time
from dataclasses import dataclass, replace
from datetime import datetime
from decimal import Decimal, ROUND_HALF_UP

from sqlalchemy.exc import IntegrityError
from sqlmodel import Session, select

from app.config import IS_MIRROR
from app.i18n import t
from app.models import DailyExchangeRate, SystemSettings
from app.services.bcv import fetch_official_rate
from app.services.config_service import get_system_settings
from app.utils.timezone import VENEZUELA_TZ

CACHE_TTL_SECONDS = 300
FAILURE_TTL_SECONDS = 60
MAX_RATE_AGE_HOURS = 72
BCV_KIND = "bcv"

_HARD_CURRENCIES = {"USD", "USDT"}
_BS_CURRENCIES = {"BS", "VES"}

_lock = threading.Lock()
_cached: "RateSnapshot | None" = None
_cached_at: float = 0.0
_last_good: "RateSnapshot | None" = None
_daily_locked: "RateSnapshot | None" = None
_daily_locked_key: str | None = None


@dataclass(frozen=True)
class RateSnapshot:
    rate: Decimal
    source: str
    updated_at: datetime | None = None
    stale: bool = False
    # 当日锁定信息：locked=True 表示今天已锁定，rate 就是锁定值。
    locked: bool = False
    lock_date: str | None = None
    # 当日锁定后再次查询到的最新官方值，仅作参考，不参与计价。
    reference_rate: Decimal | None = None
    reference_at: datetime | None = None


def now_ve() -> datetime:
    """委内瑞拉本地 naive 时间，和项目其它业务时间同口径。"""
    return datetime.now(VENEZUELA_TZ).replace(tzinfo=None)


def _today_key() -> str:
    return now_ve().strftime("%Y-%m-%d")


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


def _read_settings(session: Session | None = None):
    """读设置失败不能拖垮汇率；返回 None 交给上层按不可用处理。

    传入业务 session 时只读（get），绝不在这里建行/commit，避免把订单事务提前提交。
    """
    try:
        if session is not None:
            return session.get(SystemSettings, 1)
        return get_system_settings()
    except Exception as e:
        print(f"⚠️ 读取数据库汇率配置失败: {e}")
        return None


def _read_daily_row(session: Session | None, day: str):
    """读当日锁定行；只读，不触发业务 session 的 autoflush。"""
    if session is None:
        return None
    try:
        with session.no_autoflush:
            return session.exec(
                select(DailyExchangeRate).where(
                    DailyExchangeRate.kind == BCV_KIND,
                    DailyExchangeRate.rate_date == day,
                )
            ).first()
    except Exception as e:
        print(f"⚠️ 读取当日汇率锁定失败: {e}")
        return None


def _persist_daily_row(
    session: Session,
    day: str,
    rate: Decimal,
    source: str,
    operator: str,
) -> None:
    """把当日锁定值写进独立事务，绝不提交调用方（订单）的事务。"""
    bind = session.get_bind()
    try:
        with Session(bind=bind) as store:
            row = store.exec(
                select(DailyExchangeRate).where(
                    DailyExchangeRate.kind == BCV_KIND,
                    DailyExchangeRate.rate_date == day,
                )
            ).first()
            if row is None:
                store.add(
                    DailyExchangeRate(
                        rate_date=day,
                        kind=BCV_KIND,
                        rate=float(rate),
                        source=source,
                        operator=operator,
                    )
                )
            elif float(row.rate or 0) <= 0:
                # 只有损坏/零值行才允许修复；已有并发赢家的正数锁定值绝不覆盖。
                row.rate = float(rate)
                row.source = source
                row.operator = operator
                row.updated_at = now_ve()
                store.add(row)
            else:
                print(
                    f"⚠️ 汇率日锁定已有值 {float(row.rate)}（{row.source}），"
                    f"放弃覆盖为本值 {float(rate)}"
                )
            store.commit()
    except IntegrityError:
        # 并发首写撞唯一约束：赢家已锁定的行是当日权威值，绝不覆盖（审计批次1 F8）。
        try:
            with Session(bind=bind) as store:
                winner = store.exec(
                    select(DailyExchangeRate).where(
                        DailyExchangeRate.kind == BCV_KIND,
                        DailyExchangeRate.rate_date == day,
                    )
                ).first()
                if winner is not None and float(winner.rate or 0) != float(rate):
                    print(
                        f"⚠️ 汇率日锁定已有并发赢家 {float(winner.rate or 0)}，"
                        f"放弃本次值 {float(rate)}"
                    )
        except Exception as e:
            print(f"⚠️ 汇率日锁定并发回读失败: {e}")
    except Exception as e:
        print(f"⚠️ 汇率日锁定写入失败: {e}")


def _locked_snapshot(session: Session | None, day: str) -> RateSnapshot | None:
    """当天已锁定就返回锁定快照（进程内存优先，其次数据库）。"""
    global _daily_locked, _daily_locked_key

    if _daily_locked is not None and _daily_locked_key == day and _daily_locked.rate > 0:
        return _daily_locked

    row = _read_daily_row(session, day)
    if row is None or float(row.rate or 0) <= 0:
        return None

    updated_at = row.updated_at or row.created_at
    snap = _snapshot(float(row.rate), str(row.source or "official"), updated_at)
    snap = replace(snap, locked=True, lock_date=day)
    _daily_locked = snap
    _daily_locked_key = day
    return snap


def _remember_daily(snap: RateSnapshot) -> None:
    global _daily_locked, _daily_locked_key
    _daily_locked = snap
    _daily_locked_key = snap.lock_date or _today_key()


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


def get_effective_rate(
    force_refresh: bool = False,
    session: Session | None = None,
) -> RateSnapshot:
    """权威汇率。传业务 session 时会读/写当日锁定行；不传则只用进程内状态。

    force_refresh 只重新抓官网作为“参考值”，不会覆盖当日已锁定值；
    管理员要改当日值请走 POST /api/settings/bcv-rate（manual）或 /auto。
    """
    global _last_good
    day = _today_key()

    cached = _cached_value(force_refresh)
    # 跨日后旧的当日锁定快照立即失效，次日第一次取价重新锁定，不能沿用昨天的汇率。
    if cached is not None and cached.locked and cached.lock_date != day:
        cached = None
    # 未锁定的进程内快照（不带 session 的调用方抓出来的官方值）不能顶替「当日锁定行」：
    # 业务 session 的调用必须走锁定逻辑并落库，否则当天汇率可能从未被锁定、
    # 一天之内各单汇率漂移（审计批次1 F8）。
    if cached is not None and not cached.locked and session is not None and not IS_MIRROR:
        cached = None
    if cached is not None:
        return cached

    settings = _read_settings(session)
    if settings is not None and str(getattr(settings, "bcv_rate_mode", "auto") or "auto") == "manual":
        manual_rate = Decimal(str(getattr(settings, "bcv_rate", 0) or 0))
        updated_at = getattr(settings, "bcv_rate_updated_at", None)
        if manual_rate > 0:
            # 手工保存会同时写当天 DailyExchangeRate；有锁定行时必须把
            # locked/lock_date 一并返回，否则设置页刚保存完仍显示“Sin bloqueo”。
            locked = _locked_snapshot(session, day) if session is not None else None
            if locked is not None and locked.rate > 0:
                locked = replace(
                    locked,
                    source="manual_override",
                    updated_at=updated_at,
                    stale=False,
                )
                _last_good = locked
                return _remember(locked)
            snap = _snapshot(manual_rate, "manual_override", updated_at)
            # 管理员手工值不按 72h 自动判过期；但保留更新时间给前端展示。
            snap = RateSnapshot(rate=snap.rate, source=snap.source, updated_at=updated_at, stale=False)
            _last_good = snap
            return _remember(snap)
        return _remember(RateSnapshot(Decimal("0.0000"), "manual_unavailable", updated_at, True))

    locked = _locked_snapshot(session, day)
    if locked is not None:
        snap = locked
        if force_refresh:
            latest = fetch_official_rate()
            if latest is not None and float(latest) > 0:
                snap = replace(
                    snap,
                    reference_rate=_quantize(latest),
                    reference_at=now_ve(),
                )
        _last_good = snap
        return _remember(snap)

    # auto 模式且当天未锁定：官方优先，成功即锁定当日值。
    official = fetch_official_rate()
    if official is not None and float(official) > 0:
        snap = _snapshot(official, "official", now_ve())
        can_lock = session is not None and not IS_MIRROR
        snap = replace(snap, locked=can_lock, lock_date=day if can_lock else None)
        if can_lock:
            _persist_daily_row(session, day, snap.rate, "official", "sistema")
            _remember_daily(snap)
        _last_good = snap
        return _remember(snap)

    fallback = _last_good_value()
    if fallback is not None:
        return _remember(fallback)

    return _remember(_unavailable())


def invalidate_rate_cache() -> None:
    global _cached, _cached_at, _last_good, _daily_locked, _daily_locked_key
    with _lock:
        _cached = None
        _cached_at = 0.0
        _last_good = None
        _daily_locked = None
        _daily_locked_key = None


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
