"""税控 API：终端配置、待开票队列、真实/Mock 补开正单、已开票列表。"""

from datetime import datetime
from typing import Literal, Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlmodel import Session, select

from app.database import get_session
from app.deps import Actor, RequirePermission
from app.fiscal.drivers.base import FiscalDriverError
from app.fiscal.drivers.factory import build_driver
from app.fiscal.models import FiscalDocument, FiscalTerminal
from app.fiscal.service import (
    FiscalDomainError,
    get_terminal,
    issue_order_invoice as issue_invoice_service,
    list_documents,
    list_pending_orders,
    request_invoice,
    resolve_manual_invoice,
    serialize_document,
    serialize_pending_order,
    upsert_terminal,
)
from app.models import Order
from app.services.audit import log_action
from app.utils.timezone import VENEZUELA_TZ

router = APIRouter(tags=["税控"])


class FiscalInvoicePayload(BaseModel):
    reason: Optional[str] = Field(default=None, max_length=300)
    # 不传则用默认终端；指定真实终端后 outcome 只能是 success。
    terminal_id: Optional[int] = Field(default=None, ge=1)
    # 仅 Mock 驱动使用：success / failed / timeout，便于演练失败与 UNKNOWN。
    outcome: Literal["success", "failed", "timeout"] = "success"


class FiscalTerminalPayload(BaseModel):
    code: str = Field(min_length=1, max_length=40)
    name: str = Field(min_length=1, max_length=120)
    driver_key: Literal["hka80", "rigazsa_serial", "rigazsa_dll"]
    port: Optional[str] = Field(default=None, max_length=200)
    fiscal_serial: Optional[str] = Field(default=None, max_length=80)
    cashier_secret: Optional[str] = Field(default=None, max_length=20)
    payment_methods: Optional[dict[str, str]] = None
    allow_z: bool = False
    is_default: bool = True
    enabled: bool = True


class FiscalManualResolvePayload(BaseModel):
    invoice_no: str = Field(min_length=1, max_length=40)
    control_no: str = Field(min_length=1, max_length=60)
    issued_at: Optional[str] = Field(default=None, max_length=30)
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
                "last_status_at": t.last_status_at.strftime("%Y-%m-%d %H:%M:%S")
                if t.last_status_at
                else "",
            }
            for t in terminals
        ],
        "total": len(terminals),
    }


@router.post("/api/fiscal/terminals")
def configure_fiscal_terminal(
    payload: FiscalTerminalPayload,
    session: Session = Depends(get_session),
    actor: Actor = Depends(RequirePermission("users:manage")),
):
    """注册/更新真实终端；默认把新终端设为默认，Mock 自动退居备用。"""
    try:
        terminal = upsert_terminal(
            session,
            code=payload.code,
            name=payload.name,
            driver_key=payload.driver_key,
            port=payload.port,
            fiscal_serial=payload.fiscal_serial,
            cashier_secret=payload.cashier_secret,
            payment_methods=payload.payment_methods,
            allow_z=payload.allow_z,
            is_default=payload.is_default,
            enabled=payload.enabled,
        )
        session.commit()
        session.refresh(terminal)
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
        "FISCAL_TERMINAL_CONFIGURED",
        f"{terminal.code} / {terminal.driver_key} / default={terminal.is_default}",
    )
    return {
        "status": "success",
        "terminal": {
            "id": terminal.id,
            "code": terminal.code,
            "name": terminal.name,
            "driver_key": terminal.driver_key,
            "fiscal_serial": terminal.fiscal_serial,
            "enabled": terminal.enabled,
            "is_default": terminal.is_default,
        },
    }


