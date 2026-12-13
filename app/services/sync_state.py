"""云端镜像的数据新鲜度状态。

接收脚本在切库成功后原子写入一个 JSON 文件；API 只读这个文件，
`data_as_of` 取本地 dump 开始时间，不取云端恢复完成时间。
"""

from __future__ import annotations

import json
import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from app.config import MIRROR_STALE_AFTER_MINUTES, SYNC_STATE_FILE


def _parse_ts(raw: Any) -> datetime | None:
    if not raw:
        return None
    try:
        value = str(raw).strip().replace("Z", "+00:00")
        parsed = datetime.fromisoformat(value)
        if parsed.tzinfo is None:
            parsed = parsed.replace(tzinfo=timezone.utc)
        return parsed.astimezone(timezone.utc)
    except Exception:
        return None


def read_sync_state(path: Path | str | None = None) -> dict:
    target = Path(path or SYNC_STATE_FILE)
    if not target.is_file():
        return {
            "data_as_of": None,
            "stale": True,
            "age_seconds": None,
            "last_success_at": None,
            "last_error": "sync_state_missing",
            "alembic_revision": None,
            "dump_size": None,
        }
    try:
        payload = json.loads(target.read_text(encoding="utf-8"))
    except Exception as exc:
        return {
            "data_as_of": None,
            "stale": True,
            "age_seconds": None,
            "last_success_at": None,
            "last_error": f"sync_state_invalid: {exc}",
            "alembic_revision": None,
            "dump_size": None,
        }

    data_as_of = payload.get("data_as_of") or payload.get("last_success_at")
    parsed = _parse_ts(data_as_of)
    age_seconds = None
    stale = True
    if parsed is not None:
        age_seconds = max(0, int((datetime.now(timezone.utc) - parsed).total_seconds()))
        stale = age_seconds > MIRROR_STALE_AFTER_MINUTES * 60

    return {
        **payload,
        "data_as_of": data_as_of,
        "stale": stale,
        "age_seconds": age_seconds,
        "last_success_at": payload.get("last_success_at") or data_as_of,
        "last_error": payload.get("last_error") or "",
    }


def write_sync_state(payload: dict, path: Path | str | None = None) -> Path:
    """原子写入；接收脚本和测试共用。"""
    target = Path(path or SYNC_STATE_FILE)
    target.parent.mkdir(parents=True, exist_ok=True)
    tmp = target.with_name(target.name + ".tmp")
    tmp.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True),
        encoding="utf-8",
    )
    os.replace(tmp, target)
    try:
        target.chmod(0o600)
    except OSError:
        pass
    return target
