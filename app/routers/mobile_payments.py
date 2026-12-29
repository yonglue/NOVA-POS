"""手机回款：老板在手机上录入，云端收件，门店同步入账。

设计约束：
- 云端业务库是每 5 分钟整库替换的只读镜像，手机回款先落独立 SQLite 收件箱；
- 门店端按 request_id 幂等写入 clientpaymentrecord，绝不重复扣欠款；
- 手机现金归老板本人，shift_id=None，不进钱箱、不进 cierre de caja；
- 手机端不允许超额回款/找零，金额超过客户欠款直接拒绝。
"""

from __future__ import annotations

import math
import os
import re
import secrets
import uuid
from datetime import datetime, timedelta, timezone
from decimal import Decimal, ROUND_HALF_UP
from typing import Optional

from fastapi import APIRouter, Depends, Header, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import func
from sqlalchemy.exc import IntegrityError
from sqlmodel import Session, select

from app.utils.formatting import format_money_ve
from app.config import IS_MIRROR
from app.database import get_session
from app.deps import Actor, get_current_actor
from app.models import Client, ClientPaymentRecord, Order
from app.schemas import ClientPaymentPayload
from app.services import client_repayment as repayment
from app.services import fx
from app.services.audit import AuditDetail, log_action
from app.services.mobile_payment_store import (
    create_payment,
    get_payment,
    list_payments,
    mark_applied,
    mark_error,
    pending_payments,
)

router = APIRouter(tags=["mobile-payments"])

# 手机端支付方式 → (原币, 正式流水里的 method)。
# method 用 CASH_OWNER_* 与钱箱现金区分：shift_id 为空，日结不会把它算进抽屉。
METHOD_RULES: dict[str, tuple[str, str]] = {
    "EFECTIVO_USD": ("USD", "CASH_OWNER_USD"),
    "EFECTIVO_BS": ("BS", "CASH_OWNER_BS"),
    "PAGO_MOVIL": ("BS", "PAGO_MOVIL"),
    "TRANSFERENCIA_BS": ("BS", "TRANSFER_BS"),
    "ZELLE": ("USD", "ZELLE"),
    "USDT": ("USD", "USDT"),
    "TARJETA_BS": ("BS", "CARD_BS"),
}

_METHOD_ALIASES = {
    "CASH_USD": "EFECTIVO_USD",
    "CASH_OWNER_USD": "EFECTIVO_USD",
    "EFECTIVO USD": "EFECTIVO_USD",
    "CASH_BS": "EFECTIVO_BS",
    "CASH_OWNER_BS": "EFECTIVO_BS",
    "EFECTIVO BS": "EFECTIVO_BS",
    "PAGO MOVIL": "PAGO_MOVIL",
    "PAGO MÓVIL": "PAGO_MOVIL",
    "TRANSFERENCIA": "TRANSFERENCIA_BS",
    "TRANSFER_BS": "TRANSFERENCIA_BS",
    "TRANSFERENCIA BS": "TRANSFERENCIA_BS",
    "TARJETA": "TARJETA_BS",
    "CARD_BS": "TARJETA_BS",
}

CASH_METHODS = ("CASH_OWNER_USD", "CASH_OWNER_BS")


class MobilePaymentPayload(BaseModel):
    client_id: int
    amount: float = Field(gt=0, allow_inf_nan=False)
    currency: str = "USD"
    payment_method: str = "EFECTIVO_USD"
    bcv_rate: Optional[float] = Field(default=None, allow_inf_nan=False)
    reference_no: str = Field(default="", max_length=120)
    notes: str = Field(default="", max_length=500)
    target_order_id: Optional[int] = None
    request_id: Optional[str] = Field(default=None, max_length=57)
    # 仅同步端点使用：保留云端最初录入的老板用户名。普通手机请求会被
    # 当前登录身份覆盖，不能靠这个字段冒充别人。
    created_by: Optional[str] = Field(default=None, max_length=100)


class MobileAckPayload(BaseModel):
    local_payment_id: int
    receipt_no: str = ""


