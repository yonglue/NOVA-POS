"""服务端权威汇率（全项目唯一入口）。

规则：
- BCV 工作日 16:00 发布的新汇率次日生效；周五 16:00 的发布值下周一才生效，
  周四 16:00 的发布值在周五生效并顺延到周六、周日。
- 每个委内瑞拉业务日按“生效日”锁定一条汇率：开单、报表、关账都用生效日锁定值。
- 16:00 后抓到的官网新值写入下一个工作日（周五写入下周一），不作为当天汇率；
  当天继续使用已生效值，周六、周日沿用周五的生效值。
- auto 模式优先抓官方汇率；抓不到时只允许用进程内最后一次成功值，超过 72h 标记过期。
- manual 模式是管理员应急覆盖，必须带 source/updated_at，正常业务不默认走这里。
- 绝不把 DEFAULT_BCV_RATE 当成真实汇率参与计价；拿不到就是不可用。
"""
from __future__ import annotations

import logging
import threading

logger = logging.getLogger(__name__)
import time
from dataclasses import dataclass, replace
from datetime import date, datetime, time as dt_time, timedelta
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
BCV_PUBLISH_CUTOFF = dt_time(16, 0)

_HARD_CURRENCIES = {"USD", "USDT"}
_BS_CURRENCIES = {"BS", "VES"}

_lock = threading.Lock()
# 串行化真正的官网抓取；`_lock` 只保护内存变量，不能覆盖带网络 I/O 的区间。
_fetch_lock = threading.Lock()
_cached: "RateSnapshot | None" = None
_cached_at: float = 0.0
_last_good: "RateSnapshot | None" = None
_daily_locked: "RateSnapshot | None" = None
_daily_locked_key: str | None = None
_future_checked_key: str | None = None
_future_checked_at: float = 0.0
_weekend_repaired_day: str | None = None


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
    # 参考值对应的生效日（例如周五下午发布 → 下周一，周六/日的参考值也是周一）。
    reference_effective_date: str | None = None


def now_ve() -> datetime:
    """委内瑞拉本地 naive 时间，和项目其它业务时间同口径。"""
    return datetime.now(VENEZUELA_TZ).replace(tzinfo=None)


def _today_key() -> str:
    return now_ve().strftime("%Y-%m-%d")


def _next_business_day(day: str) -> str:
    """下一个工作日（当前只跳过周六、周日）。"""
    current = date.fromisoformat(day)
    while True:
        current += timedelta(days=1)
        if current.weekday() < 5:
            return current.isoformat()


def _official_effective_day(now: datetime, day: str) -> str:
    """官网当前展示的发布值对应的生效日。

    - 工作日 16:00 前：官网仍是上一工作日 16:00 的发布值，属于今天；
    - 工作日 16:00 及以后：官网已是今天的新发布值，下一工作日生效；
    - 周六、周日：官网仍是周五 16:00 的发布值，下周一才生效。
    """
    if now.weekday() >= 5 or now.time() >= BCV_PUBLISH_CUTOFF:
        return _next_business_day(day)
    return day


def _future_effective_day(now: datetime, day: str) -> str | None:
    effective = _official_effective_day(now, day)
    return effective if effective != day else None


def _can_fetch_official_for_today(now: datetime) -> bool:
    """只有工作日 16:00 前抓到的官网值才是当天有效汇率。"""
    return now.weekday() < 5 and now.time() < BCV_PUBLISH_CUTOFF


