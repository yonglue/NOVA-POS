"""税控单据：待开票队列、已开票列表、补开正单、红字票、重打与人工核销。"""

from __future__ import annotations

from datetime import datetime
from typing import Literal, Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlmodel import Session, select

from app.database import get_session
from app.deps import Actor, RequirePermission, has_permission
from app.fiscal.constants import DOCUMENT_KIND_FISCAL, FISCAL_DOC_CREDIT_NOTE
from app.fiscal.drivers.base import FiscalDriverError
from app.fiscal.drivers.factory import build_driver
from app.fiscal.models import FiscalDocument, FiscalTerminal
from app.fiscal.service import (
    FiscalDomainError,
    get_terminal,
    issue_credit_note as issue_credit_note_service,
    issue_order_invoice as issue_invoice_service,
    list_documents,
    list_pending_orders,
    request_invoice,
    resolve_manual_invoice,
    serialize_document,
    serialize_pending_order,
)
from app.models import Order
from app.services.audit import audit_detail, log_action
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
    if (
        (order.sales_channel or "") != "fiscal"
        or (order.document_kind or "") != DOCUMENT_KIND_FISCAL
    ):
        raise HTTPException(
            status_code=409,
            detail={
                "code": "ORDER_NOT_IN_FISCAL_SCOPE",
                "message": (
                    "Los presupuestos no se convierten en facturas fiscales. "
                    "Emita una factura nueva desde Facturación."
                ),
            },
        )


GENERIC_CLIENT_NAMES = {"", "cliente general", "consumidor final"}


def _is_generic_client(name: Optional[str]) -> bool:
    return (name or "").strip().lower() in GENERIC_CLIENT_NAMES


class FiscalInvoicePayload(BaseModel):
    reason: Optional[str] = Field(default=None, max_length=300)
    # 已废弃：税控正单必须选建档客户，散客确认不再生效；字段仅兼容旧客户端。
    consumidor_final: bool = False
    # 不传则用默认终端；指定真实终端后 outcome 只能是 success。
    terminal_id: Optional[int] = Field(default=None, ge=1)
    # 仅 Mock 驱动使用：success / failed / timeout，便于演练失败与 UNKNOWN。
    outcome: Literal["success", "failed", "timeout"] = "success"



class FiscalReprintPayload(BaseModel):
    """重打：给编号就打那一份，不给就打审计内存里最后一份。"""

    doc_type: Literal["F", "Z", "C", "D", "X", "T", "N"] = "F"
    number: Optional[str] = Field(default=None, max_length=20)
    end_number: Optional[str] = Field(default=None, max_length=20)


class FiscalManualResolvePayload(BaseModel):
    invoice_no: str = Field(min_length=1, max_length=40)
    control_no: str = Field(min_length=1, max_length=60)
    issued_at: Optional[str] = Field(default=None, max_length=30)
    reason: Optional[str] = Field(default=None, max_length=300)


