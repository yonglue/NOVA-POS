"""仓间调拨接口（多店多仓 P3）。"""

from __future__ import annotations

from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from pydantic import BaseModel, Field
from sqlmodel import Session

from app.database import get_session
from app.deps import Actor, get_current_actor, has_permission
from app.services import entitlements, stock_transfers

router = APIRouter(tags=["stock-transfers"])


class TransferItemInput(BaseModel):
    part_id: Optional[int] = None
    code: Optional[str] = None
    brand: Optional[str] = "GENERAL"
    quantity: float = Field(gt=0)


class TransferCreatePayload(BaseModel):
    from_warehouse_id: int
    to_warehouse_id: int
    items: List[TransferItemInput] = Field(default_factory=list)
    notes: Optional[str] = ""


class TransferRejectPayload(BaseModel):
    reason: Optional[str] = ""


@router.get("/api/transfers")
def list_transfers(
    status: Optional[str] = Query(default=None),
    warehouse_id: Optional[int] = Query(default=None),
    limit: int = Query(200, ge=1, le=1000),
    offset: int = Query(0, ge=0),
    session: Session = Depends(get_session),
    _actor: Actor = Depends(get_current_actor),
):
    return {"items": stock_transfers.list_transfers(
        session, status=status, warehouse_id=warehouse_id, limit=limit, offset=offset
    )}


@router.get("/api/transfers/{transfer_id}")
def get_transfer(
    transfer_id: int,
    session: Session = Depends(get_session),
    _actor: Actor = Depends(get_current_actor),
):
    tr = stock_transfers.get_transfer(session, transfer_id)
    return stock_transfers.serialize_transfer(session, tr)


@router.get("/api/transfers/{transfer_id}/voucher.pdf")
def download_transfer_voucher(
    transfer_id: int,
    session: Session = Depends(get_session),
    _actor: Actor = Depends(get_current_actor),
):
    """调拨货物移动凭证（P5 税务分店）：仅发出后（在途/已接收）可打印。"""
    entitlements.require_feature(entitlements.FEATURE_STOCK_TRANSFERS)
    tr = stock_transfers.get_transfer(session, transfer_id)
    if tr.status not in ("IN_TRANSIT", "RECEIVED"):
        raise HTTPException(status_code=409, detail="Solo se puede imprimir la guía después de despachar el traslado")
    from app.services.transfer_voucher_pdf import build_transfer_voucher_pdf

    pdf_bytes = build_transfer_voucher_pdf(session, tr)
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={
            "Content-Disposition": f'inline; filename="Traslado_{tr.transfer_no}.pdf"'
        },
    )


@router.post("/api/transfers")
def create_transfer(
    payload: TransferCreatePayload,
    session: Session = Depends(get_session),
    actor: Actor = Depends(get_current_actor),
):
    entitlements.require_feature(entitlements.FEATURE_STOCK_TRANSFERS)
    can_dispatch = has_permission(actor, "parts:stock_adjust") or actor.role in ("admin", "super_admin")
    tr = stock_transfers.create_transfer(
        session,
        from_warehouse_id=payload.from_warehouse_id,
        to_warehouse_id=payload.to_warehouse_id,
        items=[i.model_dump() for i in payload.items],
        actor_name=actor.username,
        can_dispatch=can_dispatch,
        notes=payload.notes or "",
    )
    session.commit()
    session.refresh(tr)
    return stock_transfers.serialize_transfer(session, tr)


@router.post("/api/transfers/{transfer_id}/approve")
def approve_transfer(
    transfer_id: int,
    session: Session = Depends(get_session),
    actor: Actor = Depends(get_current_actor),
):
    if not (has_permission(actor, "parts:stock_adjust") or actor.role in ("admin", "super_admin")):
        raise HTTPException(status_code=403, detail="Sin permiso para aprobar traslados")
    tr = stock_transfers.approve_transfer(session, transfer_id, actor.username)
    session.commit()
    session.refresh(tr)
    return stock_transfers.serialize_transfer(session, tr)


@router.post("/api/transfers/{transfer_id}/dispatch")
def dispatch_transfer(
    transfer_id: int,
    session: Session = Depends(get_session),
    actor: Actor = Depends(get_current_actor),
):
    if not (has_permission(actor, "parts:stock_adjust") or actor.role in ("admin", "super_admin")):
        raise HTTPException(status_code=403, detail="Sin permiso para despachar traslados")
    tr = stock_transfers.dispatch_transfer(session, transfer_id, actor.username)
    session.commit()
    session.refresh(tr)
    return stock_transfers.serialize_transfer(session, tr)


@router.post("/api/transfers/{transfer_id}/receive")
def receive_transfer(
    transfer_id: int,
    session: Session = Depends(get_session),
    actor: Actor = Depends(get_current_actor),
):
    if not (has_permission(actor, "parts:stock_adjust") or actor.role in ("admin", "super_admin")):
        raise HTTPException(status_code=403, detail="Sin permiso para recibir traslados")
    tr = stock_transfers.receive_transfer(session, transfer_id, actor.username)
    session.commit()
    session.refresh(tr)
    return stock_transfers.serialize_transfer(session, tr)


@router.post("/api/transfers/{transfer_id}/reject")
def reject_transfer(
    transfer_id: int,
    payload: Optional[TransferRejectPayload] = None,
    session: Session = Depends(get_session),
    actor: Actor = Depends(get_current_actor),
):
    if not (has_permission(actor, "parts:stock_adjust") or actor.role in ("admin", "super_admin")):
        raise HTTPException(status_code=403, detail="Sin permiso para rechazar traslados")
    tr = stock_transfers.reject_transfer(
        session, transfer_id, actor.username, reason=(payload.reason if payload else "") or ""
    )
    session.commit()
    session.refresh(tr)
    return stock_transfers.serialize_transfer(session, tr)


@router.post("/api/transfers/{transfer_id}/cancel")
def cancel_transfer(
    transfer_id: int,
    session: Session = Depends(get_session),
    actor: Actor = Depends(get_current_actor),
):
    can_manage = has_permission(actor, "parts:stock_adjust") or actor.role in ("admin", "super_admin")
    tr = stock_transfers.cancel_transfer(session, transfer_id, actor.username, can_manage=can_manage)
    session.commit()
    session.refresh(tr)
    return stock_transfers.serialize_transfer(session, tr)
