"""运行时能力：前端据此决定只读横幅、隐藏写入口。"""

from __future__ import annotations

from datetime import datetime, timezone

from fastapi import APIRouter, Depends
from sqlmodel import Session

from app import __version__
from app.config import (
    DEPLOY_MODE,
    IS_MIRROR,
    MIRROR_STALE_AFTER_MINUTES,
)
from app.database import get_session
from app.services.config_service import normalize_cash_control_mode, read_system_settings
from app.services.sync_state import read_sync_state

router = APIRouter(tags=["capabilities"])


def _entitlements_snapshot() -> dict:
    from app.services import entitlements

    return entitlements.status_fields()


def _cash_control_mode(session: Session) -> str:
    """只读读取管控模式；镜像库只做 SELECT，无记录/未迁移回退 strict。"""
    try:
        settings = read_system_settings(session)
        return normalize_cash_control_mode(
            getattr(settings, "cash_control_mode", None) if settings else None
        )
    except Exception:
        return "strict"


def _client_credit_control_enabled(session: Session) -> bool:
    """只读读取客户账期与额度总开关；镜像库只做 SELECT，无记录/未迁移回退 True。"""
    try:
        settings = read_system_settings(session)
        if settings is None:
            return True
        value = getattr(settings, "client_credit_control_enabled", True)
        return True if value is None else bool(value)
    except Exception:
        return True


@router.get("/api/capabilities")
def get_capabilities(session: Session = Depends(get_session)):
    cash_control_mode = _cash_control_mode(session)
    client_credit_control_enabled = _client_credit_control_enabled(session)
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
            "cash_control_mode": cash_control_mode,
            "client_credit_control_enabled": client_credit_control_enabled,
            "entitlements": _entitlements_snapshot(),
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
        "cash_control_mode": cash_control_mode,
        "client_credit_control_enabled": client_credit_control_enabled,
        "entitlements": _entitlements_snapshot(),
    }
