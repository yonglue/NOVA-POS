"""员工多店授权服务（staff_store_access）。"""

from __future__ import annotations

import json

from fastapi import HTTPException
from sqlmodel import Session, select

from app.models import Employee, StaffStoreAccess, StaffUser, Store


def staff_for_employee(session: Session, employee_id: int) -> tuple[Employee, StaffUser]:
    employee = session.get(Employee, employee_id)
    if employee is None:
        raise HTTPException(status_code=404, detail="Empleado no encontrado")
    if not employee.user_id:
        raise HTTPException(
            status_code=400,
            detail="El empleado no tiene una cuenta de sistema vinculada",
        )
    staff = session.get(StaffUser, employee.user_id)
    if staff is None:
        raise HTTPException(status_code=400, detail="La cuenta de sistema vinculada no existe")
    return employee, staff


def list_staff_store_access(session: Session, employee_id: int) -> dict:
    _employee, staff = staff_for_employee(session, employee_id)
    stores = session.exec(
        select(Store).where(Store.is_active == True).order_by(Store.code.asc())  # noqa: E712
    ).all()
    rows = session.exec(
        select(StaffStoreAccess).where(
            StaffStoreAccess.staff_id == staff.id,
            StaffStoreAccess.is_active == True,  # noqa: E712
        )
    ).all()
    assigned = {row.store_id: row for row in rows}
    return {
        "staff_id": staff.id,
        "username": staff.username,
        "default_store_allowed": True,
        "stores": [
            {
                "id": store.id,
                "code": store.code,
                "name": store.name,
                "assigned": store.id in assigned,
                "role": assigned[store.id].role if store.id in assigned else None,
                "permissions": (
                    _parse_permissions(assigned[store.id].permissions_json)
                    if store.id in assigned
                    else []
                ),
            }
            for store in stores
        ],
        "store_ids": [row.store_id for row in rows],
    }


def _parse_permissions(raw: str | None) -> list[str]:
    import json

    try:
        data = json.loads(raw or "[]")
        return [str(x) for x in data] if isinstance(data, list) else []
    except Exception:
        return []


_ALLOWED_STORE_ROLES = {"staff", "cashier", "warehouse", "manager", "accountant"}


def set_staff_store_access(
    session: Session,
    employee_id: int,
    store_ids: list[int],
    grants: list[dict] | None = None,
) -> dict:
    _employee, staff = staff_for_employee(session, employee_id)
    if grants is not None:
        store_ids = []
        for g in grants:
            sid = (g or {}).get("store_id")
            if sid not in store_ids:
                store_ids.append(sid)
    requested: list[int] = []
    for raw in store_ids or []:
        try:
            store_id = int(raw)
        except (TypeError, ValueError):
            raise HTTPException(status_code=400, detail="Tienda inválida")
        if store_id not in requested:
            requested.append(store_id)
    if requested:
        found = session.exec(
            select(Store).where(Store.id.in_(requested), Store.is_active == True)  # noqa: E712
        ).all()
        if len(found) != len(requested):
            raise HTTPException(status_code=400, detail="Una o más tiendas no existen o están inactivas")
    existing = session.exec(
        select(StaffStoreAccess).where(StaffStoreAccess.staff_id == staff.id)
    ).all()
    by_store = {row.store_id: row for row in existing}
    for row in existing:
        if row.store_id not in requested:
            row.is_active = False
            session.add(row)
    grants_by_store = {}
    for g in grants or []:
        try:
            grants_by_store[int((g or {}).get("store_id"))] = g or {}
        except (TypeError, ValueError):
            continue
    for store_id in requested:
        row = by_store.get(store_id)
        grant = grants_by_store.get(store_id)
        if row is None:
            row = StaffStoreAccess(
                staff_id=staff.id,
                store_id=store_id,
                role=staff.role if staff.role in _ALLOWED_STORE_ROLES else "cashier",
                permissions_json=staff.permissions_json or "[]",
                is_active=True,
            )
            session.add(row)
        elif not row.is_active:
            row.is_active = True
            session.add(row)
        if grant is not None:
            role = str(grant.get("role") or "").strip()
            if role:
                if role not in _ALLOWED_STORE_ROLES:
                    raise HTTPException(status_code=400, detail="Rol de tienda inválido")
                row.role = role
            if "permissions" in grant:
                perms = grant.get("permissions")
                if perms is None:
                    perms = []
                if not isinstance(perms, list):
                    raise HTTPException(status_code=400, detail="Permisos de tienda inválidos")
                row.permissions_json = json_dumps_permissions(perms)
                session.add(row)
    session.flush()
    return list_staff_store_access(session, employee_id)


def json_dumps_permissions(perms: list) -> str:
    return json.dumps([str(x) for x in perms], ensure_ascii=False)