def _previous_business_day(day: str) -> str:
    current = date.fromisoformat(day) - timedelta(days=1)
    while current.weekday() >= 5:
        current -= timedelta(days=1)
    return current.isoformat()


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
        logger.warning(f"⚠️ 读取数据库汇率配置失败: {e}")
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
        logger.warning(f"⚠️ 读取当日汇率锁定失败: {e}")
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
            elif float(row.rate) == float(rate):
                # 同一生效日重复读取并写入相同值：幂等，不重复打印告警。
                return
            else:
                logger.warning(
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
                    logger.warning(
                        f"⚠️ 汇率日锁定已有并发赢家 {float(winner.rate or 0)}，"
                        f"放弃本次值 {float(rate)}"
                    )
        except Exception as e:
            logger.warning(f"⚠️ 汇率日锁定并发回读失败: {e}")
    except Exception as e:
        logger.warning(f"⚠️ 汇率日锁定写入失败: {e}")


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
    # 当天生效的锁定行就是今天的权威值，不会因为周五提前写入周一或顺延周末而变“过期”。
    snap = replace(snap, locked=True, lock_date=day, stale=False)
    _daily_locked = snap
    _daily_locked_key = day
    return snap


def _repair_legacy_weekend_lock(session: Session, day: str) -> RateSnapshot | None:
    """纠正旧版本在周末凌晨误锁的“下一工作日官方值”。

    旧逻辑周六 00:00 会把周五 16:00 发布、应周一才生效的官网值写成周六
    锁定行。检测到周末官方行与上一工作日生效值不同时，就把它改回上一
    工作日的值；管理员手工行（source=manual*）绝不改动。返回纠正后的快照。
    """
    row = _read_daily_row(session, day)
    if row is None or float(row.rate or 0) <= 0:
        return None
    if str(row.source or "").startswith("manual"):
        return None
    prev = _read_daily_row(session, _previous_business_day(day))
    if prev is None or float(prev.rate or 0) <= 0:
        return None
    prev_rate = _quantize(prev.rate)
    if _quantize(row.rate) == prev_rate:
        return None

    source = str(prev.source or "official")[:16]
    try:
        bind = session.get_bind()
        with Session(bind=bind) as store:
            current = store.exec(
                select(DailyExchangeRate).where(
                    DailyExchangeRate.kind == BCV_KIND,
                    DailyExchangeRate.rate_date == day,
                )
            ).first()
            if current is None or float(current.rate or 0) <= 0:
                return None
            if str(current.source or "").startswith("manual"):
                return None
            current.rate = float(prev_rate)
            current.source = source
            current.operator = "sistema"
            current.updated_at = now_ve()
            store.add(current)
            store.commit()
    except Exception as e:
        logger.warning(f"⚠️ 周末汇率锁定纠正失败: {e}")
        return None

    snap = RateSnapshot(
        rate=prev_rate,
        source=source,
        updated_at=now_ve(),
        stale=False,
        locked=True,
        lock_date=day,
    )
    _remember_daily(snap)
    logger.warning(
        f"⚠️ 已纠正周末汇率锁定 {day}: {float(row.rate)} → {float(prev_rate)}"
        "（周五 16:00 发布的汇率周一才生效）"
    )
    return snap


def _carry_previous_day_snapshot(session: Session | None, day: str) -> RateSnapshot | None:
    """周末/16:00 后没有当天行时，把最近一个已生效日锁定值顺延到今天。"""
    if session is None:
        return None
    try:
        with session.no_autoflush:
            row = session.exec(
                select(DailyExchangeRate)
                .where(DailyExchangeRate.kind == BCV_KIND)
                .where(DailyExchangeRate.rate_date < day)
                .order_by(DailyExchangeRate.rate_date.desc())
            ).first()
    except Exception as e:
        logger.warning(f"⚠️ 读取上一生效日汇率失败: {e}")
        return None
    if row is None or float(row.rate or 0) <= 0:
        return None
    source = str(row.source or "official")[:16]
    rate = _quantize(row.rate)
    _persist_daily_row(session, day, rate, source, "sistema")
    snap = RateSnapshot(
        rate=rate,
        source=source,
        updated_at=now_ve(),
        stale=False,
        locked=True,
        lock_date=day,
    )
    _remember_daily(snap)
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


def _should_check_future(day: str, future_day: str, snap: RateSnapshot) -> bool:
    if snap.reference_rate is not None:
        return False
    key = f"{day}:{future_day}"
    if _future_checked_key == key and time.monotonic() - _future_checked_at < CACHE_TTL_SECONDS:
        return False
    return True


def _mark_future_checked(day: str, future_day: str) -> None:
    global _future_checked_key, _future_checked_at
    _future_checked_key = f"{day}:{future_day}"
    _future_checked_at = time.monotonic()


def _refresh_future_rate(
    session: Session | None,
    now: datetime,
    day: str,
    snap: RateSnapshot,
    force_refresh: bool,
) -> RateSnapshot:
    """工作日 16:00 后或周末查询下一生效日汇率并提前写入对应日期行。"""
    future_day = _future_effective_day(now, day)
    if future_day is None:
        return snap
    if not force_refresh and not _should_check_future(day, future_day, snap):
        return snap
    with _fetch_lock:
        # 等锁期间可能已有别的线程完成刷新；再判一次，避免惊群重复抓。
        if not force_refresh and not _should_check_future(day, future_day, snap):
            return snap
        _mark_future_checked(day, future_day)
        latest = fetch_official_rate()
        if latest is None or float(latest) <= 0:
            return snap
        rate = _quantize(latest)
        if session is not None and not IS_MIRROR:
            _persist_daily_row(session, future_day, rate, "official", "sistema")
        return replace(
            snap,
            reference_rate=rate,
            reference_at=now,
            reference_effective_date=future_day,
        )


def get_effective_rate(
    force_refresh: bool = False,
    session: Session | None = None,
) -> RateSnapshot:
    """权威汇率。传业务 session 时会按生效日读/写锁定行。

    今天已锁定时，force_refresh 只刷新下一个生效日的参考值（工作日 16:00 后
    或周末才抓），不会覆盖当日已生效值；管理员要改当日值走 manual 接口。
    """
    global _last_good
    now = now_ve()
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
    if cached is not None and not force_refresh:
        future_day = _future_effective_day(now, day)
        if (
            future_day
            and cached.locked
            and _should_check_future(day, future_day, cached)
        ):
            cached = None
        else:
            return cached
    if cached is not None and force_refresh:
        cached = None

    settings = _read_settings(session)
    if settings is not None and str(getattr(settings, "bcv_rate_mode", "auto") or "auto") == "manual":
        manual_rate = Decimal(str(getattr(settings, "bcv_rate", 0) or 0))
        updated_at = getattr(settings, "bcv_rate_updated_at", None)
        if manual_rate > 0:
            locked = _locked_snapshot(session, day) if session is not None else None
            if (
                locked is not None
                and locked.rate > 0
                and str(locked.source or "").startswith("manual")
            ):
                locked = replace(
                    locked,
                    source="manual_override",
                    updated_at=updated_at,
                    stale=False,
                )
                _last_good = locked
                return _remember(locked)
            snap = _snapshot(manual_rate, "manual_override", updated_at)
            can_lock = session is not None and not IS_MIRROR
            snap = RateSnapshot(
                rate=snap.rate,
                source="manual_override",
                updated_at=updated_at,
                stale=False,
                locked=can_lock,
                lock_date=day if can_lock else None,
            )
            _last_good = snap
            return _remember(snap)
        return _remember(RateSnapshot(Decimal("0.0000"), "manual_unavailable", updated_at, True))

    global _weekend_repaired_day
    if (
        session is not None
        and not IS_MIRROR
        and now.weekday() >= 5
        and _weekend_repaired_day != day
    ):
        _weekend_repaired_day = day
        _repair_legacy_weekend_lock(session, day)

    locked = _locked_snapshot(session, day)
    if locked is None and session is not None and not IS_MIRROR and not _can_fetch_official_for_today(now):
        # 周末和 16:00 后官网可能已展示下一生效日的新值，不能拿来锁今天；
        # 先顺延最近一个已生效日的锁定值（周五顺延到周六/日）。
        locked = _carry_previous_day_snapshot(session, day)

    if locked is not None:
        snap = locked
        future_day = _future_effective_day(now, day)
        if future_day is not None:
            refreshed = _refresh_future_rate(session, now, day, snap, force_refresh)
            if refreshed is not snap:
                snap = refreshed
                if session is not None and snap.locked and snap.lock_date == day:
                    _remember_daily(snap)
        _last_good = snap
        return _remember(snap)

    # 工作日 16:00 前（或没有任何历史行的首次启动兜底）抓官网并锁定。
    # 同一进程内只让一个线程真正打官网；等锁者拿到结果后直接复用。
    with _fetch_lock:
        if session is not None and not IS_MIRROR:
            locked_after_wait = _locked_snapshot(session, day)
            if locked_after_wait is not None:
                _last_good = locked_after_wait
                return _remember(locked_after_wait)
        elif not force_refresh and (session is None or IS_MIRROR):
            cached_after_wait = _cached_value(False)
            if cached_after_wait is not None:
                return cached_after_wait
        official = fetch_official_rate()
        if official is not None and float(official) > 0:
            rate = _quantize(official)
            snap = _snapshot(rate, "official", now)
            can_lock = session is not None and not IS_MIRROR
            snap = replace(snap, locked=can_lock, lock_date=day if can_lock else None)
            if can_lock:
                _persist_daily_row(session, day, rate, "official", "sistema")
                future_day = _future_effective_day(now, day)
                # 没有任何历史行的周末首次兜底：同时保存下一生效日，避免周一丢失本次发布值。
                if future_day is not None:
                    _persist_daily_row(session, future_day, rate, "official", "sistema")
                _remember_daily(snap)
            _last_good = snap
            return _remember(snap)

    fallback = _last_good_value()
    if fallback is not None:
        return _remember(fallback)

    return _remember(_unavailable())


def official_effective_day(now: datetime | None = None) -> str:
    """当前官网发布值对应的生效日，供自动模式切换等入口复用。"""
    current = now or now_ve()
    return _official_effective_day(current, current.strftime("%Y-%m-%d"))

def invalidate_rate_cache() -> None:
    global _cached, _cached_at, _last_good, _daily_locked, _daily_locked_key
    global _future_checked_key, _future_checked_at, _weekend_repaired_day
    with _lock:
        _cached = None
        _cached_at = 0.0
        _last_good = None
        _daily_locked = None
        _daily_locked_key = None
        _future_checked_key = None
        _future_checked_at = 0.0
        _weekend_repaired_day = None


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