class FiscalCreditNotePayload(BaseModel):
    """全额红字票：引用原发票号、日期和税控机注册号。"""

    reason: str = Field(min_length=3, max_length=300)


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
    # 每张待开票单带上最近一次失败：页面一个列表就能区分「还没打」和「打失败」。
    problems: dict[int, FiscalDocument] = {}
    order_ids = [order.id for order in orders if order.id]
    if order_ids:
        docs = session.exec(
            select(FiscalDocument)
            .where(FiscalDocument.order_id.in_(order_ids))
            .where(FiscalDocument.status.in_(["FAILED", "UNKNOWN"]))
            .order_by(FiscalDocument.id.desc())
        ).all()
        for doc in docs:
            if doc.order_id and doc.order_id not in problems:
                problems[doc.order_id] = doc
    items = []
    for order in orders:
        item = serialize_pending_order(order, include_pii=include_pii)
        doc = problems.get(order.id)
        if doc:
            item["fiscal_status"] = doc.status
            item["fiscal_document_id"] = doc.id
            item["fiscal_error_code"] = doc.error_code
            item["fiscal_error_message"] = doc.error_message
            item["fiscal_attempts"] = doc.attempt_count
            item["fiscal_last_attempt_at"] = (
                doc.updated_at.strftime("%Y-%m-%d %H:%M:%S") if doc.updated_at else None
            )
        else:
            item["fiscal_status"] = "READY"
        items.append(item)
    return {"items": items, "total": len(items)}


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

    parent_ids = {
        doc.parent_document_id
        for doc in docs
        if doc.document_type == FISCAL_DOC_CREDIT_NOTE and doc.parent_document_id
    }
    parents = {}
    if parent_ids:
        parents = {
            parent.id: parent
            for parent in session.exec(
                select(FiscalDocument).where(FiscalDocument.id.in_(parent_ids))
            ).all()
        }
    credit_notes_by_parent: dict[int, FiscalDocument] = {}
    invoice_ids = [
        doc.id
        for doc in docs
        if doc.id and doc.document_type != FISCAL_DOC_CREDIT_NOTE
    ]
    if invoice_ids:
        credit_note_docs = session.exec(
            select(FiscalDocument)
            .where(FiscalDocument.document_type == FISCAL_DOC_CREDIT_NOTE)
            .where(FiscalDocument.parent_document_id.in_(invoice_ids))
            .order_by(FiscalDocument.id.desc())
        ).all()
        for cn_doc in credit_note_docs:
            if (
                cn_doc.parent_document_id
                and cn_doc.parent_document_id not in credit_notes_by_parent
            ):
                credit_notes_by_parent[cn_doc.parent_document_id] = cn_doc

    items = []
    for doc in docs:
        item = serialize_document(
            doc,
            orders.get(doc.order_id),
            include_pii=_can_view_fiscal_pii(actor),
        )
        parent = parents.get(doc.parent_document_id) if doc.parent_document_id else None
        if parent is not None:
            item["parent_invoice_no"] = parent.fiscal_invoice_no
            item["parent_document_type"] = parent.document_type
        credit_note = (
            credit_notes_by_parent.get(doc.id)
            if doc.document_type != FISCAL_DOC_CREDIT_NOTE
            else None
        )
        if credit_note is not None:
            item["credit_note_status"] = credit_note.status
            item["credit_note_document_id"] = credit_note.id
            item["credit_note_no"] = credit_note.fiscal_invoice_no
        items.append(item)
    return {
        "items": items,
        "total": len(docs),
    }

@router.post("/api/fiscal/terminals/{terminal_id}/reprint")
def reprint_fiscal_document(
    terminal_id: int,
    payload: FiscalReprintPayload,
    session: Session = Depends(get_session),
    actor: Actor = Depends(RequirePermission("fiscal:manage")),
):
    """重打审计内存里的单据（缺纸、卡纸、打印错位时用）。

    不传编号 = 重打最后一份（``RU`` + 14 个 0）；传编号 = ``R`` + 类型 + 起止各 7 位。
    重打只出纸，不动任何计数器，所以不会产生新的票号。
    """
    try:
        terminal = get_terminal(session, terminal_id)
        if terminal.driver_key != "pp9":
            raise HTTPException(
                status_code=400,
                detail={
                    "code": "REPRINT_UNSUPPORTED",
                    "message": "La reimpresión solo está implementada para PP9.",
                },
            )
        driver = build_driver(terminal)
        reprinted_number = payload.number
        try:
            if payload.number:
                result = driver.reprint_document(
                    payload.doc_type, payload.number, payload.end_number
                )
            elif payload.doc_type == "F":
                # 不给编号就是"重打最后一份发票"；用 S1 的票号，别用 RU 打错单据。
                reprinted_number = driver.last_number_of("F")
                result = driver.reprint_document("F", reprinted_number, None)
            else:
                reprinted_number = driver.last_number_of(payload.doc_type)
                result = driver.reprint_document(payload.doc_type, reprinted_number, None)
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
    except ValueError as exc:
        session.rollback()
        raise HTTPException(
            status_code=400,
            detail={"code": "REPRINT_INVALID", "message": str(exc)},
        )

    log_action(
        session,
        actor.username,
        actor.role,
        "FISCAL_DOCUMENT_REPRINTED",
        audit_detail(
            '{code} / {doc_type} / {v}',
            code=terminal.code,
            doc_type=payload.doc_type,
            v=reprinted_number or 'último',
        ),
    )
    session.commit()
    return {
        "status": "success",
        "terminal_id": terminal.id,
        "doc_type": payload.doc_type,
        "number": reprinted_number,
        "warnings": list(result.capability_warnings),
    }


