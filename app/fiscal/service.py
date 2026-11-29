"""税控服务层：当前只实现 Mock 驱动，真机后续按同一接口替换。"""

import json
from datetime import datetime
from decimal import Decimal, ROUND_HALF_UP
from typing import Optional

from sqlmodel import Session, select

from app.fiscal.constants import (
    BILLING_INVOICED,
    BILLING_INVOICED_LATER,
    BILLING_NOT_REQUIRED,
    BILLING_PENDING,
    DOCUMENT_KIND_INTERNAL,
    DRIVER_MOCK,
    FISCAL_DOC_INVOICE,
    FISCAL_STATUS_DRAFT,
    FISCAL_STATUS_FAILED,
    FISCAL_STATUS_ISSUED,
    FISCAL_STATUS_MANUAL_ENTERED,
    FISCAL_STATUS_UNKNOWN,
    TERMINAL_STATUS_READY,
)
from app.fiscal.models import (
    FiscalDocument,
    FiscalDocumentLine,
    FiscalEvent,
    FiscalTerminal,
)
from app.models import Order, OrderItem
from app.utils.timezone import VENEZUELA_TZ


class FiscalDomainError(Exception):
    """可被路由层转成 HTTP 错误的税控业务异常。"""

    def __init__(self, code: str, message: str, status_code: int = 400):
        super().__init__(message)
        self.code = code
        self.message = message
        self.status_code = status_code


def _now_ve() -> datetime:
    return datetime.now(VENEZUELA_TZ).replace(tzinfo=None)


