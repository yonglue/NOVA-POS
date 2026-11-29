"""税控 API：待开票队列、Mock 补开正单、已开票列表。"""

from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlmodel import Session, select

from app.database import get_session
from app.deps import Actor, RequirePermission
from app.fiscal.models import FiscalDocument, FiscalTerminal
from app.fiscal.service import (
    FiscalDomainError,
    issue_mock_invoice,
    list_documents,
    list_pending_orders,
    request_invoice,
    serialize_document,
    serialize_pending_order,
)
from app.models import Order
from app.services.audit import log_action

router = APIRouter(tags=["税控"])


class FiscalInvoicePayload(BaseModel):
    reason: Optional[str] = Field(default=None, max_length=300)


@router.get("/api/fiscal/pending-invoices")
def get_pending_invoices(
    q: Optional[str] = Query(None, description="搜索单号或客户名"),
    limit: int = Query(200, ge=1, le=500),
    session: Session = Depends(get_session),
    actor: Actor = Depends(RequirePermission("pos:access")),
):
    orders = list_pending_orders(session, q=q, limit=limit)
    return {
        "items": [serialize_pending_order(order) for order in orders],
        "total": len(orders),
    }


@router.get("/api/fiscal/documents")
def get_fiscal_documents(
    limit: int = Query(200, ge=1, le=500),
    status: Optional[str] = Query(None, max_length=30),
    session: Session = Depends(get_session),
    actor: Actor = Depends(RequirePermission("pos:access")),
):
    docs = list_documents(session, limit=limit, status=status)
    order_ids = {doc.order_id for doc in docs if doc.order_id}
    orders = {}
    if order_ids:
        orders = {
            order.id: order
            for order in session.exec(
                select(Order).where(Order.id.in_(order_ids))
            ).all()
        }
    return {
        "items": [serialize_document(doc, orders.get(doc.order_id)) for doc in docs],
        "total": len(docs),
    }


@router.get("/api/fiscal/terminals")
def get_fiscal_terminals(
    session: Session = Depends(get_session),
    actor: Actor = Depends(RequirePermission("pos:access")),
):
    terminals = list(
        session.exec(select(FiscalTerminal).order_by(FiscalTerminal.id.asc())).all()
    )
    return {
        "items": [
            {
                "id": t.id,
                "code": t.code,
                "name": t.name,
                "driver_key": t.driver_key,
                "brand": t.brand,
                "model": t.model,
                "fiscal_serial": t.fiscal_serial,
                "connection_type": t.connection_type,
                "status": t.status,
                "enabled": t.enabled,
                "is_default": t.is_default,
                "last_invoice_no": t.last_invoice_no,
            }
            for t in terminals
        ],
        "total": len(terminals),
    }


@router.post("/api/fiscal/orders/{order_id}/request")
def request_order_invoice(
    order_id: int,
    session: Session = Depends(get_session),
    actor: Actor = Depends(RequirePermission("pos:checkout")),
):
    """把内部销售单标记为待补开正单，不扣库存、不计收入。"""
    order = session.get(Order, order_id)
    if not order:
        raise HTTPException(status_code=404, detail="Pedido no encontrado")
    try:
        request_invoice(session, order)
        session.commit()
    except FiscalDomainError as exc:
        session.rollback()
        raise HTTPException(
            status_code=exc.status_code,
            detail={"code": exc.code, "message": exc.message},
        )
    log_action(
        session,
        actor.username,
        actor.role,
        "FISCAL_INVOICE_REQUESTED",
        f"Solicitud de factura fiscal para {order.order_no}",
    )
    return {"status": "success", "order_no": order.order_no, "billing_status": order.billing_status}


@router.post("/api/fiscal/orders/{order_id}/invoice")
def issue_order_invoice(
    order_id: int,
    payload: Optional[FiscalInvoicePayload] = None,
    session: Session = Depends(get_session),
    actor: Actor = Depends(RequirePermission("pos:checkout")),
):
    """Mock 补开正单：只生成 FiscalDocument，不改订单性质、不重复扣库存。"""
    order = session.get(Order, order_id)
    if not order:
        raise HTTPException(status_code=404, detail="Pedido no encontrado")
    try:
        doc = issue_mock_invoice(
            session, order, actor=actor.username, reason=(payload.reason if payload else None)
        )
        session.commit()
        session.refresh(doc)
    except FiscalDomainError as exc:
        session.rollback()
        raise HTTPException(
            status_code=exc.status_code,
            detail={"code": exc.code, "message": exc.message},
        )

    order = session.get(Order, order_id)
    log_action(
        session,
        actor.username,
        actor.role,
        "FISCAL_INVOICE_ISSUED",
        f"Factura Mock {doc.fiscal_invoice_no} para {order.order_no if order else order_id}",
    )
    return {
        "status": "success",
        "document": serialize_document(doc, order),
        "billing_status": order.billing_status if order else None,
        "mock": True,
    }
