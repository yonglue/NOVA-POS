"""License 运行期心跳。

每 30 分钟重读 license.json + 重新验签 + 重算指纹 + 时间漂移检测。
**任何失败仅写日志 + 更新状态，绝不杀进程**——POS 场景中断服务 = 中断客户营业。
"""
from __future__ import annotations
import asyncio
import hashlib
import hmac
import json
import logging
from datetime import datetime, timezone, timedelta
from pathlib import Path
from typing import Any

from app.license import LicenseError, is_frozen
from app.license.verifier import strict_verify

logger = logging.getLogger("tos.license.heartbeat")

HEARTBEAT_INTERVAL_SECONDS = 30 * 60
TIME_DRIFT_TOLERANCE = timedelta(days=1)

_LAST_STATUS: dict[str, Any] = {
    "ok": None,
    "checked_at": None,
    "error": None,
    "time_drift": False,
    "time_drift_detail": None,
}


def get_last_status() -> dict[str, Any]:
    """返回最近一次心跳状态（副本）。供未来对外暴露使用。"""
    return dict(_LAST_STATUS)


def _last_check_path() -> Path:
    from app.config import BASE_DIR
    return Path(BASE_DIR) / ".last_check"


def _hmac_key(license_id: str) -> bytes:
    return hashlib.sha256(f"tos-heartbeat:{license_id}".encode()).digest()


def _read_last_check(license_id: str) -> datetime | None:
    p = _last_check_path()
    if not p.exists():
        return None
    try:
        doc = json.loads(p.read_text(encoding="utf-8"))
        ts, sig = doc["ts"], doc["sig"]
        expected = hmac.new(_hmac_key(license_id), ts.encode(), hashlib.sha256).hexdigest()
        if not hmac.compare_digest(sig, expected):
            return None
        return datetime.strptime(ts, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
    except Exception:
        return None


def _write_last_check(license_id: str, ts: datetime) -> None:
    ts_str = ts.strftime("%Y-%m-%dT%H:%M:%SZ")
    sig = hmac.new(_hmac_key(license_id), ts_str.encode(), hashlib.sha256).hexdigest()
    try:
        _last_check_path().write_text(
            json.dumps({"ts": ts_str, "sig": sig}), encoding="utf-8"
        )
    except OSError as e:
        logger.warning("无法写入 .last_check：%s", e)


def _check_time_drift(payload: dict) -> tuple[bool, str | None]:
    license_id = payload.get("license_id", "")
    now = datetime.now(timezone.utc)
    last = _read_last_check(license_id)
    if last is None:
        _write_last_check(license_id, now)
        return False, None
    if now < last - TIME_DRIFT_TOLERANCE:
        detail = (
            f"系统时间疑似回拨：上次 {last.strftime('%Y-%m-%dT%H:%M:%SZ')}，"
            f"当前 {now.strftime('%Y-%m-%dT%H:%M:%SZ')}"
        )
        logger.warning("⚠️ 时间漂移：%s", detail)
        return True, detail
    _write_last_check(license_id, now)
    return False, None


def check_once() -> dict[str, Any]:
    """执行一次完整检查。**不抛异常**（除 KeyboardInterrupt/SystemExit）。"""
    now = datetime.now(timezone.utc)
    now_str = now.strftime("%Y-%m-%dT%H:%M:%SZ")
    try:
        # 试用模式下没有 license.json，不能走 strict_verify；由 trial 自己检查回拨/到期。
        from app.services import license_state
        if license_state.is_trial():
            state = license_state.status()
            ok = bool(state.get("valid"))
            status = {
                "ok": ok,
                "checked_at": now_str,
                "error": None if ok else state.get("message"),
                "time_drift": bool(state.get("tampered")),
                "time_drift_detail": state.get("message") if state.get("tampered") else None,
            }
            if ok:
                logger.info("✅ 试用期心跳正常（剩余 %s 天）", state.get("days_left"))
            else:
                logger.warning("⚠️ 试用期已失效：%s", state.get("message"))
            _LAST_STATUS.update(status)
            return status

        payload = strict_verify()
        drift, drift_detail = _check_time_drift(payload)
        status = {
            "ok": True,
            "checked_at": now_str,
            "error": None,
            "time_drift": drift,
            "time_drift_detail": drift_detail,
        }
        logger.info("✅ 心跳正常 (license_id=%s)", payload.get("license_id"))
    except LicenseError as e:
        status = {
            "ok": False,
            "checked_at": now_str,
            "error": str(e),
            "time_drift": False,
            "time_drift_detail": None,
        }
        logger.warning("⚠️ 心跳失败（服务继续运行）：%s", e)
    except Exception as e:
        status = {
            "ok": False,
            "checked_at": now_str,
            "error": f"未预期异常：{e}",
            "time_drift": False,
            "time_drift_detail": None,
        }
        logger.exception("心跳触发未捕获异常")
    _LAST_STATUS.update(status)
    return status


async def _heartbeat_loop() -> None:
    try:
        while True:
            await asyncio.sleep(HEARTBEAT_INTERVAL_SECONDS)
            await asyncio.to_thread(check_once)
    except asyncio.CancelledError:
        logger.info("心跳任务已停止")
        raise


def start_heartbeat() -> asyncio.Task | None:
    """启动心跳任务。非 frozen 环境返回 None，不启动。"""
    if not is_frozen():
        logger.info("非打包环境，不启动 License 心跳")
        return None
    return asyncio.create_task(_heartbeat_loop())


__all__ = ["start_heartbeat", "check_once", "get_last_status"]
