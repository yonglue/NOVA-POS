"""终端标识（一台收银机 = 一个钱箱抽屉）。

后端跑在门店服务器上，其他收银机是浏览器访问，服务端无法从请求推断“哪台机”。
因此终端号由前端首次使用时生成并持久化在 localStorage，之后每次请求通过
`X-Terminal-Id` 头带上；后端只做清洗后放进 ContextVar，供班次服务读取。

没有该头的旧客户端（含测试）落到空串，等同于“单终端”，保持兼容：
空串的班次对所有终端可见，历史上自动开出来的钱箱不会因为升级而卡死。
"""
from __future__ import annotations

import re
from contextvars import ContextVar
from urllib.parse import unquote


_MAX_ID = 64
_MAX_LABEL = 100
_UNSAFE = re.compile(r"[^A-Za-z0-9_.:-]")

_TERMINAL_ID: ContextVar[str] = ContextVar("tk_terminal_id", default="")
_TERMINAL_LABEL: ContextVar[str] = ContextVar("tk_terminal_label", default="")


def normalize_terminal_id(raw: str | None) -> str:
    """只留安全字符，长度截到 64；空值返回空串。"""
    value = _UNSAFE.sub("", (raw or "").strip())
    return value[:_MAX_ID]


def normalize_terminal_label(raw: str | None) -> str:
    value = unquote((raw or "").strip())
    value = "".join(ch for ch in value if ch.isprintable())
    return value[:_MAX_LABEL]


def set_terminal(terminal_id: str | None, label: str | None = None) -> None:
    _TERMINAL_ID.set(normalize_terminal_id(terminal_id))
    _TERMINAL_LABEL.set(normalize_terminal_label(label))


def current_terminal_id() -> str:
    return _TERMINAL_ID.get()


def current_terminal_label() -> str:
    return _TERMINAL_LABEL.get()