class MobileRejectPayload(BaseModel):
    error: str = Field(default="", max_length=1000)


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _mobile_users() -> set[str]:
    raw = (os.getenv("TK_MOBILE_PAYMENT_USERS") or "").strip()
    return {part.strip() for part in raw.split(",") if part.strip()}


def can_write_mobile_payment(actor: Actor) -> bool:
    """老板和管理员可写；店长账户也开放手机回款；环境变量可额外指定用户名。"""
    if actor.role in ("admin", "super_admin", "manager"):
        return True
    return actor.username in _mobile_users()


def _require_writer(actor: Actor) -> Actor:
    if not can_write_mobile_payment(actor):
        raise HTTPException(
            status_code=403,
            detail="Solo el propietario o el gerente puede registrar cobros desde el móvil.",
        )
    return actor


def _sync_token() -> str:
    return (os.getenv("TK_MOBILE_SYNC_TOKEN") or "").strip()


def _require_sync_token(token: str) -> None:
    expected = _sync_token()
    if not expected:
        raise HTTPException(
            status_code=503,
            detail="Falta configurar TK_MOBILE_SYNC_TOKEN en el servidor.",
        )
    if not token or not secrets.compare_digest(str(token), expected):
        raise HTTPException(status_code=403, detail="Token de sincronización inválido.")


def _normalize_method(raw: str) -> str:
    value = (raw or "").strip().upper().replace("-", "_")
    value = _METHOD_ALIASES.get(value, value)
    if value not in METHOD_RULES:
        raise HTTPException(status_code=400, detail="Método de pago no válido.")
    return value


def _normalize_currency(raw: str) -> str:
    value = (raw or "").strip().upper()
    if value in ("VES", "VES."):
        value = "BS"
    if value not in ("USD", "BS"):
        raise HTTPException(status_code=400, detail="Moneda no válida.")
    return value


def _request_id(raw: Optional[str]) -> str:
    value = (raw or "").strip() or uuid.uuid4().hex
    if not re.fullmatch(r"[A-Za-z0-9_-]{8,57}", value):
        raise HTTPException(status_code=400, detail="request_id no válido.")
    return value


def _resolve_rate(payload: MobilePaymentPayload, currency: str, session: Session) -> Decimal:
    raw_rate = payload.bcv_rate
    if raw_rate is not None and not math.isfinite(float(raw_rate)):
        raise HTTPException(status_code=400, detail="La tasa indicada es inválida.")
    declared = Decimal(str(raw_rate or 0))
    if declared > Decimal("1000000000"):
        raise HTTPException(status_code=400, detail="La tasa indicada es inválida.")
    if currency == "BS":
        if declared <= 0:
            raise HTTPException(
                status_code=400,
                detail="Para pagos en bolívares indique la tasa aplicada.",
            )
        return declared
    if declared > 0:
        return declared
    # 美元现金/Zelle/USDT 不靠汇率折算；仍记一个参考汇率，方便历史对账。
    try:
        snapshot = fx.get_effective_rate(session=session)
        if snapshot.rate and snapshot.rate > 0:
            return Decimal(str(snapshot.rate))
    except Exception as exc:
        import logging
        logging.getLogger(__name__).warning(f"mobile_payments 参考汇率获取失败，回退为 1: {exc}")
    return Decimal("1")


def _amount_usd(amount: float, currency: str, rate: Decimal) -> Decimal:
    value = Decimal(str(amount))
    if currency == "BS":
        value = value / rate
    return value.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def _validate_target_order(session: Session, client: Client, order_id: Optional[int], amount_usd: Decimal) -> None:
    if not order_id:
        return
    order = session.get(Order, int(order_id))
    if not order or order.client_id != client.id:
        raise HTTPException(status_code=400, detail="La factura indicada no pertenece a este cliente.")
    if order.payment_status == "PAID" or order.status in ("REFUNDED", "CANCELLED"):
        raise HTTPException(status_code=400, detail="La factura indicada ya no tiene saldo pendiente.")
    unpaid = Decimal(str(order.total_usd or 0)) - Decimal(str(order.paid_amount_usd or 0))
    if amount_usd - unpaid > Decimal("0.01"):
        raise HTTPException(
            status_code=400,
            detail=f"El monto supera el saldo pendiente de la factura {order.order_no}.",
        )


