"""运行时能力：前端据此决定只读横幅、隐藏写入口。"""

from __future__ import annotations

from datetime import datetime, timezone

from fastapi import APIRouter

from app import __version__
from app.config import (
    DEPLOY_MODE,
    IS_MIRROR,
    MIRROR_STALE_AFTER_MINUTES,
)
from app.services.sync_state import read_sync_state

router = APIRouter(tags=["capabilities"])


@router.get("/api/capabilities")
def get_capabilities():
    if IS_MIRROR:
        state = read_sync_state()
        return {
            "mode": "mirror",
            "readonly": True,
            "data_as_of": state.get("data_as_of"),
            "stale": bool(state.get("stale", True)),
            "stale_after_minutes": MIRROR_STALE_AFTER_MINUTES,
            "age_seconds": state.get("age_seconds"),
            "last_error": state.get("last_error") or "",
            "can_export": False,
            "version": __version__,
        }

    now = datetime.now(timezone.utc).isoformat()
    return {
        "mode": DEPLOY_MODE,
        "readonly": False,
        "data_as_of": now,
        "stale": False,
        "stale_after_minutes": MIRROR_STALE_AFTER_MINUTES,
        "age_seconds": 0,
        "last_error": "",
        "can_export": True,
        "version": __version__,
    }
