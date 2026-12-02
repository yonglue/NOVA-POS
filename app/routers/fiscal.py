"""税控 API：终端配置、待开票队列、真实/Mock 补开正单、已开票列表。"""

import json
from datetime import datetime
from typing import Literal, Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlmodel import Session, select

from app.database import get_session
from app.deps import Actor, RequirePermission, has_permission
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
    set_default_terminal,
    terminal_config,
    upsert_terminal,
)
from app.models import Order
from app.services.audit import log_action
from app.utils.timezone import VENEZUELA_TZ

router = APIRouter(tags=["税控"])


def _fiscal_scope_operator(actor: Actor):
    """None = 看全店；否则只看该操作员自己的待开票/税控文档。"""
    if has_permission(actor, "sales:history_all") or has_permission(actor, "fiscal:manage"):
        return None
    return actor.username


def _can_view_fiscal_pii(actor: Actor) -> bool:
    return has_permission(actor, "clients:pii")


def _assert_order_in_fiscal_scope(order: Order, actor: Actor) -> None:
    operator = _fiscal_scope_operator(actor)
    if operator is not None and order.operator != operator:
        raise HTTPException(status_code=403, detail="No autorizado para esta orden")


class FiscalInvoicePayload(BaseModel):
    reason: Optional[str] = Field(default=None, max_length=300)
    # 不传则用默认终端；指定真实终端后 outcome 只能是 success。
    terminal_id: Optional[int] = Field(default=None, ge=1)
    # 仅 Mock 驱动使用：success / failed / timeout，便于演练失败与 UNKNOWN。
    outcome: Literal["success", "failed", "timeout"] = "success"


class FiscalProbePayload(BaseModel):
    port: str = Field(min_length=1, max_length=200)
    cashier_secret: Optional[str] = Field(default=None, max_length=20)
    fiscal_serial: Optional[str] = Field(default=None, max_length=80)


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
    operator = _fiscal_scope_operator(actor)
    include_pii = _can_view_fiscal_pii(actor)
    orders = list_pending_orders(session, q=q, limit=limit, operator=operator)
    return {
        "items": [
            serialize_pending_order(order, include_pii=include_pii)
            for order in orders
        ],
        "total": len(orders),
    }


@router.get("/api/fiscal/documents")
def get_fiscal_documents(
    limit: int = Query(200, ge=1, le=500),
    status: Optional[str] = Query(None, max_length=30),
    session: Session = Depends(get_session),
    actor: Actor = Depends(RequirePermission("pos:access")),
):
    docs = list_documents(
        session,
        limit=limit,
        status=status,
        operator=_fiscal_scope_operator(actor),
    )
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
        "items": [
            serialize_document(
                doc,
                orders.get(doc.order_id),
                include_pii=_can_view_fiscal_pii(actor),
            )
            for doc in docs
        ],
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
                "port": terminal_config(t).get("port", ""),
                "payment_methods": terminal_config(t).get("payment_methods", {}),
                "allow_z": bool(terminal_config(t).get("allow_z", False)),
                "capabilities": json.loads(t.capabilities or "{}"),
            }
            for t in terminals
        ],
        "total": len(terminals),
    }


@router.post("/api/fiscal/terminals/probe")
def probe_fiscal_port(
    payload: FiscalProbePayload,
    actor: Actor = Depends(RequirePermission("fiscal:manage")),
):
    """保存前试探测；不写数据库，不开票，不打 X/Z。"""
    terminal = FiscalTerminal(
        code="PROBE-TEMP",
        name="Probe temporal",
        driver_key="hka80",
        connection_type="serial",
        fiscal_serial=payload.fiscal_serial,
        connection_config=json.dumps(
            {
                "port": payload.port.strip(),
                "cashier_secret": payload.cashier_secret or "",
                "allow_z": False,
            },
            ensure_ascii=False,
        ),
    )
    try:
        driver = build_driver(terminal)
        try:
            status = driver.probe()
            identity = None
            identity_error = ""
            try:
                identity = driver.read_identity()
            except FiscalDriverError as exc:
                identity_error = exc.message
        finally:
            driver.close()
    except FiscalDriverError as exc:
        raise HTTPException(
            status_code=502,
            detail={"code": exc.code, "message": exc.message},
        )
    return {
        "status": "success",
        "ready": status.ready,
        "mode": status.mode,
        "fiscal_mode": status.fiscal_mode,
        "flags": status.flags,
        "last_invoice_no": status.last_invoice_no,
        "rif": status.rif,
        "machine_registration": status.machine_registration,
        "error_code": status.error_code,
        "error_message": status.error_message,
        "identity": {
            "last_invoice_no": identity.last_invoice_no,
            "last_nonfiscal_no": identity.last_nonfiscal_no,
            "last_z_no": identity.last_z_no,
            "rif": identity.rif,
            "machine_registration": identity.machine_registration,
            "printer_date": identity.printer_date,
            "printer_time": identity.printer_time,
        }
        if identity
        else None,
        "identity_error": identity_error,
    }


@router.get("/api/fiscal/serial-ports")
def get_fiscal_serial_ports(
    actor: Actor = Depends(RequirePermission("fiscal:manage")),
):
    """列出本机串口；只读，不打开端口，不发任何税控命令。"""
    try:
        from serial.tools import list_ports
    except ImportError as exc:
        raise HTTPException(
            status_code=503,
            detail={"code": "PYSERIAL_NOT_INSTALLED", "message": "pyserial no está instalado."},
        ) from exc
    items = []
    for port in list_ports.comports():
        items.append(
            {
                "device": port.device,
                "description": port.description or "",
                "hwid": port.hwid or "",
                "manufacturer": port.manufacturer or "",
                "vid": port.vid,
                "pid": port.pid,
            }
        )
    items.sort(key=lambda item: (0 if "/cu." in item["device"] else 1, item["device"]))
    return {"items": items, "total": len(items)}


