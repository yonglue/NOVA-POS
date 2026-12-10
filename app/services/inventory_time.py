"""库存流水时间口径。

库存流水 timestamp 落库为 UTC naive；盘点、筛选和导出按委内瑞拉营业日
（America/Caracas）切日。这里集中处理日界换算，避免各接口各写一套。
"""

from __future__ import annotations

from datetime import date, datetime, time, timedelta, timezone
from zoneinfo import ZoneInfo

VE_TIME_ZONE = ZoneInfo("America/Caracas")


def parse_ve_date(value: str, field: str) -> date:
    try:
        return datetime.strptime(value, "%Y-%m-%d").date()
    except ValueError as exc:
        raise ValueError(field) from exc


def ve_day_start_utc(day: date) -> datetime:
    """委内瑞拉某日 00:00 对应的 UTC naive 时间。"""
    local = datetime.combine(day, time.min, tzinfo=VE_TIME_ZONE)
    return local.astimezone(timezone.utc).replace(tzinfo=None)


def ve_day_end_utc(day: date) -> datetime:
    """委内瑞拉某日次日 00:00 对应的 UTC naive 时间（查询用开区间）。"""
    return ve_day_start_utc(day + timedelta(days=1))


def utc_to_ve_naive(value: datetime | None) -> datetime | None:
    if value is None:
        return None
    aware = value if value.tzinfo else value.replace(tzinfo=timezone.utc)
    return aware.astimezone(VE_TIME_ZONE).replace(tzinfo=None)


def format_ve_timestamp(value: datetime | None) -> str:
    local = utc_to_ve_naive(value)
    return local.strftime("%Y-%m-%d %H:%M:%S") if local else ""