def _build_row(
    payload: MobilePaymentPayload,
    *,
    client: Client,
    actor_name: str,
    session: Session,
) -> dict:
    method = _normalize_method(payload.payment_method)
    expected_currency, canonical_method = METHOD_RULES[method]
    currency = _normalize_currency(payload.currency)
    if currency != expected_currency:
        raise HTTPException(
            status_code=400,
            detail=f"El método {method} requiere moneda {expected_currency}.",
        )
    rate = _resolve_rate(payload, currency, session)
    amount_usd = _amount_usd(payload.amount, currency, rate)
    if amount_usd < Decimal("0.01"):
        raise HTTPException(status_code=400, detail="El monto debe ser mayor a cero.")
    debt = Decimal(str(client.debt or 0))
    if amount_usd - debt > Decimal("0.01"):
        raise HTTPException(
            status_code=400,
            detail=f"El monto (${format_money_ve(amount_usd)}) supera la deuda del cliente (${format_money_ve(debt)}).",
        )
    _validate_target_order(session, client, payload.target_order_id, amount_usd)

    return {
        "request_id": _request_id(payload.request_id),
        "client_id": int(client.id),
        "client_name": client.name,
        "amount": float(payload.amount),
        "currency": currency,
        "amount_usd": float(amount_usd),
        "bcv_rate": float(rate),
        "payment_method": canonical_method,
        "reference_no": (payload.reference_no or "").strip(),
        "notes": (payload.notes or "").strip(),
        "target_order_id": payload.target_order_id,
        "created_by": actor_name,
    }


def apply_payment_row(session: Session, row: dict, *, audit_role: str = "admin") -> dict:
    """把收件箱一行写成正式回款；按 request_id 幂等。"""
    request_id = str(row["request_id"])
    payment_request_id = f"mobile:{request_id}"
    existing = session.exec(
        select(ClientPaymentRecord).where(ClientPaymentRecord.request_id == payment_request_id)
    ).first()
    if existing is not None:
        receipt = f"MOV-{existing.id:06d}"
        mark_applied(request_id, local_payment_id=existing.id, receipt_no=receipt)
        return {
            "status": "APPLIED",
            "request_id": request_id,
            "local_payment_id": existing.id,
            "receipt_no": receipt,
            "remaining_debt": None,
            "duplicate": True,
        }

    client = session.exec(
        select(Client).where(Client.id == int(row["client_id"])).with_for_update()
    ).first()
    if not client:
        raise HTTPException(status_code=404, detail="El cliente ya no existe en la tienda.")

    amount_usd = Decimal(str(row["amount_usd"])).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    if amount_usd < Decimal("0.01"):
        raise HTTPException(status_code=400, detail="El monto debe ser mayor a cero.")
    debt = Decimal(str(client.debt or 0))
    if amount_usd - debt > Decimal("0.01"):
        raise HTTPException(
            status_code=400,
            detail=f"El monto (${format_money_ve(amount_usd)}) supera la deuda actual (${format_money_ve(debt)}).",
        )

    currency = str(row["currency"]).upper()
    rate = Decimal(str(row["bcv_rate"] or 0))
    if currency == "BS" and rate <= 0:
        raise HTTPException(status_code=400, detail="Falta la tasa del pago en bolívares.")
    if rate <= 0:
        rate = Decimal("1")

    payload = ClientPaymentPayload(
        client_id=client.id,
        client_name=client.name,
        amount_paid=float(row["amount"]),
        currency=currency,
        payment_method=str(row["payment_method"]),
        reference_no=str(row.get("reference_no") or ""),
        notes=f"[MOVIL] {row.get('notes') or ''}".strip(),
        target_order_id=row.get("target_order_id"),
        bcv_rate=float(rate),
        request_id=payment_request_id,
    )
    payment_record, log_details = repayment.build_payment_record_and_log(
        payload,
        client,
        amount_usd,
        rate,
        shift_id=None,
        operator=str(row["created_by"]),
    )
    payment_record.request_id = payment_request_id
    session.add(payment_record)
    try:
        session.flush()
    except IntegrityError:
        session.rollback()
        existing = session.exec(
            select(ClientPaymentRecord).where(
                ClientPaymentRecord.request_id == payment_request_id
            )
        ).first()
        if existing is not None:
            receipt = f"MOV-{existing.id:06d}"
            mark_applied(request_id, local_payment_id=existing.id, receipt_no=receipt)
            return {
                "status": "APPLIED",
                "request_id": request_id,
                "local_payment_id": existing.id,
                "receipt_no": receipt,
                "remaining_debt": None,
                "duplicate": True,
            }
        raise

    applied_usd = repayment.allocate_payment_to_orders(
        session,
        client,
        amount_usd,
        row.get("target_order_id"),
        payment_record=payment_record,
    )
    # 期初欠款没有单据可冲，直接冲客户级欠款；手机端不允许超额/找零。
    if applied_usd <= Decimal("0.00") and amount_usd <= debt:
        applied_usd = amount_usd
    if amount_usd - applied_usd > Decimal("0.005"):
        raise HTTPException(
            status_code=400,
            detail=(
                "El pago no se pudo aplicar completo a facturas pendientes. "
                "Use el monto exacto de la deuda o seleccione una factura."
            ),
        )

    if applied_usd > Decimal("0.00"):
        repayment.deduct_debt_atomic(session, client, applied_usd)

    session.flush()
    session.refresh(client)
    log_action(
        session=session,
        username=str(row["created_by"]),
        role=audit_role,
        action="MOBILE_PAYMENT",
        details=AuditDetail(
            template=(
                log_details.template
                + " | Origen: móvil | request_id={request_id} | recibo=MOV-{receipt}"
            ),
            params={
                **log_details.params,
                "request_id": request_id,
                "receipt": f"{payment_record.id:06d}",
            },
        ),
    )
    session.commit()
    session.refresh(payment_record)

    receipt = f"MOV-{payment_record.id:06d}"
    mark_applied(request_id, local_payment_id=payment_record.id, receipt_no=receipt)
    return {
        "status": "APPLIED",
        "request_id": request_id,
        "local_payment_id": payment_record.id,
        "receipt_no": receipt,
        "amount_usd": float(amount_usd),
        "applied_usd": float(applied_usd),
        "remaining_debt": client.debt,
        "duplicate": False,
    }


