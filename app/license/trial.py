"""离线 30 天试用状态。

没有 license.json 时由 license_state 调用本模块。设计目标：
- 客户装完即可用 30 天，不需要先发机器码；
- 状态绑定本机指纹，复制到别的机器无效；
- 同时写入程序目录、ProgramData、注册表三处，删一处会从其它副本恢复；
- 检测系统时间回拨，发现后立即按“试用失效”处理（只读，不删数据）。

注意：这是离线试用，不是强授权。客户把三处状态全部清掉仍可重新开始；
要彻底防住只能上在线激活/授权服务器。这里的目标是让普通客户“嫌麻烦、不值得作弊”。
"""
from __future__ import annotations

import hashlib
import hmac
import json
import logging
import os
import sys
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path
from threading import RLock

from app.license import LicenseError
from app.license.fingerprint import FingerprintError, compute_machine_id

logger = logging.getLogger("tos.license.trial")

TRIAL_DAYS = 30
CLOCK_ROLLBACK_TOLERANCE = timedelta(hours=24)
LAST_SEEN_WRITE_INTERVAL = timedelta(minutes=15)
# 状态格式版本。老版本（没有这个字段）签出来的状态无法用当前密钥校验，
# 不能当成“被篡改”锁死客户，只能当成旧格式按首次安装重新开始试用。
TRIAL_SCHEMA = 2
# 离线 HMAC 密钥。它只能提高篡改门槛，不能替代在线授权。
_TRIAL_SECRET = "TOS-ERP-TRIAL-2026-7f3c1d9a4b8e6f2c5a0d7e9b1c3f5a8d"

_lock = RLock()
_payload: dict | None = None
_machine_id = ""
_fingerprint_sources: list[str] = []
_loaded = False
_last_write_at: datetime | None = None
_tampered = False


def _now() -> datetime:
    return datetime.now(timezone.utc).replace(microsecond=0)


def _fmt(dt: datetime) -> str:
    return dt.strftime("%Y-%m-%dT%H:%M:%SZ")


