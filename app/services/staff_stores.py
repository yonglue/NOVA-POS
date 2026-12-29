"""员工多店授权服务（staff_store_access）。"""

from __future__ import annotations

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
            }
            for store in stores
        ],
        "store_ids": [row.store_id for row in rows],
    }


def set_staff_store_access(session: Session, employee_id: int, store_ids: list[int]) -> dict:
    _employee, staff = staff_for_employee(session, employee_id)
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
    for store_id in requested:
        row = by_store.get(store_id)
        if row is None:
            session.add(
                StaffStoreAccess(
                    staff_id=staff.id,
                    store_id=store_id,
                    role=staff.role or "cashier",
                    is_active=True,
                )
            )
        elif not row.is_active:
            row.is_active = True
            session.add(row)
    session.flush()
    return list_staff_store_access(session, employee_id)