@router.get("/api/mobile/payments/access")
def mobile_payment_access(actor: Actor = Depends(get_current_actor)):
    return {
        "can_write": can_write_mobile_payment(actor),
        "username": actor.username,
        "role": actor.role,
    }


@router.get("/api/mobile/payments")
def mobile_payment_list(
    limit: int = Query(50, ge=1, le=500),
    status: Optional[str] = None,
    client_id: Optional[int] = None,
    actor: Actor = Depends(get_current_actor),
):
    _require_writer(actor)
    items = list_payments(limit=limit, status=status, client_id=client_id)
    return {"items": items, "count": len(items), "mode": "mirror" if IS_MIRROR else "local"}


@router.post("/api/mobile/payments")
def mobile_payment_create(
    payload: MobilePaymentPayload,
    actor: Actor = Depends(get_current_actor),
    session: Session = Depends(get_session),
):
    _require_writer(actor)
    client = session.get(Client, payload.client_id)
    if not client:
        raise HTTPException(status_code=404, detail="Cliente no encontrado.")
    row = _build_row(payload, client=client, actor_name=actor.username, session=session)

    existing = get_payment(row["request_id"])
    if existing is not None:
        if int(existing["client_id"]) != int(row["client_id"]):
            raise HTTPException(status_code=409, detail="request_id ya usado por otro cliente.")
        if (
            abs(float(existing["amount"]) - float(row["amount"])) > 1e-6
            or str(existing["currency"]).upper() != str(row["currency"]).upper()
            or str(existing["payment_method"]).upper() != str(row["payment_method"]).upper()
            or (existing.get("target_order_id") or None) != (row.get("target_order_id") or None)
            or (
                str(row["currency"]).upper() == "BS"
                and abs(float(existing.get("bcv_rate") or 0) - float(row.get("bcv_rate") or 0)) > 1e-6
            )
        ):
            raise HTTPException(status_code=409, detail="request_id ya usado con otros datos de pago.")
        # 门店端上次若在入账时遇到 5xx，收件箱会停在 PENDING；同一请求重试
        # 应该继续入账，而不是把 PENDING 当成成功返回。
        if not IS_MIRROR and existing.get("status") != "APPLIED":
            try:
                result = apply_payment_row(session, existing, audit_role=actor.role)
                result["item"] = get_payment(existing["request_id"])
                return result
            except HTTPException as exc:
                session.rollback()
                if 400 <= exc.status_code < 500:
                    mark_error(existing["request_id"], str(exc.detail))
                raise
        return {"item": existing, "status": existing["status"], "duplicate": True}

    created = create_payment(**row)

    # 云端只收件；门店端直接入账，手机上马上能看到结果。
    if IS_MIRROR:
        return {"item": created, "status": "PENDING", "duplicate": False}

    try:
        result = apply_payment_row(session, created, audit_role=actor.role)
        result["item"] = get_payment(created["request_id"])
        return result
    except HTTPException as exc:
        session.rollback()
        if 400 <= exc.status_code < 500:
            mark_error(created["request_id"], str(exc.detail))
        raise


