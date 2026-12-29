"""License 授权能力与数量上限（多店多仓 P2 前置）。

- 旧 License 无 `features` / `limits` 字段时默认全部功能、不限数量（能力不缩水）；
- `features: ["all"]` 等价于解锁所有功能；否则只解锁列表中的功能码；
- `limits`: {"stores": N, "terminals": N, "warehouses": N}，缺省/负数表示不限；
- 开发/测试环境（License 闸门关闭）一律视为全部功能、不限数量。
"""

from __future__ import annotations

from typing import Optional

from fastapi import HTTPException
from sqlalchemy import func
from sqlmodel import Session, select

from app.models import PosDevice, Store
from app.services import license_state

# 已定义的功能码（后续 P2/P3 页面与接口按这些码加锁）
FEATURE_MULTI_STORE = "multi_store"          # 多门店 / 多仓库基础（门店、仓库、终端绑店）
FEATURE_STOCK_TRANSFERS = "stock_transfers"  # 仓间调拨
FEATURE_HQ_REPORTS = "hq_reports"            # 总部独立账套与全司合并报表
FEATURE_MULTI_TERMINAL = "multi_terminal"    # 多收银终端 / 分机

ALL_KNOWN_FEATURES = (
    FEATURE_MULTI_STORE,
    FEATURE_STOCK_TRANSFERS,
    FEATURE_HQ_REPORTS,
    FEATURE_MULTI_TERMINAL,
)
LIMIT_KEYS = ("stores", "terminals", "warehouses")
TRIAL_LIMITS = {"stores": 1, "terminals": 1, "warehouses": 1}


def _normalize_features(raw) -> list[str]:
    if raw is None:
        return ["all"]
    if isinstance(raw, str):
        raw = [raw]
    if not isinstance(raw, (list, tuple, set)):
        return ["all"]
    items = [str(item).strip() for item in raw if str(item).strip()]
    if not items:
        return []
    if "all" in items:
        return ["all"]
    return sorted(set(items))


def _normalize_limits(raw) -> dict[str, Optional[int]]:
    limits: dict[str, Optional[int]] = {key: None for key in LIMIT_KEYS}
    if raw is None:
        return limits
    if isinstance(raw, dict):
        for key in LIMIT_KEYS:
            if key not in raw:
                continue
            value = raw.get(key)
            if value is None or value == "":
                limits[key] = None
                continue
            try:
                number = int(value)
            except (TypeError, ValueError):
                limits[key] = None
                continue
            limits[key] = number if number >= 0 else None
    return limits


def entitlements() -> dict:
    """当前运行态的授权能力快照。"""
    source, payload = license_state.current_context()
    if source == "dev" and not license_state.enforcement_enabled():
        return {
            "edition": "dev",
            "features": ["all"],
            "limits": {key: None for key in LIMIT_KEYS},
        }
    if source == "trial":
        return {
            "edition": "trial",
            "features": ["all"],
            "limits": dict(TRIAL_LIMITS),
        }
    payload = payload or {}
    edition = payload.get("edition") or "standard"
    features = _normalize_features(payload.get("features"))
    limits = _normalize_limits(payload.get("limits"))
    return {"edition": edition, "features": features, "limits": limits}


def status_fields() -> dict:
    return entitlements()


def has_feature(code: str) -> bool:
    feats = entitlements()["features"]
    return "all" in feats or code in feats


def limit_for(name: str) -> Optional[int]:
    return entitlements()["limits"].get(name)


def require_feature(code: str) -> None:
    if has_feature(code):
        return
    raise HTTPException(
        status_code=403,
        detail={
            "code": "FEATURE_NOT_LICENSED",
            "feature": code,
            "message": "Su licencia actual no incluye esta función. Contacte para actualizar.",
        },
    )


def count_active_stores(session: Session) -> int:
    return int(
        session.exec(
            select(func.count()).select_from(Store).where(Store.is_active == True)  # noqa: E712
        ).one()
        or 0
    )


def count_bound_terminals(session: Session, excluding_device_id: str | None = None) -> int:
    query = select(func.count()).select_from(PosDevice).where(PosDevice.status == "BOUND")
    if excluding_device_id:
        query = query.where(PosDevice.device_id != excluding_device_id)
    return int(session.exec(query).one() or 0)


def assert_store_capacity(session: Session, *, extra: int = 1) -> None:
    """新增门店前校验授权门店数（默认门店 S01 计入总数）。"""
    limit = limit_for("stores")
    if limit is None:
        return
    current = count_active_stores(session)
    if current + extra > limit:
        raise HTTPException(
            status_code=403,
            detail={
                "code": "STORE_LIMIT_REACHED",
                "limit": limit,
                "current": current,
                "message": f"Su licencia permite {limit} tienda(s). Actualice para agregar más tiendas.",
            },
        )


def assert_terminal_capacity(session: Session, *, excluding_device_id: str | None = None) -> None:
    """绑定/领取新收银终端前校验授权终端数。"""
    limit = limit_for("terminals")
    if limit is None:
        return
    current = count_bound_terminals(session, excluding_device_id=excluding_device_id)
    if current + 1 > limit:
        raise HTTPException(
            status_code=403,
            detail={
                "code": "TERMINAL_LIMIT_REACHED",
                "limit": limit,
                "current": current,
                "message": f"Su licencia permite {limit} terminal(es). Actualice para agregar más equipos.",
            },
        )


def assert_warehouse_capacity(session: Session, *, extra: int = 1) -> None:
    """新增仓库前校验授权仓库数（含默认仓）。"""
    from app.models import Warehouse

    limit = limit_for("warehouses")
    if limit is None:
        return
    current = int(
        session.exec(
            select(func.count()).select_from(Warehouse).where(Warehouse.is_active == True)  # noqa: E712
        ).one()
        or 0
    )
    if current + extra > limit:
        raise HTTPException(
            status_code=403,
            detail={
                "code": "WAREHOUSE_LIMIT_REACHED",
                "limit": limit,
                "current": current,
                "message": f"Su licencia permite {limit} almacén(es). Actualice para agregar más almacenes.",
            },
        )