@router.post("/api/fiscal/documents/{document_id}/reprint")
def reprint_fiscal_document_by_id(
    document_id: int,
    session: Session = Depends(get_session),
    actor: Actor = Depends(RequirePermission("pos:checkout")),
):
    """按已开票文档重打：只允许重打真实税控发票，不能改票号/计数器。

    收银员在 Facturación 的“Facturas emitidas”里点 Reimprimir 就走这里；
    终端和票号由文档自身决定，前端不需要知道税控机 ID。
    """
    doc = session.get(FiscalDocument, document_id)
    if not doc:
        raise HTTPException(status_code=404, detail="Documento fiscal no encontrado")
    if doc.document_type != "INVOICE" or doc.status not in (
        "ISSUED",
        "MANUAL_ENTERED",
        "TEST_ISSUED",
    ):
        raise HTTPException(
            status_code=400,
            detail={
                "code": "REPRINT_NOT_ALLOWED",
                "message": "Solo se pueden reimprimir facturas emitidas.",
            },
        )
    if not doc.fiscal_invoice_no:
        raise HTTPException(
            status_code=400,
            detail={"code": "REPRINT_NO_NUMBER", "message": "La factura no tiene número."},
        )
    if not doc.terminal_id:
        raise HTTPException(
            status_code=400,
            detail={
                "code": "REPRINT_NO_TERMINAL",
                "message": "La factura no tiene terminal fiscal asociado.",
            },
        )

    # 非管理员只能重打自己开的票；无关联订单的孤立文档默认拒绝非管理员重打。
    order = session.get(Order, doc.order_id) if doc.order_id else None
    if _fiscal_scope_operator(actor) is not None and (
        order is None or order.operator != actor.username
    ):
        raise HTTPException(status_code=403, detail="No autorizado para esta factura")

    driver = None
    try:
        terminal = get_terminal(session, doc.terminal_id)
        if terminal.driver_key != "pp9":
            raise HTTPException(
                status_code=400,
                detail={
                    "code": "REPRINT_UNSUPPORTED",
                    "message": "La reimpresión solo está implementada para PP9.",
                },
            )
        driver = build_driver(terminal)
        result = driver.reprint_document("F", doc.fiscal_invoice_no, None)
    except FiscalDomainError as exc:
        session.rollback()
        raise HTTPException(status_code=exc.status_code, detail={"code": exc.code, "message": exc.message})
    except FiscalDriverError as exc:
        session.rollback()
        raise HTTPException(status_code=502, detail={"code": exc.code, "message": exc.message})
    except ValueError as exc:
        session.rollback()
        raise HTTPException(status_code=400, detail={"code": "REPRINT_INVALID", "message": str(exc)})
    finally:
        if driver is not None:
            driver.close()

    log_action(
        session,
        actor.username,
        actor.role,
        "FISCAL_DOCUMENT_REPRINTED",
        audit_detail(
            '{code} / F / {fiscal_invoice_no} / doc:{id}',
            code=terminal.code,
            fiscal_invoice_no=doc.fiscal_invoice_no,
            id=doc.id,
        ),
    )
    session.commit()
    return {
        "status": "success",
        "document_id": doc.id,
        "terminal_id": terminal.id,
        "invoice_no": doc.fiscal_invoice_no,
        "warnings": list(result.capability_warnings),
    }