@router.post("/api/mobile/payments/apply")
def mobile_payment_apply(
    payload: MobilePaymentPayload,
    x_mobile_sync_token: str = Header(default=""),
    session: Session = Depends(get_session),
):
    """门店同步端点：只接受同步令牌，不需要用户登录。"""
    _require_sync_token(x_mobile_sync_token)
    if IS_MIRROR:
        raise HTTPException(status_code=403, detail="El nodo espejo no aplica pagos.")

    request_id = _request_id(payload.request_id)
    existing = get_payment(request_id)
    if existing is None:
        client = session.get(Client, payload.client_id)
        if not client:
            raise HTTPException(status_code=404, detail="Cliente no encontrado.")
        row = _build_row(
            payload,
            client=client,
            actor_name=(payload.created_by or "mobile-sync").strip() or "mobile-sync",
            session=session,
        )
        existing = create_payment(**row)
    elif existing["status"] == "APPLIED":
        return {
            "status": "APPLIED",
            "request_id": request_id,
            "local_payment_id": existing.get("local_payment_id"),
            "receipt_no": existing.get("receipt_no") or "",
            "duplicate": True,
        }
    else:
        norm_method = _normalize_method(payload.payment_method)
        _, canonical_method = METHOD_RULES[norm_method]
        norm_currency = _normalize_currency(payload.currency)
        if (
            int(existing["client_id"]) != int(payload.client_id)
            or abs(float(existing["amount"]) - float(payload.amount)) > 1e-6
            or str(existing["currency"]).upper() != norm_currency
            or str(existing["payment_method"]).upper() != canonical_method
            or (existing.get("target_order_id") or None) != (payload.target_order_id or None)
            or (
                norm_currency == "BS"
                and payload.bcv_rate is not None
                and abs(float(existing.get("bcv_rate") or 0) - float(payload.bcv_rate or 0)) > 1e-6
            )
        ):
            raise HTTPException(status_code=409, detail="request_id ya usado con otros datos de pago.")

    try:
        return apply_payment_row(session, existing)
    except HTTPException as exc:
        session.rollback()
        if 400 <= exc.status_code < 500:
            mark_error(request_id, str(exc.detail))
        raise


@router.get("/api/mobile/payments/pending")
def mobile_payment_pending(
    limit: int = Query(100, ge=1, le=500),
    x_mobile_sync_token: str = Header(default=""),
):
    _require_sync_token(x_mobile_sync_token)
    if not IS_MIRROR:
        raise HTTPException(status_code=404, detail="Solo disponible en el nodo espejo.")
    items = pending_payments(limit=limit)
    return {"items": items, "count": len(items)}


