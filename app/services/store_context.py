"""当前请求的门店上下文解析（多店多仓 P2）。

优先级：
1. 收银终端已绑定门店 → 固定用终端门店（收银台门店不随后台切店）；
2. 请求头 X-Store-Id（门店 id 或 code）；
3. 默认门店 S01。

权限：
- 管理员账号可切任意门店；
- 员工账号有 staff_store_access 授权记录时，只能进入被授权且启用的门店；
- 员工账号没有授权记录时（老账号兼容），只能使用默认门店 S01。
"""

from __future__ import annotations

from typing import Optional

from fastapi import HTTPException
from sqlmodel import Session, select

from app.models import AdminUser, PosDevice, StaffStoreAccess, StaffUser, Store, Warehouse
from app import terminal as terminal_ctx
from app.services.inventory_balance import ensure_default_context


def _lookup_store(session: Session, raw: str) -> Optional[Store]:
    value = (raw or "").strip()
    if not value:
        return None
    try:
        store_id = int(value)
    except (TypeError, ValueError):
        return session.exec(
            select(Store).where(Store.code == value.upper())
        ).first()
    return session.get(Store, store_id)


def _is_admin_username(session: Session, username: str) -> bool:
    if not username:
        return False
    return session.exec(select(AdminUser).where(AdminUser.username == username)).first() is not None


def is_admin_actor(session: Session, actor) -> bool:
    """统一管理员判定：管理员角色 + 非员工账号（与 deps 真实账号口径一致）。"""
    role = getattr(actor, "role", "") if actor is not None else ""
    if role in ("admin", "super_admin"):
        return True
    username = getattr(actor, "username", "") if actor is not None else ""
    if username:
        staff = session.exec(select(StaffUser).where(StaffUser.username == username)).first()
        if staff is None:
            return session.exec(select(AdminUser).where(AdminUser.username == username)).first() is not None
    return False


def allowed_store_ids(session: Session, actor) -> Optional[set[int]]:
    """员工可访问门店 id 集合；管理员返回 None（不限制）。"""
    if is_admin_actor(session, actor):
        return None
    username = getattr(actor, "username", "") if actor is not None else ""
    staff = (
        session.exec(select(StaffUser).where(StaffUser.username == username)).first()
        if username else None
    )
    if staff is not None:
        rows = session.exec(
            select(StaffStoreAccess).where(
                StaffStoreAccess.staff_id == staff.id,
                StaffStoreAccess.is_active == True,  # noqa: E712
            )
        ).all()
        if rows:
            return {int(row.store_id) for row in rows}
    try:
        default_store, _warehouse, _ledger = ensure_default_context(session)
        return {int(default_store.id)}
    except Exception:
        return set()


def allowed_warehouse_ids(session: Session, actor) -> Optional[set[int]]:
    """员工可操作仓库：授权门店当前启用的默认销售仓；管理员 None。"""
    store_ids = allowed_store_ids(session, actor)
    if store_ids is None:
        return None
    result: set[int] = set()
    for store_id in store_ids:
        store = session.get(Store, store_id)
        if store is None or not store.is_active:
            continue
        try:
            result.add(int(store_warehouse_id(session, store)))
        except Exception:
            continue
    return result


def resolve_request_warehouse(session: Session, actor, requested: Optional[str]) -> tuple[Store, int]:
    """解析当前请求门店及其默认仓库 id（兼容无 X-Store-Id 的旧调用）。"""
    store = resolve_active_store(session, actor=actor, requested=requested)
    return store, store_warehouse_id(session, store)


def resolve_active_store(session: Session, *, actor=None, requested: Optional[str] = None) -> Store:
    if not isinstance(requested, str):
        requested = None
    default_store, _warehouse, _ledger = ensure_default_context(session)

    # 1. 收银终端绑定门店优先
    device_id = ""
    try:
        device_id = terminal_ctx.current_device_id() or ""
    except Exception:
        device_id = ""
    if device_id:
        device = session.exec(select(PosDevice).where(PosDevice.device_id == device_id)).first()
        if device is not None and device.status == "BOUND" and device.store_id:
            bound = session.get(Store, device.store_id)
            if bound is not None and bound.is_active:
                return bound

    target = default_store
    if requested:
        found = _lookup_store(session, requested)
        if found is None:
            raise HTTPException(status_code=404, detail="Tienda no encontrada")
        if not found.is_active:
            raise HTTPException(status_code=400, detail="La tienda seleccionada está inactiva")
        target = found

    username = getattr(actor, "username", "") if actor is not None else ""
    try:
        is_admin = is_admin_actor(session, actor)
        staff = (
            None
            if (not username or is_admin)
            else session.exec(select(StaffUser).where(StaffUser.username == username)).first()
        )
    except Exception:
        # 自定义精简库（测试/迁移中）缺少账号表时不做限制，避免影响老路径
        is_admin, staff = False, None
    if username and not is_admin:
        if staff is not None:
            access_rows = session.exec(
                select(StaffStoreAccess).where(
                    StaffStoreAccess.staff_id == staff.id,
                    StaffStoreAccess.is_active == True,  # noqa: E712
                )
            ).all()
            allowed = {row.store_id for row in access_rows}
            if access_rows:
                if target.id not in allowed:
                    raise HTTPException(
                        status_code=403,
                        detail={
                            "code": "STORE_ACCESS_DENIED",
                            "message": "No tiene permiso para operar en esta tienda.",
                        },
                    )
            elif target.id != default_store.id:
                raise HTTPException(
                    status_code=403,
                    detail={
                        "code": "STORE_ACCESS_DENIED",
                        "message": "No tiene permiso para operar en esta tienda.",
                    },
                )
    return target


def store_warehouse_id(session: Session, store: Store) -> int:
    """门店的默认销售仓 id；缺失时回退默认仓。"""
    if store.default_warehouse_id:
        warehouse = session.get(Warehouse, store.default_warehouse_id)
        if warehouse is not None and warehouse.is_active:
            return int(warehouse.id)
    default_store, default_warehouse, _ledger = ensure_default_context(session)
    return int(default_warehouse.id)


def attribution_for_store(session: Session, store: Store) -> tuple[int, int]:
    """返回 (store_id, ledger_id)；门店未绑账套时回退默认账套 L-S01。"""
    ledger_id = store.ledger_id
    if not ledger_id:
        _default_store, _warehouse, ledger = ensure_default_context(session)
        ledger_id = ledger.id
    return int(store.id), int(ledger_id)


def safe_terminal_attribution(session: Session) -> tuple[Optional[int], Optional[int]]:
    """后台/服务层写单据时的门店归属：优先收银终端绑定店，异常时回退默认店。"""
    try:
        store = resolve_active_store(session)
        return attribution_for_store(session, store)
    except Exception:
        try:
            default_store, _warehouse, _ledger = ensure_default_context(session)
            return attribution_for_store(session, default_store)
        except Exception:
            return None, None