@router.post("/api/fiscal/orders/{order_id}/request")
def request_order_invoice(
    order_id: int,
    session: Session = Depends(get_session),
    actor: Actor = Depends(RequirePermission("pos:checkout")),
):
    """把税控正单标记为待开票；内部单不能再转 Facturación。"""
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
            audit_detail('Solicitud de factura fiscal para {order_no}', order_no=order.order_no),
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
    # 税控正单必须落到建档客户档案：不接受 Consumidor final 散客。
    if order.client_id is None or _is_generic_client(order.client_name):
        raise HTTPException(
            status_code=400,
            detail={
                "code": "CLIENT_REQUIRED_FOR_FISCAL",
                "message": (
                    "El pedido no tiene un cliente registrado. Asocie un cliente "
                    "antes de facturar."
                ),
            },
        )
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
                audit_detail(
                    "{status} para {order_no} · {invoice_no}"
                    if doc.fiscal_invoice_no
                    else "{status} para {order_no}",
                    status=doc.status,
                    order_no=order.order_no,
                    invoice_no=doc.fiscal_invoice_no or "",
                ),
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


@router.post("/api/fiscal/documents/{document_id}/credit-note")
def issue_fiscal_credit_note(
    document_id: int,
    payload: FiscalCreditNotePayload,
    session: Session = Depends(get_session),
    actor: Actor = Depends(RequirePermission("fiscal:manage")),
):
    """给已开出的发票开全额 Nota de crédito；不动物流库存、不退钱。"""
    parent = session.get(FiscalDocument, document_id)
    if not parent:
        raise HTTPException(status_code=404, detail="Documento fiscal no encontrado")
    try:
        doc = issue_credit_note_service(
            session,
            parent,
            actor=actor.username,
            actor_role=actor.role,
            reason=payload.reason.strip(),
        )
        terminal = session.get(FiscalTerminal, doc.terminal_id) if doc.terminal_id else None
        if terminal and terminal.driver_key == "mock":
            action = {
                "ISSUED": "FISCAL_CREDIT_NOTE_ISSUED",
                "FAILED": "FISCAL_CREDIT_NOTE_FAILED",
                "UNKNOWN": "FISCAL_CREDIT_NOTE_UNKNOWN",
            }.get(doc.status, "FISCAL_CREDIT_NOTE_ATTEMPTED")
            log_action(
                session,
                actor.username,
                actor.role,
                action,
                audit_detail(
                    "{status} NC de {parent_no} · {invoice_no}"
                    if doc.fiscal_invoice_no
                    else "{status} NC de {parent_no}",
                    status=doc.status,
                    parent_no=parent.fiscal_invoice_no or parent.id,
                    invoice_no=doc.fiscal_invoice_no or "",
                ),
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
    document = serialize_document(
        doc, order, include_pii=_can_view_fiscal_pii(actor)
    )
    document["parent_invoice_no"] = parent.fiscal_invoice_no
    document["parent_document_id"] = parent.id
    terminal = session.get(FiscalTerminal, doc.terminal_id) if doc.terminal_id else None
    body = {
        "status": "success" if doc.status in {"ISSUED", "TEST_ISSUED"} else doc.status.lower(),
        "document": document,
        "credit_note_no": doc.fiscal_invoice_no,
        "mock": bool(terminal and terminal.driver_key == "mock"),
    }
    if doc.status == "FAILED":
        raise HTTPException(
            status_code=502,
            detail={
                "code": "FISCAL_CREDIT_NOTE_FAILED",
                "message": doc.error_message or "Fallo del driver fiscal.",
                "document": document,
            },
        )
    if doc.status == "UNKNOWN":
        raise HTTPException(
            status_code=504,
            detail={
                "code": "FISCAL_CREDIT_NOTE_UNKNOWN",
                "message": doc.error_message or "Timeout del driver fiscal.",
                "document": document,
            },
        )
    return body


@router.post("/api/fiscal/documents/{document_id}/manual")
def manually_resolve_fiscal_document(
    document_id: int,
    payload: FiscalManualResolvePayload,
    session: Session = Depends(get_session),
    actor: Actor = Depends(RequirePermission("fiscal:manual")),
):
    """有 fiscal:manual 权限的人可人工回填真实外部发票号/控制号；只允许 FAILED/UNKNOWN。"""
    doc = session.exec(
        select(FiscalDocument)
        .where(FiscalDocument.id == document_id)
        .with_for_update()
    ).first()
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
            audit_detail(
                'Factura manual {fiscal_invoice_no} para {v}',
                fiscal_invoice_no=doc.fiscal_invoice_no,
                v=order.order_no if order else doc.order_id,
            ),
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
