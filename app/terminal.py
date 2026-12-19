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
_DEVICE_ID: ContextVar[str] = ContextVar("tk_device_id", default="")
_DEVICE_STATUS: ContextVar[str] = ContextVar("tk_device_status", default="")
_DEVICE_REGISTER_CODE: ContextVar[str] = ContextVar("tk_device_register_code", default="")
_TERMINAL_OVERRIDE: ContextVar[bool] = ContextVar("tk_terminal_override", default=False)
_CASH_CONTROL_MODE: ContextVar[str] = ContextVar("tk_cash_control_mode", default="strict")


def normalize_terminal_id(raw: str | None) -> str:
    """只留安全字符，长度截到 64；空值返回空串。"""
    value = _UNSAFE.sub("", (raw or "").strip())
    return value[:_MAX_ID]


def normalize_terminal_label(raw: str | None) -> str:
    value = unquote((raw or "").strip())
    value = "".join(ch for ch in value if ch.isprintable())
    return value[:_MAX_LABEL]


def normalize_device_id(raw: str | None) -> str:
    """设备号只允许服务端签发的字符集，避免头里塞入奇怪内容。"""
    value = _UNSAFE.sub("", (raw or "").strip())
    return value[:_MAX_ID]


def set_terminal(
    terminal_id: str | None,
    label: str | None = None,
    *,
    device_id: str | None = None,
    device_status: str | None = None,
    device_register_code: str | None = None,
    override: bool = False,
) -> None:
    _TERMINAL_ID.set(normalize_terminal_id(terminal_id))
    _TERMINAL_LABEL.set(normalize_terminal_label(label))
    _DEVICE_ID.set(normalize_device_id(device_id))
    _DEVICE_STATUS.set((device_status or "").strip().upper()[:20])
    _DEVICE_REGISTER_CODE.set(normalize_terminal_id(device_register_code))
    _TERMINAL_OVERRIDE.set(bool(override))


def current_terminal_id() -> str:
    return _TERMINAL_ID.get()


def current_terminal_label() -> str:
    return _TERMINAL_LABEL.get()


def current_device_id() -> str:
    return _DEVICE_ID.get()


def current_device_status() -> str:
    return _DEVICE_STATUS.get()


def current_device_register_code() -> str:
    return _DEVICE_REGISTER_CODE.get()


def terminal_is_override() -> bool:
    return _TERMINAL_OVERRIDE.get()


def set_cash_control_mode(mode: str | None) -> None:
    """当前请求的收银管控模式（strict / simple），由中间件按请求解析写入。"""
    value = (mode or "strict").strip().lower()
    _CASH_CONTROL_MODE.set(value if value in ("simple", "strict") else "strict")


def current_cash_control_mode() -> str:
    return _CASH_CONTROL_MODE.get()


def is_simple_cash_mode() -> bool:
    return _CASH_CONTROL_MODE.get() == "simple"