def _parse(value: str | None) -> datetime | None:
    if not value:
        return None
    try:
        return datetime.strptime(value, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
    except Exception:
        return None


def _canonical(payload: dict) -> bytes:
    return json.dumps(payload, sort_keys=True, separators=(",", ":"),
                      ensure_ascii=False).encode("utf-8")


def _sign(payload: dict, machine_id: str) -> str:
    key = hashlib.sha256(
        f"tos-trial-v1|{machine_id}|{_TRIAL_SECRET}".encode("utf-8")
    ).digest()
    return hmac.new(key, _canonical(payload), hashlib.sha256).hexdigest()


def _make_doc(payload: dict, machine_id: str) -> dict:
    return {"payload": payload, "signature": _sign(payload, machine_id)}


def _state_paths() -> list[Path]:
    from app.config import BASE_DIR

    paths = [Path(BASE_DIR) / ".license_trial"]
    if sys.platform == "win32":
        program_data = os.getenv("PROGRAMDATA")
        if program_data:
            paths.append(Path(program_data) / "NOVA POS" / "trial_state.json")
    return paths


def _hide_file(path: Path) -> None:
    if sys.platform != "win32":
        return
    try:
        import ctypes
        ctypes.windll.kernel32.SetFileAttributesW(str(path), 0x02)  # FILE_ATTRIBUTE_HIDDEN
    except Exception:
        pass


def _write_file(path: Path, doc: dict) -> None:
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_name(path.name + ".tmp")
        tmp.write_text(json.dumps(doc, ensure_ascii=False, indent=2), encoding="utf-8")
        tmp.replace(path)
        _hide_file(path)
    except OSError as exc:
        logger.warning("无法写入试用状态 %s：%s", path, exc)


def _read_file(path: Path) -> tuple[bool, dict | None]:
    if not path.exists():
        return False, None
    try:
        return True, json.loads(path.read_text(encoding="utf-8"))
    except Exception as exc:
        logger.warning("试用状态文件损坏 %s：%s", path, exc)
        return True, None


def _read_registry() -> tuple[bool, dict | None]:
    if sys.platform != "win32":
        return False, None
    try:
        import winreg

        key = winreg.OpenKey(
            winreg.HKEY_LOCAL_MACHINE,
            r"SOFTWARE\NOVA POS\License",
            0,
            winreg.KEY_READ | winreg.KEY_WOW64_64KEY,
        )
        try:
            raw, _ = winreg.QueryValueEx(key, "TrialState")
        finally:
            winreg.CloseKey(key)
        return True, json.loads(raw)
    except FileNotFoundError:
        return False, None
    except Exception as exc:
        logger.warning("无法读取注册表试用状态：%s", exc)
        return True, None


def _write_registry(doc: dict) -> None:
    if sys.platform != "win32":
        return
    try:
        import winreg

        key = winreg.CreateKeyEx(
            winreg.HKEY_LOCAL_MACHINE,
            r"SOFTWARE\NOVA POS\License",
            0,
            winreg.KEY_SET_VALUE | winreg.KEY_WOW64_64KEY,
        )
        try:
            winreg.SetValueEx(
                key, "TrialState", 0, winreg.REG_SZ,
                json.dumps(doc, ensure_ascii=False),
            )
        finally:
            winreg.CloseKey(key)
    except Exception as exc:
        logger.warning("无法写入注册表试用状态：%s", exc)


def _load_all() -> tuple[list[dict], bool, bool]:
    """返回 (有效结构文档列表, 是否发现过状态, 是否存在损坏副本)。"""
    docs: list[dict] = []
    had_state = False
    invalid = False
    for path in _state_paths():
        exists, doc = _read_file(path)
        if not exists:
            continue
        had_state = True
        if doc is None:
            invalid = True
        else:
            docs.append(doc)

    reg_exists, reg_doc = _read_registry()
    if reg_exists:
        had_state = True
        if reg_doc is None:
            invalid = True
        else:
            docs.append(reg_doc)
    return docs, had_state, invalid


def _payload_machine_ok(payload: dict) -> bool:
    """判断这份状态是不是本机签的。

    不能只比当前的 machine_id：采集源会随运行环境变化（GUI 用户 vs 服务
    LocalSystem、powershell 是否在 PATH 里），同一台机器可能算出不同的
    machine_id。这里先用状态里记录的采集源重算一次，能对上也认。
    """
    mid = str(payload.get("machine_id") or "")
    if mid and mid == _machine_id:
        return True
    sources = [s for s in (payload.get("fingerprint_sources") or []) if isinstance(s, str)]
    if not mid or not sources:
        return False
    try:
        from app.license import fingerprint as fp

        subset = {n: fp._DEFAULT_COLLECTORS[n] for n in sources if n in fp._DEFAULT_COLLECTORS}
        if not subset:
            return False
        alt, _ = fp.compute_machine_id(subset)
    except Exception:
        return False
    return bool(alt) and alt == mid


def _is_legacy_doc(doc: dict) -> bool:
    payload = doc.get("payload") if isinstance(doc, dict) else None
    return isinstance(payload, dict) and "schema" not in payload


def _valid_payload(doc: dict) -> dict | None:
    if not isinstance(doc, dict):
        return None
    payload = doc.get("payload")
    signature = doc.get("signature")
    if not isinstance(payload, dict) or not isinstance(signature, str):
        return None
    if not _payload_machine_ok(payload):
        return None
    expected = _sign(payload, _machine_id)
    if not hmac.compare_digest(signature, expected):
        return None
    if not _parse(payload.get("started_at")) or not _parse(payload.get("expires_at")):
        return None
    return payload


def _normalize(payload: dict) -> dict:
    start = _parse(payload.get("started_at")) or _now()
    expiry = _parse(payload.get("expires_at")) or (start + timedelta(days=TRIAL_DAYS))
    # 有效期必须由开始时间推导，防止只改 expires_at 延长试用。
    expected_expiry = start + timedelta(days=TRIAL_DAYS)
    if expiry > expected_expiry:
        expiry = expected_expiry
    last_seen = _parse(payload.get("last_seen_at")) or start

    return {
        "schema": TRIAL_SCHEMA,
        "license_id": str(payload.get("license_id") or _trial_id(_machine_id, start)),
        "machine_id": _machine_id,
        "fingerprint_sources": list(_fingerprint_sources),
        "customer": "Cliente Trial",
        "issued_at": _fmt(start),
        "expires_at": _fmt(expiry),
        "edition": "trial",
        "trial": True,
        "trial_id": str(payload.get("trial_id") or payload.get("license_id") or _trial_id(_machine_id, start)),
        "started_at": _fmt(start),
        "last_seen_at": _fmt(last_seen),
        "consumed": bool(payload.get("consumed")),
    }


def _trial_id(machine_id: str, started: datetime) -> str:
    raw = f"{machine_id}|{_fmt(started)}|{uuid.uuid4().hex}".encode("utf-8")
    return hashlib.sha256(raw).hexdigest()[:32]


def _tampered_payload(message: str) -> dict:
    now = _now()
    return {
        "schema": TRIAL_SCHEMA,
        "license_id": _trial_id(_machine_id, now),
        "machine_id": _machine_id,
        "fingerprint_sources": list(_fingerprint_sources),
        "customer": "Cliente Trial",
        "issued_at": _fmt(now),
        "expires_at": "1970-01-01T00:00:00Z",
        "edition": "trial",
        "trial": True,
        "trial_id": _trial_id(_machine_id, now),
        "started_at": _fmt(now),
        "last_seen_at": _fmt(now),
        "tampered": True,
        "message": message,
    }


def _write_all(payload: dict) -> None:
    doc = _make_doc(payload, _machine_id)
    for path in _state_paths():
        _write_file(path, doc)
    _write_registry(doc)
    global _last_write_at
    _last_write_at = _now()


def _new_payload() -> dict:
    now = _now()
    return {
        "schema": TRIAL_SCHEMA,
        "license_id": _trial_id(_machine_id, now),
        "machine_id": _machine_id,
        "fingerprint_sources": list(_fingerprint_sources),
        "customer": "Cliente Trial",
        "issued_at": _fmt(now),
        "expires_at": _fmt(now + timedelta(days=TRIAL_DAYS)),
        "edition": "trial",
        "trial": True,
        "trial_id": _trial_id(_machine_id, now),
        "started_at": _fmt(now),
        "last_seen_at": _fmt(now),
        "consumed": False,
    }


def _evaluate(payload: dict) -> dict:
    """检查时间回拨、刷新 last_seen，并返回当前 payload。"""
    global _tampered, _payload

    now = _now()
    start = _parse(payload.get("started_at")) or now
    last_seen = _parse(payload.get("last_seen_at")) or start
    expiry = _parse(payload.get("expires_at")) or start

    if now < start - CLOCK_ROLLBACK_TOLERANCE or now < last_seen - CLOCK_ROLLBACK_TOLERANCE:
        if not _tampered:
            logger.warning(
                "检测到系统时间回拨：started=%s last_seen=%s now=%s",
                _fmt(start), _fmt(last_seen), _fmt(now),
            )
        _tampered = True
        _payload = _tampered_payload("试用状态异常：检测到系统时间回拨，请联系供应商激活正式 License。")
        _write_all(_payload)
        return _payload

    if payload.get("consumed"):
        return payload

    # 时钟正常时只向前推进 last_seen，避免回拨后把记录改小。
    if now > last_seen:
        payload["last_seen_at"] = _fmt(now)
        if _last_write_at is None or now - _last_write_at >= LAST_SEEN_WRITE_INTERVAL:
            _write_all(payload)

    if now > expiry:
        return payload

    return payload


def _load_machine() -> None:
    global _machine_id, _fingerprint_sources
    if _machine_id:
        return
    try:
        _machine_id, _fingerprint_sources = compute_machine_id()
    except FingerprintError as exc:
        raise LicenseError(f"无法采集机器指纹，不能启动试用：{exc}") from exc


def ensure_trial() -> dict:
    """读取或创建 30 天试用状态；损坏/换机/回拨时返回已失效的 payload。"""
    global _payload, _loaded, _tampered

    with _lock:
        if _loaded and _payload is not None:
            return _evaluate(_payload)

        _load_machine()
        docs, had_state, invalid = _load_all()

        valid = [p for p in (_valid_payload(d) for d in docs) if p]
        if valid:
            # 多副本取最早开始时间，防止通过删掉旧副本延长试用。
            valid.sort(key=lambda p: _parse(p.get("started_at")) or _now())
            payload = _normalize(valid[0])
            _payload = payload
            _loaded = True
            _tampered = False
            if invalid:
                logger.warning("发现损坏的试用状态副本，已用有效副本修复")
                _write_all(payload)
            return _evaluate(payload)

        if had_state:
            # 旧版本签出的状态（没有 schema 字段）用当前密钥解不开，这是升级
            # 残留，不是客户篡改：按首次安装重新开始 30 天，避免老客户一升级
            # 就被打成只读。带 schema 却校验不过的，仍然按篡改处理。
            legacy_only = bool(docs) and not invalid and all(_is_legacy_doc(d) for d in docs)
            if not legacy_only:
                # 有状态但全部无效：不重新开始，按已失效处理。
                _payload = _tampered_payload("试用状态无效或已被篡改，请联系供应商激活正式 License。")
                _loaded = True
                _tampered = True
                _write_all(_payload)
                return _payload
            logger.warning("发现旧版试用状态，按首次安装重新开始 30 天试用")

        payload = _new_payload()
        _payload = payload
        _loaded = True
        _tampered = False
        _write_all(payload)
        logger.info("已创建 30 天试用：machine_id=%s expires=%s", _machine_id, payload["expires_at"])
        return payload


def evaluate() -> dict | None:
    with _lock:
        if not _loaded or _payload is None:
            return None
        return _evaluate(_payload)


def is_read_only() -> bool:
    payload = evaluate()
    if not payload:
        return True
    expiry = _parse(payload.get("expires_at"))
    return bool(payload.get("tampered") or payload.get("consumed") or not expiry or _now() > expiry)


def status() -> dict:
    payload = evaluate() or _tampered_payload("试用状态尚未初始化")
    expiry = _parse(payload.get("expires_at"))
    now = _now()
    expired = bool(payload.get("tampered") or not expiry or now > expiry)
    days_left = 0
    if expiry and not expired:
        seconds = (expiry - now).total_seconds()
        days_left = max(0, int((seconds + 86399) // 86400))

    message = (
        payload.get("message")
        or ("Prueba de 30 días finalizada. Active la licencia." if expired
            else f"Prueba de 30 días: quedan {days_left} días.")
    )
    return {
        "status": "expired" if expired else "valid",
        "valid": not expired,
        "read_only": expired,
        "edition": "trial",
        "customer": "Cliente Trial",
        "expires_at": payload.get("expires_at"),
        "days_left": days_left,
        "message": message,
        "trial": True,
        "tampered": bool(payload.get("tampered")),
    }


def consume() -> None:
    """正式 License 激活后作废试用，防止删掉 license.json 再回退到试用。"""
    global _payload

    with _lock:
        if not _payload:
            return
        payload = dict(_payload)
        payload["consumed"] = True
        payload["expires_at"] = "1970-01-01T00:00:00Z"
        payload["last_seen_at"] = _fmt(_now())
        _payload = payload
        _write_all(payload)


def _reset_for_tests() -> None:
    global _payload, _machine_id, _fingerprint_sources, _loaded, _last_write_at, _tampered
    with _lock:
        _payload = None
        _machine_id = ""
        _fingerprint_sources = []
        _loaded = False
        _last_write_at = None
        _tampered = False


__all__ = [
    "TRIAL_DAYS", "ensure_trial", "evaluate", "is_read_only", "status", "consume",
]
