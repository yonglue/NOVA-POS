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
    FISCAL_STATUS_ISSUED,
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
    session: Session, order: Order, *, actor: str, reason: Optional[str] = None
) -> FiscalDocument:
    """用 Mock 驱动给一张内部销售单补开正单。

    约束：同一个 order 只允许一张有效 INVOICE；不生成第二张订单、不再扣库存、
    不再计收入，只在 fiscal_document 上新增税控凭证。
    """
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
    if existing:
        raise FiscalDomainError("ORDER_ALREADY_INVOICED", "La orden ya tiene factura fiscal.", 409)

    terminal = get_or_create_mock_terminal(session)
    seq = _next_mock_sequence(terminal)
    invoice_no = f"MOCK-{seq:08d}"
    control_no = f"MOCK-CTRL-{seq:08d}"
    rate = Decimal(str(order.bcv_rate or 0))

    items = list(
        session.exec(select(OrderItem).where(OrderItem.order_id == order.id)).all()
    )
    lines: list[FiscalDocumentLine] = []
    base_total = Decimal("0.00")
    tax_total = Decimal("0.00")
    exempt_total = Decimal("0.00")

    for idx, item in enumerate(items, start=1):
        base_bs = _dec((item.base_subtotal_usd or 0) * float(rate))
        tax_bs = _dec((item.tax_subtotal_usd or 0) * float(rate))
        unit_price_bs = _dec((item.price_usd or 0) * float(rate))
        tax_rate = _dec4(item.tax_rate or 0)
        is_exempt = tax_rate <= 0
        line = FiscalDocumentLine(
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
        lines.append(line)
        base_total += base_bs
        tax_total += tax_bs
        if is_exempt:
            exempt_total += base_bs

    total_bs = _dec(order.total_bs)
    igtf_total_bs = _dec((order.igtf_amount_usd or 0) * float(rate))
    discount_total_bs = _dec((order.discount_amount_usd or 0) * float(rate))

    doc = FiscalDocument(
        terminal_id=terminal.id,
        order_id=order.id,
        document_type=FISCAL_DOC_INVOICE,
        status=FISCAL_STATUS_ISSUED,
        idempotency_key=f"mock:{terminal.code}:{order.id}:invoice",
        fiscal_invoice_no=invoice_no,
        fiscal_control_no=control_no,
        fiscal_serial=terminal.fiscal_serial,
        fiscal_issued_at=_now_ve(),
        currency="VES",
        bcv_rate=rate,
        base_total_bs=base_total,
        tax_total_bs=tax_total,
        igtf_total_bs=igtf_total_bs,
        exempt_total_bs=exempt_total,
        discount_total_bs=discount_total_bs,
        total_bs=total_bs,
        total_usd_reference=_dec(order.total_usd),
        request_payload=json.dumps(
            {
                "order_id": order.id,
                "order_no": order.order_no,
                "document_kind": order.document_kind,
                "billing_status": order.billing_status,
                "bcv_rate": str(rate),
                "total_bs": str(total_bs),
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
        ),
        response_payload=json.dumps(
            {
                "driver": DRIVER_MOCK,
                "invoice_no": invoice_no,
                "control_no": control_no,
                "issued_at": _now_ve().isoformat(),
                "mock": True,
            },
            ensure_ascii=False,
        ),
        attempt_count=1,
    )
    session.add(doc)
    session.flush()

    for line in lines:
        line.document_id = doc.id
        session.add(line)

    terminal.last_invoice_no = invoice_no
    terminal.last_status_at = _now_ve()
    terminal.status = TERMINAL_STATUS_READY
    session.add(terminal)

    # 内部单补开后只改 billing_status，不改 document_kind，历史销售不被重新归类。
    order.billing_status = (
        BILLING_INVOICED_LATER
        if order.document_kind == DOCUMENT_KIND_INTERNAL
        else BILLING_INVOICED
    )
    session.add(order)

    session.add(
        FiscalEvent(
            terminal_id=terminal.id,
            document_id=doc.id,
            order_id=order.id,
            event_type="MOCK_INVOICE_ISSUED",
            payload=doc.response_payload,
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