def _dec(value) -> Decimal:
    if value is None:
        return Decimal("0.00")
    return Decimal(str(value)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def _dec4(value) -> Decimal:
    if value is None:
        return Decimal("0.0000")
    return Decimal(str(value)).quantize(Decimal("0.0001"), rounding=ROUND_HALF_UP)


def _next_mock_sequence(terminal: FiscalTerminal) -> int:
    last = (terminal.last_invoice_no or "").strip()
    if last.startswith("MOCK-"):
        tail = last.rsplit("-", 1)[-1]
        if tail.isdigit():
            return int(tail) + 1
    return 1


def get_or_create_mock_terminal(session: Session) -> FiscalTerminal:
    terminal = session.exec(
        select(FiscalTerminal).where(FiscalTerminal.code == "MOCK-01")
    ).first()
    if terminal:
        return terminal
    terminal = FiscalTerminal(
        code="MOCK-01",
        name="Terminal fiscal Mock",
        driver_key=DRIVER_MOCK,
        brand="TOS",
        model="MOCK",
        fiscal_serial="MOCK-SERIAL-0001",
        connection_type="mock",
        connection_config=json.dumps({"mode": "mock"}, ensure_ascii=False),
        capabilities=json.dumps(
            {"invoice": True, "credit_note": False, "x": False, "z": False},
            ensure_ascii=False,
        ),
        status=TERMINAL_STATUS_READY,
        last_status_at=_now_ve(),
        enabled=True,
        is_default=True,
    )
    session.add(terminal)
    session.flush()
    return terminal


def list_pending_orders(
    session: Session, *, q: Optional[str] = None, limit: int = 200
) -> list[Order]:
    stmt = (
        select(Order)
        .where(Order.billing_status == BILLING_PENDING)
        .where(Order.status != "OPENING")
        .order_by(Order.created_at.desc(), Order.id.desc())
        .limit(max(1, min(int(limit or 200), 500)))
    )
    if q and q.strip():
        needle = f"%{q.strip()}%"
        stmt = stmt.where(
            (Order.order_no.ilike(needle)) | (Order.client_name.ilike(needle))
        )
    # 不强制 selectinload：调用方按需自己加载明细，避免服务层耦合查询策略
    return list(session.exec(stmt).all())


def list_documents(
    session: Session, *, limit: int = 200, status: Optional[str] = None
) -> list[FiscalDocument]:
    stmt = (
        select(FiscalDocument)
        .order_by(FiscalDocument.id.desc())
        .limit(max(1, min(int(limit or 200), 500)))
    )
    if status:
        stmt = stmt.where(FiscalDocument.status == status)
    return list(session.exec(stmt).all())


def request_invoice(session: Session, order: Order) -> Order:
    """把内部销售单标记为“待补开正单”，不改单据性质、不重复扣库存。"""
    if order.status in {"CANCELLED", "REFUNDED"}:
        raise FiscalDomainError("ORDER_NOT_INVOICEABLE", "La orden no permite facturación.", 409)
    if order.billing_status == BILLING_INVOICED:
        raise FiscalDomainError("ORDER_ALREADY_INVOICED", "La orden ya tiene factura fiscal.", 409)
    if order.billing_status == BILLING_INVOICED_LATER:
        raise FiscalDomainError("ORDER_ALREADY_INVOICED", "La orden ya fue facturada después.", 409)
    order.billing_status = BILLING_PENDING
    session.add(order)
    session.flush()
    return order


def issue_mock_invoice(
    session: Session,
    order: Order,
    *,
    actor: str,
    reason: Optional[str] = None,
    outcome: str = "success",
) -> FiscalDocument:
    """用 Mock 驱动给一张销售单开正单或补开正单。

    约束：同一个 order 只允许一张有效 INVOICE；不生成第二张订单、不再扣库存、
    不再计收入，只在 fiscal_document 上新增/更新税控凭证。

    outcome:
    - success: 正常出票，回传 Mock 发票号/控制号
    - failed: 模拟驱动失败，订单保持 PENDING，可重试
    - timeout: 模拟超时，进入 UNKNOWN，禁止自动重发，必须人工核对/回填
    """
    if outcome not in {"success", "failed", "timeout"}:
        raise FiscalDomainError("INVALID_MOCK_OUTCOME", "Resultado Mock inválido.", 400)
    if order.status in {"CANCELLED", "REFUNDED"}:
        raise FiscalDomainError("ORDER_NOT_INVOICEABLE", "La orden no permite facturación.", 409)
    if order.billing_status in {BILLING_INVOICED, BILLING_INVOICED_LATER}:
        raise FiscalDomainError("ORDER_ALREADY_INVOICED", "La orden ya tiene factura fiscal.", 409)

    existing = session.exec(
        select(FiscalDocument).where(
            FiscalDocument.order_id == order.id,
            FiscalDocument.document_type == FISCAL_DOC_INVOICE,
            FiscalDocument.status != "VOIDED",
        )
    ).first()
    if existing and existing.status == FISCAL_STATUS_ISSUED:
        raise FiscalDomainError("ORDER_ALREADY_INVOICED", "La orden ya tiene factura fiscal.", 409)
    if existing and existing.status == FISCAL_STATUS_UNKNOWN:
        raise FiscalDomainError(
            "FISCAL_UNKNOWN_RECONCILIATION",
            "La factura quedó en UNKNOWN; confirme en la máquina o registre el número real antes de reintentar.",
            409,
        )
    if existing and existing.status not in {FISCAL_STATUS_FAILED, FISCAL_STATUS_DRAFT}:
        raise FiscalDomainError("ORDER_ALREADY_INVOICED", "La orden ya tiene factura fiscal.", 409)

    terminal = get_or_create_mock_terminal(session)
    rate = Decimal(str(order.bcv_rate or 0))
    items = list(
        session.exec(select(OrderItem).where(OrderItem.order_id == order.id)).all()
    )

    base_total = Decimal("0.00")
    tax_total = Decimal("0.00")
    exempt_total = Decimal("0.00")
    lines: list[FiscalDocumentLine] = []
    for idx, item in enumerate(items, start=1):
        base_bs = _dec((item.base_subtotal_usd or 0) * float(rate))
        tax_bs = _dec((item.tax_subtotal_usd or 0) * float(rate))
        unit_price_bs = _dec((item.price_usd or 0) * float(rate))
        tax_rate = _dec4(item.tax_rate or 0)
        is_exempt = tax_rate <= 0
        lines.append(
            FiscalDocumentLine(
                document_id=0,  # flush 后回填
                line_no=idx,
                order_item_id=item.id,
                part_id=item.part_id,
                description=item.name,
                quantity=Decimal(str(item.quantity or 0)),
                unit_price_bs=unit_price_bs,
                discount_bs=_dec(0),
                tax_code="EXEMPT" if is_exempt else "IVA",
                tax_rate=tax_rate,
                base_bs=base_bs,
                tax_bs=tax_bs,
                igtf_bs=_dec(0),
                total_bs=base_bs + tax_bs,
                is_exempt=is_exempt,
                source_line_id=item.id,
            )
        )
        base_total += base_bs
        tax_total += tax_bs
        if is_exempt:
            exempt_total += base_bs

    total_bs = _dec(order.total_bs)
    igtf_total_bs = _dec((order.igtf_amount_usd or 0) * float(rate))
    discount_total_bs = _dec((order.discount_amount_usd or 0) * float(rate))
    issued_at = _now_ve() if outcome == "success" else None
    invoice_no = control_no = None
    if outcome == "success":
        seq = _next_mock_sequence(terminal)
        invoice_no = f"MOCK-{seq:08d}"
        control_no = f"MOCK-CTRL-{seq:08d}"

    if existing:
        doc = existing
        doc.attempt_count = int(doc.attempt_count or 0) + 1
        doc.status = FISCAL_STATUS_DRAFT
        doc.error_code = None
        doc.error_message = None
        doc.retryable = False
        doc.fiscal_issued_at = None
        doc.fiscal_invoice_no = None
        doc.fiscal_control_no = None
        doc.manual_entered_by = None
        doc.manual_reason = None
        session.add(doc)
    else:
        doc = FiscalDocument(
            terminal_id=terminal.id,
            order_id=order.id,
            document_type=FISCAL_DOC_INVOICE,
            status=FISCAL_STATUS_DRAFT,
            idempotency_key=f"mock:{terminal.code}:{order.id}:invoice",
            currency="VES",
            bcv_rate=rate,
            attempt_count=1,
        )
        session.add(doc)
        session.flush()

    # 重试时先清掉上一轮行，保持一行一税控行。
    if existing:
        for old_line in session.exec(
            select(FiscalDocumentLine).where(FiscalDocumentLine.document_id == doc.id)
        ).all():
            session.delete(old_line)
        session.flush()

    doc.terminal_id = terminal.id
    doc.status = (
        FISCAL_STATUS_ISSUED
        if outcome == "success"
        else FISCAL_STATUS_FAILED
        if outcome == "failed"
        else FISCAL_STATUS_UNKNOWN
    )
    doc.fiscal_invoice_no = invoice_no
    doc.fiscal_control_no = control_no
    doc.fiscal_serial = terminal.fiscal_serial
    doc.fiscal_issued_at = issued_at
    doc.client_name = order.client_name
    doc.client_rif = order.client_rif
    doc.base_total_bs = base_total
    doc.tax_total_bs = tax_total
    doc.igtf_total_bs = igtf_total_bs
    doc.exempt_total_bs = exempt_total
    doc.discount_total_bs = discount_total_bs
    doc.total_bs = total_bs
    doc.total_usd_reference = _dec(order.total_usd)
    doc.request_payload = json.dumps(
        {
            "order_id": order.id,
            "order_no": order.order_no,
            "document_kind": order.document_kind,
            "billing_status": order.billing_status,
            "bcv_rate": str(rate),
            "total_bs": str(total_bs),
            "client_name": order.client_name,
            "client_rif": order.client_rif,
            "outcome": outcome,
            "lines": [
                {
                    "line_no": line.line_no,
                    "description": line.description,
                    "quantity": str(line.quantity),
                    "base_bs": str(line.base_bs),
                    "tax_bs": str(line.tax_bs),
                }
                for line in lines
            ],
        },
        ensure_ascii=False,
    )
    if outcome == "failed":
        doc.error_code = "MOCK_DRIVER_FAILED"
        doc.error_message = reason or "Fallo simulado del driver Mock."
        doc.retryable = True
    elif outcome == "timeout":
        doc.error_code = "MOCK_DRIVER_TIMEOUT"
        doc.error_message = reason or "Timeout simulado: verifique la máquina antes de reintentar."
        doc.retryable = False
    else:
        doc.error_code = None
        doc.error_message = None
        doc.retryable = False
    doc.response_payload = json.dumps(
        {
            "driver": DRIVER_MOCK,
            "invoice_no": invoice_no,
            "control_no": control_no,
            "issued_at": issued_at.isoformat() if issued_at else None,
            "outcome": outcome,
            "mock": True,
            "client_name": doc.client_name,
            "client_rif": doc.client_rif,
        },
        ensure_ascii=False,
    )
    session.add(doc)
    session.flush()

    for line in lines:
        line.document_id = doc.id
        session.add(line)
    session.flush()

    if outcome == "success":
        terminal.last_invoice_no = invoice_no
        terminal.status = TERMINAL_STATUS_READY
        order.billing_status = (
            BILLING_INVOICED_LATER
            if order.document_kind == DOCUMENT_KIND_INTERNAL
            else BILLING_INVOICED
        )
        session.add(order)
        event_type = "MOCK_INVOICE_ISSUED"
    elif outcome == "failed":
        terminal.last_status_at = _now_ve()
        session.add(terminal)
        event_type = "MOCK_INVOICE_FAILED"
    else:
        terminal.last_status_at = _now_ve()
        session.add(terminal)
        event_type = "MOCK_INVOICE_UNKNOWN"
    terminal.last_status_at = _now_ve()
    session.add(terminal)

    session.add(
        FiscalEvent(
            terminal_id=terminal.id,
            document_id=doc.id,
            order_id=order.id,
            event_type=event_type,
            payload=doc.response_payload,
            actor=actor,
        )
    )
    session.flush()
    return doc


def resolve_manual_invoice(
    session: Session,
    doc: FiscalDocument,
    *,
    invoice_no: str,
    control_no: str,
    issued_at: datetime | None,
    actor: str,
    reason: Optional[str] = None,
) -> FiscalDocument:
    """把 FAILED/UNKNOWN 的税控单据人工回填为真实外部号码。"""
    if doc.status not in {FISCAL_STATUS_FAILED, FISCAL_STATUS_UNKNOWN}:
        raise FiscalDomainError("FISCAL_DOC_NOT_RESOLVABLE", "Solo se pueden resolver facturas FAILED o UNKNOWN.", 409)
    invoice_no = (invoice_no or "").strip()
    control_no = (control_no or "").strip()
    if not invoice_no or not control_no:
        raise FiscalDomainError("FISCAL_MANUAL_NUMBERS_REQUIRED", "Número de factura y control son obligatorios.", 400)
    duplicate = session.exec(
        select(FiscalDocument).where(
            FiscalDocument.fiscal_invoice_no == invoice_no,
            FiscalDocument.id != doc.id,
            FiscalDocument.status != "VOIDED",
        )
    ).first()
    if duplicate:
        raise FiscalDomainError("FISCAL_DUPLICATE_INVOICE_NO", "Ese número de factura ya está registrado.", 409)

    doc.status = FISCAL_STATUS_MANUAL_ENTERED
    doc.fiscal_invoice_no = invoice_no
    doc.fiscal_control_no = control_no
    doc.fiscal_issued_at = issued_at or _now_ve()
    doc.error_code = None
    doc.error_message = None
    doc.retryable = False
    doc.manual_entered_by = actor
    doc.manual_reason = reason
    session.add(doc)

    order = session.get(Order, doc.order_id) if doc.order_id else None
    if order:
        order.billing_status = (
            BILLING_INVOICED_LATER
            if order.document_kind == DOCUMENT_KIND_INTERNAL
            else BILLING_INVOICED
        )
        session.add(order)
    session.add(
        FiscalEvent(
            terminal_id=doc.terminal_id,
            document_id=doc.id,
            order_id=doc.order_id,
            event_type="FISCAL_MANUAL_ENTERED",
            payload=json.dumps(
                {
                    "invoice_no": invoice_no,
                    "control_no": control_no,
                    "issued_at": doc.fiscal_issued_at.isoformat(),
                    "reason": reason,
                },
                ensure_ascii=False,
            ),
            actor=actor,
        )
    )
    session.flush()
    return doc


def serialize_pending_order(order: Order) -> dict:
    return {
        "order_id": order.id,
        "order_no": order.order_no,
        "client_id": order.client_id,
        "client_name": order.client_name,
        "client_rif": order.client_rif,
        "created_at": order.created_at.strftime("%Y-%m-%d %H:%M:%S")
        if order.created_at
        else "",
        "sale_mode": order.sale_mode,
        "document_kind": order.document_kind,
        "billing_status": order.billing_status,
        "total_usd": float(order.total_usd or 0),
        "total_bs": float(order.total_bs or 0),
        "bcv_rate": float(order.bcv_rate or 0),
        "payment_status": order.payment_status,
        "operator": order.operator,
    }


def serialize_document(doc: FiscalDocument, order: Optional[Order] = None) -> dict:
    return {
        "id": doc.id,
        "order_id": doc.order_id,
        "order_no": order.order_no if order else None,
        "client_name": order.client_name if order else None,
        "document_type": doc.document_type,
        "status": doc.status,
        "client_name": doc.client_name or (order.client_name if order else None),
        "client_rif": doc.client_rif or (order.client_rif if order else None),
        "error_code": doc.error_code,
        "error_message": doc.error_message,
        "retryable": doc.retryable,
        "attempt_count": doc.attempt_count,
        "fiscal_invoice_no": doc.fiscal_invoice_no,
        "fiscal_control_no": doc.fiscal_control_no,
        "fiscal_issued_at": doc.fiscal_issued_at.strftime("%Y-%m-%d %H:%M:%S")
        if doc.fiscal_issued_at
        else "",
        "base_total_bs": float(doc.base_total_bs or 0),
        "tax_total_bs": float(doc.tax_total_bs or 0),
        "igtf_total_bs": float(doc.igtf_total_bs or 0),
        "total_bs": float(doc.total_bs or 0),
        "total_usd_reference": float(doc.total_usd_reference or 0),
        "bcv_rate": float(doc.bcv_rate or 0),
        "print_count": doc.print_count,
        "mock": doc.response_payload is not None and "mock" in doc.response_payload,
    }