@router.post("/api/mobile/payments/{request_id}/ack")
def mobile_payment_ack(
    request_id: str,
    payload: MobileAckPayload,
    x_mobile_sync_token: str = Header(default=""),
):
    _require_sync_token(x_mobile_sync_token)
    if not IS_MIRROR:
        raise HTTPException(status_code=404, detail="Solo disponible en el nodo espejo.")
    row = get_payment(request_id)
    if row is None:
        raise HTTPException(status_code=404, detail="Pago no encontrado.")
    updated = mark_applied(
        request_id,
        local_payment_id=payload.local_payment_id,
        receipt_no=payload.receipt_no,
    )
    return {"item": updated, "status": "APPLIED"}


@router.post("/api/mobile/payments/{request_id}/reject")
def mobile_payment_reject(
    request_id: str,
    payload: MobileRejectPayload,
    x_mobile_sync_token: str = Header(default=""),
):
    _require_sync_token(x_mobile_sync_token)
    if not IS_MIRROR:
        raise HTTPException(status_code=404, detail="Solo disponible en el nodo espejo.")
    row = get_payment(request_id)
    if row is None:
        raise HTTPException(status_code=404, detail="Pago no encontrado.")
    updated = mark_error(request_id, payload.error or "Rechazado por la tienda.")
    return {"item": updated, "status": "ERROR"}


@router.get("/api/mobile/payments/cash-ledger")
def mobile_cash_ledger(
    days: int = 90,
    actor: Actor = Depends(get_current_actor),
    session: Session = Depends(get_session),
):
    """老板在手机上收的现金台账：USD/Bs 分开，不含钱箱现金。"""
    _require_writer(actor)
    if days < 1 or days > 365:
        days = 90
    cutoff = datetime.now(timezone.utc).replace(tzinfo=None) - timedelta(days=days)
    base_filter = (
        ClientPaymentRecord.payment_method.in_(CASH_METHODS),
        ClientPaymentRecord.shift_id.is_(None),
        ClientPaymentRecord.timestamp >= cutoff,
    )
    # 按原列分组、币种归一化放 Python 做：SELECT 与 GROUP BY 若各自写
    # upper(coalesce(..., "USD"))，SQLAlchemy 会生成两个独立绑定参数，PostgreSQL
    # 判定分组表达式不一致而报 GroupingError（SQLite 不报错，只在 PG 上暴露）。
    totals_rows = session.exec(
        select(
            ClientPaymentRecord.original_currency,
            func.coalesce(func.sum(ClientPaymentRecord.original_amount), 0),
        )
        .where(*base_filter)
        .where(ClientPaymentRecord.voided_at.is_(None))
        .group_by(ClientPaymentRecord.original_currency)
    ).all()
    usd_total = Decimal("0.00")
    bs_total = Decimal("0.00")
    for curr, total in totals_rows:
        amount_sum = Decimal(str(total or 0))
        if (curr or "USD").upper() == "BS":
            bs_total += amount_sum
        else:
            usd_total += amount_sum

    rows = session.exec(
        select(ClientPaymentRecord)
        .where(*base_filter)
        .order_by(ClientPaymentRecord.id.desc())
        .limit(100)
    ).all()

    entries = []
    for record in rows:
        currency = (record.original_currency or "USD").upper()
        amount = Decimal(str(record.original_amount or 0))
        is_voided = record.voided_at is not None
        entries.append(
            {
                "id": record.id,
                "client_name": record.client_name,
                "amount": float(amount),
                "currency": currency,
                "amount_usd": float(record.amount_usd or 0),
                "payment_method": record.payment_method,
                "timestamp": record.timestamp.isoformat() if record.timestamp else "",
                "receipt_no": (
                    f"MOV-{record.id:06d}"
                    if (record.request_id or "").startswith("mobile:")
                    else ""
                ),
                "voided": is_voided,
                "status": "VOIDED" if is_voided else "ACTIVE",
                "voided_at": record.voided_at.isoformat() if record.voided_at else None,
                "voided_by": record.voided_by,
                "void_reason": record.void_reason,
            }
        )
    return {
        "usd_total": float(usd_total),
        "bs_total": float(bs_total),
        "entries": entries[:100],
        "days": days,
    }