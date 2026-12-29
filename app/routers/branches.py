"""门店与仓库管理接口（多店多仓 P2）。"""

from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, Field
from sqlmodel import Session

from app.database import get_session
from app.deps import Actor, RequirePermission, get_current_actor
from app.services import branches
from app.services.audit import audit_detail, log_action

router = APIRouter(tags=["branches"])


class StoreCreatePayload(BaseModel):
    code: str = Field(min_length=1, max_length=24)
    name: str = Field(min_length=1, max_length=160)
    rif: str = Field(default="", max_length=40)
    address: str = Field(default="", max_length=300)
    phone: str = Field(default="", max_length=40)
    logo: str = Field(default="", max_length=500)
    default_warehouse_id: Optional[int] = None
    ledger_id: Optional[int] = None


class StoreUpdatePayload(BaseModel):
    name: Optional[str] = Field(default=None, max_length=160)
    rif: Optional[str] = Field(default=None, max_length=40)
    address: Optional[str] = Field(default=None, max_length=300)
    phone: Optional[str] = Field(default=None, max_length=40)
    logo: Optional[str] = Field(default=None, max_length=500)
    default_warehouse_id: Optional[int] = None
    is_active: Optional[bool] = None


class WarehouseCreatePayload(BaseModel):
    code: str = Field(min_length=1, max_length=24)
    name: str = Field(min_length=1, max_length=160)
    kind: str = Field(default="HQ", max_length=16)
    ledger_id: Optional[int] = None
    transit_target_warehouse_id: Optional[int] = None


class WarehouseUpdatePayload(BaseModel):
    name: Optional[str] = Field(default=None, max_length=160)
    ledger_id: Optional[int] = None
    transit_target_warehouse_id: Optional[int] = None
    is_active: Optional[bool] = None


@router.get("/api/stores")
def get_stores(
    include_inactive: bool = Query(False),
    session: Session = Depends(get_session),
    _actor: Actor = Depends(get_current_actor),
):
    return {"items": branches.list_stores(session, include_inactive=include_inactive)}


@router.post("/api/stores")
def post_store(
    payload: StoreCreatePayload,
    session: Session = Depends(get_session),
    actor: Actor = Depends(RequirePermission("settings:manage")),
):
    data = branches.create_store(
        session,
        code=payload.code,
        name=payload.name,
        rif=payload.rif,
        address=payload.address,
        phone=payload.phone,
        logo=payload.logo,
        default_warehouse_id=payload.default_warehouse_id,
        ledger_id=payload.ledger_id,
    )
    log_action(
        session,
        username=actor.username,
        role=actor.role,
        action="STORE_CREATE",
        details=audit_detail("Tienda creada: {code}", code=data["code"]),
    )
    session.commit()
    return data


@router.patch("/api/stores/{store_id}")
def patch_store(
    store_id: int,
    payload: StoreUpdatePayload,
    session: Session = Depends(get_session),
    actor: Actor = Depends(RequirePermission("settings:manage")),
):
    data = branches.update_store(
        session, store_id, payload.model_dump(exclude_unset=True)
    )
    log_action(
        session,
        username=actor.username,
        role=actor.role,
        action="STORE_UPDATE",
        details=audit_detail("Tienda actualizada: {code}", code=data["code"]),
    )
    session.commit()
    return data


@router.get("/api/warehouses")
def get_warehouses(
    include_inactive: bool = Query(False),
    session: Session = Depends(get_session),
    _actor: Actor = Depends(get_current_actor),
):
    return {"items": branches.list_warehouses(session, include_inactive=include_inactive)}


@router.post("/api/warehouses")
def post_warehouse(
    payload: WarehouseCreatePayload,
    session: Session = Depends(get_session),
    actor: Actor = Depends(RequirePermission("settings:manage")),
):
    data = branches.create_warehouse(
        session,
        code=payload.code,
        name=payload.name,
        kind=payload.kind,
        ledger_id=payload.ledger_id,
        transit_target_warehouse_id=payload.transit_target_warehouse_id,
    )
    log_action(
        session,
        username=actor.username,
        role=actor.role,
        action="WAREHOUSE_CREATE",
        details=audit_detail("Almacén creado: {code}", code=data["code"]),
    )
    session.commit()
    return data


@router.patch("/api/warehouses/{warehouse_id}")
def patch_warehouse(
    warehouse_id: int,
    payload: WarehouseUpdatePayload,
    session: Session = Depends(get_session),
    actor: Actor = Depends(RequirePermission("settings:manage")),
):
    data = branches.update_warehouse(
        session, warehouse_id, payload.model_dump(exclude_unset=True)
    )
    log_action(
        session,
        username=actor.username,
        role=actor.role,
        action="WAREHOUSE_UPDATE",
        details=audit_detail("Almacén actualizado: {code}", code=data["code"]),
    )
    session.commit()
    return data