@router.post("/api/fiscal/terminals/{terminal_id}/default")
def make_fiscal_terminal_default(
    terminal_id: int,
    session: Session = Depends(get_session),
    actor: Actor = Depends(RequirePermission("fiscal:manage")),
):
    """把指定终端设为唯一默认；Mock 也可以恢复为默认。"""
    try:
        terminal = get_terminal(session, terminal_id)
        set_default_terminal(session, terminal)
        log_action(
            session,
            actor.username,
            actor.role,
            "FISCAL_TERMINAL_DEFAULT_SET",
            f"{terminal.code} / {terminal.driver_key}",
        )
        session.commit()
        session.refresh(terminal)
    except FiscalDomainError as exc:
        session.rollback()
        raise HTTPException(
            status_code=exc.status_code,
            detail={"code": exc.code, "message": exc.message},
        )
    return {
        "status": "success",
        "terminal": {
            "id": terminal.id,
            "code": terminal.code,
            "driver_key": terminal.driver_key,
            "is_default": terminal.is_default,
        },
    }


@router.post("/api/fiscal/terminals")
def configure_fiscal_terminal(
    payload: FiscalTerminalPayload,
    session: Session = Depends(get_session),
    actor: Actor = Depends(RequirePermission("fiscal:manage")),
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
        log_action(
            session,
            actor.username,
            actor.role,
            "FISCAL_TERMINAL_CONFIGURED",
            f"{terminal.code} / {terminal.driver_key} / default={terminal.is_default}",
        )
        session.commit()
        session.refresh(terminal)
    except FiscalDomainError as exc:
        session.rollback()
        raise HTTPException(
            status_code=exc.status_code,
            detail={"code": exc.code, "message": exc.message},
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
    log_action(
        session,
        actor.username,
        actor.role,
        "FISCAL_TERMINAL_PROBED",
        f"{terminal.code} / ready={status.ready} / mode={status.mode}",
    )
    session.commit()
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
    _assert_order_in_fiscal_scope(order, actor)
    try:
        request_invoice(session, order)
        log_action(
            session,
            actor.username,
            actor.role,
            "FISCAL_INVOICE_REQUESTED",
            f"Solicitud de factura fiscal para {order.order_no}",
        )
        session.commit()
    except FiscalDomainError as exc:
        session.rollback()
        raise HTTPException(
            status_code=exc.status_code,
            detail={"code": exc.code, "message": exc.message},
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
    _assert_order_in_fiscal_scope(order, actor)
    try:
        doc = issue_invoice_service(
            session,
            order,
            actor=actor.username,
            actor_role=actor.role,
            terminal_id=(payload.terminal_id if payload else None),
            reason=(payload.reason if payload else None),
            outcome=(payload.outcome if payload else "success"),
        )
        terminal = session.get(FiscalTerminal, doc.terminal_id) if doc.terminal_id else None
        # 真实驱动在 service 内部连税控事件一起提交；Mock 在这里随业务同事务提交。
        if terminal and terminal.driver_key == "mock":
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
                f"{doc.status} para {order.order_no}"
                + (f" · {doc.fiscal_invoice_no}" if doc.fiscal_invoice_no else ""),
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
    terminal = session.get(FiscalTerminal, doc.terminal_id) if doc.terminal_id else None
    body = {
        "status": "success" if doc.status == "ISSUED" else doc.status.lower(),
        "document": serialize_document(
            doc, order, include_pii=_can_view_fiscal_pii(actor)
        ),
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
    _assert_order_in_fiscal_scope(order, actor)
    try:
        doc = issue_invoice_service(
            session,
            order,
            actor=actor.username,
            actor_role=actor.role,
            terminal_id=doc.terminal_id,
            reason=(payload.reason if payload else None),
            outcome="success",
            audit_action="FISCAL_INVOICE_RETRIED",
        )
        terminal = session.get(FiscalTerminal, doc.terminal_id) if doc.terminal_id else None
        if terminal and terminal.driver_key == "mock":
            log_action(
                session,
                actor.username,
                actor.role,
                "FISCAL_INVOICE_RETRIED",
                f"Reintento {doc.fiscal_invoice_no} para {order.order_no}",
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
    terminal = session.get(FiscalTerminal, doc.terminal_id) if doc.terminal_id else None
    return {
        "status": "success",
        "document": serialize_document(
            doc, order, include_pii=_can_view_fiscal_pii(actor)
        ),
        "billing_status": order.billing_status if order else None,
        "mock": bool(terminal and terminal.driver_key == "mock"),
    }


@router.post("/api/fiscal/documents/{document_id}/manual")
def manually_resolve_fiscal_document(
    document_id: int,
    payload: FiscalManualResolvePayload,
    session: Session = Depends(get_session),
    actor: Actor = Depends(RequirePermission("fiscal:manual")),
):
    """有 fiscal:manual 权限的人可人工回填真实外部发票号/控制号；只允许 FAILED/UNKNOWN。"""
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
        order = session.get(Order, doc.order_id) if doc.order_id else None
        log_action(
            session,
            actor.username,
            actor.role,
            "FISCAL_MANUAL_ENTERED",
            f"Factura manual {doc.fiscal_invoice_no} para {order.order_no if order else doc.order_id}",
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
    return {
        "status": "success",
        "document": serialize_document(
            doc, order, include_pii=_can_view_fiscal_pii(actor)
        ),
        "billing_status": order.billing_status if order else None,
    }
