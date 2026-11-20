"""License 运行态：启动加载、到期只读判断、状态查询和原地激活。"""
from __future__ import annotations

import json
import logging
import os
from datetime import datetime, timezone
from pathlib import Path
from threading import RLock

from app.license import LicenseError, is_frozen
from app.license import trial as trial_state
from app.license.verifier import (
    get_license_path,
    inspect_license,
    inspect_license_document,
)

logger = logging.getLogger("tos.license.state")

_lock = RLock()
_payload: dict | None = None
_source = "dev"
_error = ""
_initialized = False


def enforcement_enabled() -> bool:
    """打包环境强制启用；开发/测试可用 TK_LICENSE_ENFORCE=1 本地验证。"""
    return is_frozen() or os.getenv("TK_LICENSE_ENFORCE", "").strip().lower() in {
        "1", "true", "yes", "on",
    }


def initialize() -> None:
    """启动时调用。

    有 license.json：签名/机器码错误 fail-fast；过期允许只读启动。
    没有 license.json：自动进入 30 天离线试用；试用到期后只读启动。
    """
    global _payload, _source, _error, _initialized

    with _lock:
        _initialized = True
        _payload = None
        _error = ""

        if not enforcement_enabled():
            _source = "dev"
            logger.info("开发/测试环境：License 只读闸门关闭")
            return

        if not get_license_path().exists():
            _source = "trial"
            try:
                _payload = trial_state.ensure_trial()
                logger.info("未找到 license.json，已进入 30 天试用")
            except Exception as exc:
                # 指纹采集失败等异常不阻止服务启动，但按只读处理，便于客户登录后激活。
                _error = str(exc)
                _payload = None
                logger.error("试用初始化失败：%s", exc)
            return

        _source = "file"
        try:
            payload, expired = inspect_license()
        except LicenseError as exc:
            _error = str(exc)
            logger.error("License 校验失败：%s", exc)
            raise

        _payload = payload
        if expired:
            logger.warning("License 已过期：进入只读模式 (%s)", payload.get("expires_at"))


def refresh_from_file() -> dict:
    """重新读取 license.json；用于激活后刷新运行态。"""
    global _payload, _source, _error, _initialized

    with _lock:
        _initialized = True
        _source = "file"
        try:
            payload, _expired = inspect_license()
        except LicenseError as exc:
            _payload = None
            _error = str(exc)
            raise
        _payload = payload
        _error = ""
        return status()


def _parse_expiry(payload: dict | None) -> datetime | None:
    if not payload:
        return None
    try:
        return datetime.strptime(
            payload.get("expires_at", ""), "%Y-%m-%dT%H:%M:%SZ"
        ).replace(tzinfo=timezone.utc)
    except Exception:
        return None


def _expired(payload: dict | None) -> bool:
    expiry = _parse_expiry(payload)
    return bool(expiry and datetime.now(timezone.utc) > expiry)


def is_read_only() -> bool:
    """所有 API 的唯一只读判断；过期后即使服务未重启也会立刻生效。"""
    with _lock:
        if _source == "dev" and not enforcement_enabled():
            return False
        if _source == "trial":
            return trial_state.is_read_only() if _payload else True
        if _error and not _payload:
            return True
        return _expired(_payload)


def is_trial() -> bool:
    with _lock:
        return _source == "trial"


def status() -> dict:
    with _lock:
        if _source == "dev" and not enforcement_enabled():
            return {
                "status": "dev",
                "valid": True,
                "read_only": False,
                "edition": "dev",
                "customer": None,
                "expires_at": None,
                "days_left": None,
                "message": "开发/测试环境，License 校验已跳过",
                "trial": False,
            }

        if _source == "trial" and _payload:
            return trial_state.status()

        if _error and not _payload:
            return {
                "status": "invalid",
                "valid": False,
                "read_only": True,
                "edition": "trial" if _source == "trial" else None,
                "customer": None,
                "expires_at": None,
                "days_left": 0,
                "message": _error,
                "trial": _source == "trial",
            }

        payload = _payload or {}
        expiry = _parse_expiry(payload)
        expired = _expired(payload)
        days_left = 0
        if expiry:
            seconds = (expiry - datetime.now(timezone.utc)).total_seconds()
            days_left = max(0, int((seconds + 86399) // 86400))
        edition = payload.get("edition") or "standard"
        return {
            "status": "expired" if expired else "valid",
            "valid": not expired,
            "read_only": expired,
            "edition": edition,
            "customer": payload.get("customer"),
            "expires_at": payload.get("expires_at"),
            "days_left": days_left,
            "message": "License 已到期，当前为只读模式" if expired else "License 有效",
            "trial": edition == "trial",
        }


def activate_document(doc: dict) -> dict:
    """校验并原子写入 license.json，然后刷新运行态。"""
    payload, _expired = inspect_license_document(doc)
    path = get_license_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(json.dumps(doc, ensure_ascii=False, indent=2), encoding="utf-8")
    tmp.replace(path)
    # 正式 License 一旦激活，试用即作废；删掉 license.json 也不会回退到试用。
    try:
        trial_state.consume()
    except Exception as exc:
        logger.warning("作废试用状态失败：%s", exc)
    refresh_from_file()
    logger.info("License 已激活：customer=%s edition=%s", payload.get("customer"), payload.get("edition"))
    return status()


def activate_document(doc: dict) -> dict:
    """校验并原子写入 license.json，然后刷新运行态。"""
    payload, _expired = inspect_license_document(doc)
    path = get_license_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(json.dumps(doc, ensure_ascii=False, indent=2), encoding="utf-8")
    tmp.replace(path)
    refresh_from_file()
    logger.info("License 已激活：customer=%s edition=%s", payload.get("customer"), payload.get("edition"))
    return status()


__all__ = [
    "enforcement_enabled", "initialize", "refresh_from_file", "is_read_only",
    "is_trial", "status", "activate_document",
]
