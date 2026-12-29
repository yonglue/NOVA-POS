"""跨终端同单互斥（挂单占用锁）。

规则：
- 一台收银机取回某张挂单结账前，先 POST /api/held-orders/{id}/claim 占用该挂单；
- 占用期间另一台终端（或另一操作员）再取回会被 409 拒绝，避免两台收银机同时卖同一张单；
- 同一台终端重复取回幂等放行；
- 收银机结账成功（挂单被原子核销）或空闲超过 TTL 后锁自动失效，无需人工解锁；
- 旧客户端（没有 X-Terminal-Id）按用户维度占锁，兼容单终端部署。
"""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Optional

from app.models import HeldOrder, _VENEZUELA_TZ

# 挂单被取回后最多占用 10 分钟；超时后其他终端可重新取回。
HOLD_LOCK_TTL_SECONDS = 600


def now_ve() -> datetime:
    return datetime.now(_VENEZUELA_TZ)


def holder_key(terminal_id: str, username: str) -> str:
    """占用者标识：优先终端号，无终端号时退回操作员。"""
    terminal = (terminal_id or "").strip()
    if terminal:
        return f"terminal:{terminal}"
    return f"user:{(username or '').strip()}"


def locked_holder(held: HeldOrder) -> str:
    if not (held.locked_by or "").strip():
        return ""
    return holder_key(held.locked_terminal or "", held.locked_by or "")


def lock_is_active(held: HeldOrder, now: Optional[datetime] = None) -> bool:
    if not (held.locked_by or "").strip():
        return False
    raw = (held.locked_at or "").strip()
    if not raw:
        return False
    try:
        stamp = datetime.fromisoformat(raw)
    except ValueError:
        return False
    if stamp.tzinfo is None:
        stamp = stamp.replace(tzinfo=_VENEZUELA_TZ)
    current = now or now_ve()
    return current - stamp < timedelta(seconds=HOLD_LOCK_TTL_SECONDS)


def lock_blocked_by_other(
    held: HeldOrder, terminal_id: str, username: str, now: Optional[datetime] = None
) -> bool:
    """当前请求是否被另一台终端的有效占用挡住。"""
    if not lock_is_active(held, now):
        return False
    return locked_holder(held) != holder_key(terminal_id, username)


def locked_detail(held: HeldOrder) -> dict:
    return {
        "code": "HELD_ORDER_LOCKED",
        "message": (
            "El pedido en espera está siendo procesado por "
            f"{held.locked_by or 'otro operador'} "
            f"({held.locked_terminal or 'otra caja'})."
        ),
        "locked_by": held.locked_by or "",
        "locked_terminal": held.locked_terminal or "",
    }