@router.post("/api/fiscal/terminals/{terminal_id}/probe")
def probe_fiscal_terminal(
    terminal_id: int,
    session: Session = Depends(get_session),
    actor: Actor = Depends(RequirePermission("pos:access")),
):
    """只读探测；不会开票，也不会打 X/Z。"""
    try:
        terminal = get_terminal(session, terminal_id)
        driver = build_driver(terminal)
        try:
            status = driver.probe()
        finally:
            driver.close()
    except FiscalDomainError as exc:
        session.rollback()
        raise HTTPException(
            status_code=exc.status_code,
            detail={"code": exc.code, "message": exc.message},
        )
    except FiscalDriverError as exc:
        session.rollback()
        raise HTTPException(
            status_code=502,
            detail={"code": exc.code, "message": exc.message},
        )
    terminal.status = "READY" if status.ready else "OFFLINE"
    terminal.last_status_at = datetime.now(VENEZUELA_TZ).replace(tzinfo=None)
    if status.last_invoice_no:
        terminal.last_invoice_no = status.last_invoice_no
    session.add(terminal)
    session.commit()
    log_action(
        session,
        actor.username,
        actor.role,
        "FISCAL_TERMINAL_PROBED",
        f"{terminal.code} / ready={status.ready} / mode={status.mode}",
    )
    return {
        "status": "success",
        "terminal_id": terminal.id,
        "ready": status.ready,
        "mode": status.mode,
        "fiscal_mode": status.fiscal_mode,
        "flags": status.flags,
        "last_invoice_no": status.last_invoice_no,
        "rif": status.rif,
        "machine_registration": status.machine_registration,
        "error_code": status.error_code,
        "error_message": status.error_message,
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
    """真实/Mock 补开正单：只生成 FiscalDocument，不改单据性质、不重复扣库存。"""
    order = session.get(Order, order_id)
    if not order:
        raise HTTPException(status_code=404, detail="Pedido no encontrado")
    try:
        doc = issue_invoice_service(
            session,
            order,
            actor=actor.username,
            terminal_id=(payload.terminal_id if payload else None),
            reason=(payload.reason if payload else None),
            outcome=(payload.outcome if payload else "success"),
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
    action = {
        "ISSUED": "FISCAL_INVOICE_ISSUED",
        "FAILED": "FISCAL_INVOICE_FAILED",
        "UNKNOWN": "FISCAL_INVOICE_UNKNOWN",
    }.get(doc.status, "FISCAL_INVOICE_ATTEMPTED")
    log_action(
        session,
        actor.username,
        actor.role,
        action,
        f"{doc.status} para {order.order_no if order else order_id}"
        + (f" · {doc.fiscal_invoice_no}" if doc.fiscal_invoice_no else ""),
    )
    terminal = session.get(FiscalTerminal, doc.terminal_id) if doc.terminal_id else None
    body = {
        "status": "success" if doc.status == "ISSUED" else doc.status.lower(),
        "document": serialize_document(doc, order),
        "billing_status": order.billing_status if order else None,
        "mock": bool(terminal and terminal.driver_key == "mock"),
    }
    if doc.status == "FAILED":
        raise HTTPException(
            status_code=502,
            detail={
                "code": "FISCAL_DRIVER_FAILED",
                "message": doc.error_message or "Fallo del driver fiscal.",
                "document": body["document"],
            },
        )
    if doc.status == "UNKNOWN":
        raise HTTPException(
            status_code=504,
            detail={
                "code": "FISCAL_DRIVER_TIMEOUT",
                "message": doc.error_message or "Timeout del driver fiscal.",
                "document": body["document"],
            },
        )
    return body


@router.post("/api/fiscal/documents/{document_id}/retry")
def retry_fiscal_document(
    document_id: int,
    payload: Optional[FiscalInvoicePayload] = None,
    session: Session = Depends(get_session),
    actor: Actor = Depends(RequirePermission("pos:checkout")),
):
    """仅允许重试 FAILED；UNKNOWN 必须先核对/人工回填。"""
    doc = session.get(FiscalDocument, document_id)
    if not doc:
        raise HTTPException(status_code=404, detail="Documento fiscal no encontrado")
    if doc.status == "UNKNOWN":
        raise HTTPException(
            status_code=409,
            detail={
                "code": "FISCAL_UNKNOWN_RECONCILIATION",
                "message": "Documento en UNKNOWN: confirme la máquina o registre el número real.",
            },
        )
    if doc.status != "FAILED":
        raise HTTPException(
            status_code=409,
            detail={"code": "FISCAL_DOC_NOT_RETRYABLE", "message": "Solo se reintentan documentos FAILED."},
        )
    order = session.get(Order, doc.order_id) if doc.order_id else None
    if not order:
        raise HTTPException(status_code=404, detail="Pedido no encontrado")
    try:
        doc = issue_invoice_service(
            session,
            order,
            actor=actor.username,
            terminal_id=doc.terminal_id,
            reason=(payload.reason if payload else None),
            outcome="success",
        )
        session.commit()
        session.refresh(doc)
    except FiscalDomainError as exc:
        session.rollback()
        raise HTTPException(
            status_code=exc.status_code,
            detail={"code": exc.code, "message": exc.message},
        )
    order = session.get(Order, order.id)
    log_action(
        session,
        actor.username,
        actor.role,
        "FISCAL_INVOICE_RETRIED",
        f"Reintento {doc.fiscal_invoice_no} para {order.order_no if order else order.id}",
    )
    terminal = session.get(FiscalTerminal, doc.terminal_id) if doc.terminal_id else None
    return {
        "status": "success",
        "document": serialize_document(doc, order),
        "billing_status": order.billing_status if order else None,
        "mock": bool(terminal and terminal.driver_key == "mock"),
    }


@router.post("/api/fiscal/documents/{document_id}/manual")
def manually_resolve_fiscal_document(
    document_id: int,
    payload: FiscalManualResolvePayload,
    session: Session = Depends(get_session),
    actor: Actor = Depends(RequirePermission("users:manage")),
):
    """管理员人工回填真实外部发票号/控制号；只允许 FAILED/UNKNOWN。"""
    doc = session.get(FiscalDocument, document_id)
    if not doc:
        raise HTTPException(status_code=404, detail="Documento fiscal no encontrado")
    issued_at = None
    if payload.issued_at:
        try:
            parsed = datetime.fromisoformat(payload.issued_at.replace("Z", "+00:00"))
            if parsed.tzinfo is not None:
                parsed = parsed.astimezone(VENEZUELA_TZ).replace(tzinfo=None)
            issued_at = parsed
        except ValueError:
            raise HTTPException(status_code=400, detail="issued_at inválido")
    try:
        resolve_manual_invoice(
            session,
            doc,
            invoice_no=payload.invoice_no,
            control_no=payload.control_no,
            issued_at=issued_at,
            actor=actor.username,
            reason=payload.reason,
        )
        session.commit()
        session.refresh(doc)
    except FiscalDomainError as exc:
        session.rollback()
        raise HTTPException(
            status_code=exc.status_code,
            detail={"code": exc.code, "message": exc.message},
        )
    order = session.get(Order, doc.order_id) if doc.order_id else None
    log_action(
        session,
        actor.username,
        actor.role,
        "FISCAL_MANUAL_ENTERED",
        f"Factura manual {doc.fiscal_invoice_no} para {order.order_no if order else doc.order_id}",
    )
    return {
        "status": "success",
        "document": serialize_document(doc, order),
        "billing_status": order.billing_status if order else None,
    }
