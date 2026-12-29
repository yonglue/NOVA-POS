"""员工多店授权管理接口（多店多仓 P2）。"""

from __future__ import annotations

from typing import List

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlmodel import Session

from app.database import get_session
from app.deps import Actor, RequirePermission
from app.services import staff_stores
from app.services.audit import audit_detail, log_action

router = APIRouter(tags=["staff-store-access"])


class StaffStoreGrant(BaseModel):
    store_id: int
    role: str | None = None
    permissions: List[str] | None = None


class StaffStoresPayload(BaseModel):
    store_ids: List[int] = Field(default_factory=list)
    stores: List[StaffStoreGrant] | None = None


@router.get("/api/employees/{employee_id}/stores")
def get_employee_stores(
    employee_id: int,
    session: Session = Depends(get_session),
    _actor: Actor = Depends(RequirePermission("users:manage")),
):
    return staff_stores.list_staff_store_access(session, employee_id)


@router.put("/api/employees/{employee_id}/stores")
def put_employee_stores(
    employee_id: int,
    payload: StaffStoresPayload,
    session: Session = Depends(get_session),
    actor: Actor = Depends(RequirePermission("users:manage")),
):
    data = staff_stores.set_staff_store_access(
        session,
        employee_id,
        payload.store_ids,
        grants=[g.model_dump(exclude_unset=True) for g in payload.stores] if payload.stores is not None else None,
    )
    log_action(
        session,
        username=actor.username,
        role=actor.role,
        action="STAFF_STORES_UPDATE",
        details=audit_detail(
            "Acceso a tiendas actualizado: usuario={username}, tiendas={stores}",
            username=data["username"],
            stores=",".join(str(i) for i in data["store_ids"]),
        ),
    )
    session.commit()
    return data
