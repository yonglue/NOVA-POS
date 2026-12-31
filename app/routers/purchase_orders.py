import logging
logger = logging.getLogger(__name__)

import io
"""采购订单：创建 / 收货入库（联动库存、成本、应付账款、流水）/ 列表。"""

import json
import math
import os
from decimal import Decimal, ROUND_HALF_UP
from typing import List, Optional
from uuid import uuid4

from fastapi import APIRouter, Depends, File, Header, HTTPException, Query, UploadFile
from app.utils.formatting import format_money_ve
from app.config import UPLOAD_DIR
from app.i18n import t
from pydantic import BaseModel, Field
from sqlalchemy import and_, case, func, cast, Numeric, Float
from sqlalchemy.exc import IntegrityError
from sqlmodel import Session, select, update

from app.database import get_session
from app.services.inventory_balance import apply_balance_delta, get_default_warehouse_id
from app.services.idempotency import (
    commit_idempotent,
    operation_key,
    replay_or_conflict,
)
from app.services.search import search_clauses
from app.deps import (
    Actor,
    RequireAnyPermission,
    RequirePermission,
    can_view_supplier_debt,
    can_view_cost,
    has_permission,
    require_admin,
)
from app.models import (
    InventoryTransaction,
    Product,
    PurchaseOrder,
    Supplier,
    SupplierPaymentRecord,
    SupplierPaymentAllocation,
)
from app.services.aging import get_ap_aging, parse_as_of, utc_to_ve_date
from app.services.inventory_kind import classify_inventory_kind
from fastapi.responses import StreamingResponse
from app.services.supplier_statement_pdf import generate_supplier_statement
from app.schemas import CreatePurchaseOrderRequest, SupplierPaymentPayload, ReceivePurchaseOrderRequest
from app.services.quantity import qty
from app.services.numbering import make_po_no
from app.services.config_service import read_system_settings
from app.services.audit import audit_detail, diff_fields, log_action
from app.services.data_visibility import serialize_purchase_order, serialize_purchase_orders
from app.services.code_normalize import normalize_brand, normalize_product_code
import app.services.purchase_receive as purchase_receive
from app.services.supplier_payment import (
    normalize_allocation_mode,
    require_attachment,
    resolve_payment_amount,
    validate_payment_amount,
    validate_request_id,
)
from datetime import datetime, timezone, timedelta


router = APIRouter(tags=["采购"])


# ──────────────────────────── 供应商接口 ────────────────────────────
class SupplierCreatePayload(BaseModel):
    name: str
    contact_person: Optional[str] = None
    phone: Optional[str] = None
    rif_or_cedula: Optional[str] = None
    address: Optional[str] = None
    payment_terms: Optional[int] = None
    credit_limit: Optional[float] = None

class SupplierUpdatePayload(BaseModel):
    name: str
    contact_person: Optional[str] = None
    phone: Optional[str] = None
    rif_or_cedula: Optional[str] = None
    address: Optional[str] = None
    payment_terms: Optional[int] = None
    credit_limit: Optional[float] = None


def _supplier_payload(supplier: Supplier, actor: Actor) -> dict:
    payload = supplier.model_dump()
    payload["search_words"] = None
    if not can_view_supplier_debt(actor):
        payload.pop("debt_usd", None)
        payload.pop("credit_limit", None)
        payload.pop("payment_terms", None)
    return payload


@router.get("/api/suppliers")
def get_suppliers(
    q: Optional[str] = None,
    session: Session = Depends(get_session),
    actor: Actor = Depends(RequirePermission("procurement:view"))
):
    """获取供应商列表；`q` 支持名称/联系人/电话/地址的模糊搜索。"""
    stmt = select(Supplier).order_by(Supplier.name)
    if q and q.strip():
        clauses = search_clauses(Supplier, q)
        if clauses:
            stmt = stmt.where(and_(*clauses))
    suppliers = session.exec(stmt).all()
    return [_supplier_payload(supplier, actor) for supplier in suppliers]


@router.post("/api/suppliers")
def create_supplier(
    payload: SupplierCreatePayload,
    session: Session = Depends(get_session),
    actor: Actor = Depends(RequirePermission("procurement:suppliers"))
):
    """新建供应商"""
    name = (payload.name or "").strip()
    if not name:
        raise HTTPException(status_code=400, detail="El nombre del proveedor es obligatorio.")
    existing = session.exec(select(Supplier).where(Supplier.name == name)).first()
    if existing:
        raise HTTPException(status_code=400, detail=t("SUPPLIER_NAME_EXISTS"))

    if payload.payment_terms is not None:
        payment_terms = int(payload.payment_terms)
        if payment_terms < 0:
            raise HTTPException(status_code=400, detail="El plazo de pago no puede ser negativo.")
    else:
        payment_terms = 30

    if payload.credit_limit is not None:
        credit_limit = float(payload.credit_limit)
        if not math.isfinite(credit_limit) or credit_limit < 0:
            raise HTTPException(status_code=400, detail="El límite de crédito es inválido.")
    else:
        credit_limit = 5000.0

    sup = Supplier(
        name=name,
        contact_person=payload.contact_person or "",
        phone=payload.phone or "",
        rif_or_cedula=(payload.rif_or_cedula or "").strip() or None,
        address=payload.address or "",
        payment_terms=payment_terms,
        credit_limit=credit_limit,
        debt_usd=0.0,
    )
    session.add(sup)
    session.flush()
    log_action(
        session,
        actor.username,
        actor.role,
        "CREATE_SUPPLIER",
        audit_detail('Proveedor creado: {name} (ID: {id})', name=sup.name, id=sup.id),
        after={
            "name": sup.name,
            "contact_person": sup.contact_person,
            "phone": sup.phone,
            "rif_or_cedula": sup.rif_or_cedula,
            "address": sup.address,
            "payment_terms": sup.payment_terms,
            "credit_limit": sup.credit_limit,
        },
    )
    session.commit()
    session.refresh(sup)
    return _supplier_payload(sup, actor)


@router.put("/api/suppliers/{supplier_id}")
def update_supplier(
    supplier_id: int,
    payload: SupplierUpdatePayload,
    session: Session = Depends(get_session),
    actor: Actor = Depends(RequirePermission("procurement:suppliers"))
):
    """修改供应商"""
    sup = session.get(Supplier, supplier_id)
    if not sup:
        raise HTTPException(status_code=404, detail=t("SUPPLIER_NOT_FOUND"))

    name = (payload.name or "").strip()
    if not name:
        raise HTTPException(status_code=400, detail="El nombre del proveedor es obligatorio.")
    if sup.name != name:
        existing = session.exec(select(Supplier).where(Supplier.name == name)).first()
        if existing:
            raise HTTPException(status_code=400, detail=t("SUPPLIER_NAME_EXISTS"))

    if payload.payment_terms is not None:
        payment_terms = int(payload.payment_terms)
        if payment_terms < 0:
            raise HTTPException(status_code=400, detail="El plazo de pago no puede ser negativo.")
    else:
        payment_terms = None

    if payload.credit_limit is not None:
        credit_limit = float(payload.credit_limit)
        if not math.isfinite(credit_limit) or credit_limit < 0:
            raise HTTPException(status_code=400, detail="El límite de crédito es inválido.")
    else:
        credit_limit = None

    tracked = ("name", "contact_person", "phone", "rif_or_cedula", "address", "payment_terms", "credit_limit")
    before_snapshot = {k: getattr(sup, k, None) for k in tracked}

    sup.name = name
    sup.contact_person = payload.contact_person or ""
    sup.phone = payload.phone or ""
    sup.rif_or_cedula = (payload.rif_or_cedula or "").strip() or None
    sup.address = payload.address or ""
    if payment_terms is not None:
        sup.payment_terms = payment_terms
    if credit_limit is not None:
        sup.credit_limit = credit_limit

    session.add(sup)
    session.flush()
    after_snapshot = {k: getattr(sup, k, None) for k in tracked}
    changed_before, changed_after = diff_fields(before_snapshot, after_snapshot)
    log_action(
        session,
        actor.username,
        actor.role,
        "UPDATE_SUPPLIER",
        audit_detail('Proveedor actualizado: {name} (ID: {id})', name=sup.name, id=sup.id),
        before=changed_before,
        after=changed_after,
    )
    session.commit()
    session.refresh(sup)
    return _supplier_payload(sup, actor)


@router.delete("/api/suppliers/{supplier_id}")
def delete_supplier(
    supplier_id: int,
    session: Session = Depends(get_session),
    actor: Actor = Depends(RequirePermission("procurement:suppliers"))
):
    """删除供应商（带有安全检查）"""
    sup = session.get(Supplier, supplier_id)
    if not sup:
        raise HTTPException(status_code=404, detail=t("SUPPLIER_NOT_FOUND"))
        
    if sup.debt_usd > 0:
        raise HTTPException(
            status_code=400,
            detail=t("SUPPLIER_HAS_DEBT", amount=format_money_ve(sup.debt_usd)),
        )
        
    supplier_pos = session.exec(select(PurchaseOrder).where(PurchaseOrder.supplier_id == supplier_id)).all()
    if any(po.status != "OPENING" for po in supplier_pos):
        raise HTTPException(status_code=400, detail=t("SUPPLIER_HAS_PO"))

    payments = session.exec(select(SupplierPaymentRecord).where(SupplierPaymentRecord.supplier_id == supplier_id)).all()
    payment_ids = [p.id for p in payments]
    if payment_ids:
        for allocation in session.exec(select(SupplierPaymentAllocation).where(SupplierPaymentAllocation.payment_id.in_(payment_ids))).all():
            session.delete(allocation)
        # 先落核销删除，避免 FK 在同一次 flush 里先删主档。
        session.flush()
    for po in supplier_pos:
        session.delete(po)
    for payment in payments:
        session.delete(payment)
    session.flush()
    deleted_snapshot = {
        "name": sup.name,
        "contact_person": sup.contact_person,
        "phone": sup.phone,
        "rif_or_cedula": sup.rif_or_cedula,
        "address": sup.address,
        "debt_usd": float(sup.debt_usd or 0.0),
    }
    deleted_name = sup.name
    session.delete(sup)
    log_action(
        session,
        actor.username,
        actor.role,
        "DELETE_SUPPLIER",
        audit_detail(
            'Proveedor eliminado: {deleted_name} (ID: {supplier_id})',
            deleted_name=deleted_name,
            supplier_id=supplier_id,
        ),
        before=deleted_snapshot,
    )
    session.commit()
    return {"status": "success", "message": "Proveedor eliminado"}


# ──────────────────────────── 供应商付款 ────────────────────────────
def _matches_attachment_magic(ext: str, header: bytes) -> bool:
    if ext == ".pdf":
        return header.startswith(b"%PDF-")
    if ext == ".png":
        return header.startswith(b"\x89PNG\r\n\x1a\n")
    if ext in (".jpg", ".jpeg"):
        return header.startswith(b"\xff\xd8\xff")
    if ext == ".webp":
        return len(header) >= 12 and header[:4] == b"RIFF" and header[8:12] == b"WEBP"
    return False


@router.post("/api/suppliers/payment-attachment")
def upload_supplier_payment_attachment(
    file: UploadFile = File(...),
    actor: Actor = Depends(RequirePermission("procurement:pay")),
):
    """付款凭证上传；付款保存时必须带返回的 URL。"""
    allowed = {".pdf", ".png", ".jpg", ".jpeg", ".webp"}
    ext = os.path.splitext(file.filename or "")[1].lower()
    if ext not in allowed:
        raise HTTPException(status_code=400, detail=t("PART_FILE_UNSUPPORTED", filename=file.filename))
    UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
    stored_name = f"supplier_payment_{uuid4().hex}{ext}"
    path = UPLOAD_DIR / stored_name
    size = 0
    header = b""
    with open(path, "wb") as buffer:
        while chunk := file.file.read(1024 * 1024):
            if len(header) < 16:
                header += chunk[: 16 - len(header)]
            size += len(chunk)
            if size > 10 * 1024 * 1024:
                buffer.close()
                path.unlink(missing_ok=True)
                raise HTTPException(status_code=400, detail="El comprobante supera 10MB")
            buffer.write(chunk)
    if size == 0:
        path.unlink(missing_ok=True)
        raise HTTPException(status_code=400, detail="El comprobante está vacío")
    if not _matches_attachment_magic(ext, header):
        path.unlink(missing_ok=True)
        raise HTTPException(status_code=400, detail="El comprobante debe ser un PDF o imagen válida")
    return {
        "url": f"/uploads/{stored_name}",
        "name": file.filename or stored_name,
    }


@router.get("/api/suppliers/{supplier_id}/open-purchase-orders")
def get_supplier_open_purchase_orders(
    supplier_id: int,
    session: Session = Depends(get_session),
    actor: Actor = Depends(RequirePermission("procurement:pay")),
):
    """付款分配用：该供应商所有未付清采购单，按到期日升序。"""
    orders = session.exec(
        select(PurchaseOrder)
        .where(
            PurchaseOrder.supplier_id == supplier_id,
            PurchaseOrder.status.in_(["RECEIVED", "PARTIALLY_RECEIVED", "OPENING"]),
            PurchaseOrder.payment_status.in_(["UNPAID", "PARTIAL"]),
        )
        .order_by(func.coalesce(PurchaseOrder.due_date, PurchaseOrder.created_at).asc())
    ).all()
    rows = []
    for po in orders:
        payable = round(float(po.payable_amount_usd or 0.0), 2)
        unpaid = round(payable - float(po.paid_amount_usd or 0.0), 2)
        if unpaid <= 0:
            continue
        rows.append({
            "id": po.id,
            "po_no": po.po_no,
            "supplier_invoice_no": po.supplier_invoice_no,
            "due_date": po.due_date.isoformat() if po.due_date else None,
            "payable_usd": payable,
            "paid_usd": round(float(po.paid_amount_usd or 0.0), 2),
            "unpaid_usd": unpaid,
            "payment_status": po.payment_status,
        })
    return rows


@router.get("/api/suppliers/{supplier_id}/payments")
def get_supplier_payment_history(
    supplier_id: int,
    session: Session = Depends(get_session),
    actor: Actor = Depends(RequirePermission("procurement:pay")),
):
    """供应商汇总、按付款方式统计、每笔付款与采购单核销明细。"""
    sup = session.get(Supplier, supplier_id)
    if not sup:
        raise HTTPException(status_code=404, detail=t("SUPPLIER_NOT_FOUND"))
    payments = session.exec(
        select(SupplierPaymentRecord)
        .where(SupplierPaymentRecord.supplier_id == supplier_id)
        .order_by(SupplierPaymentRecord.created_at.desc(), SupplierPaymentRecord.id.desc())
    ).all()
    allocation_rows = session.exec(
        select(SupplierPaymentAllocation, PurchaseOrder.po_no)
        .join(PurchaseOrder, PurchaseOrder.id == SupplierPaymentAllocation.purchase_order_id)
        .where(SupplierPaymentAllocation.payment_id.in_([p.id for p in payments]))
    ).all() if payments else []
    by_payment: dict[int, list[dict]] = {}
    for allocation, po_no in allocation_rows:
        by_payment.setdefault(allocation.payment_id, []).append({
            "po_no": po_no,
            "amount_usd": round(float(allocation.amount_usd or 0.0), 2),
            "allocation_type": allocation.allocation_type,
        })
    active_payments = [p for p in payments if p.voided_at is None]
    method_totals: dict[tuple[str, str], dict] = {}
    for payment in active_payments:
        key = (payment.payment_method, payment.currency)
        row = method_totals.setdefault(
            key,
            {"payment_method": payment.payment_method, "currency": payment.currency, "count": 0, "amount_usd": 0.0},
        )
        row["count"] += 1
        row["amount_usd"] = round(row["amount_usd"] + float(payment.amount_usd or 0.0), 2)
    return {
        "summary": {
            "supplier_id": sup.id,
            "supplier_name": sup.name,
            "debt_usd": round(float(sup.debt_usd or 0.0), 2),
            "paid_total_usd": round(sum(float(p.amount_usd or 0.0) for p in active_payments), 2),
            "payment_count": len(active_payments),
        },
        "method_totals": sorted(method_totals.values(), key=lambda x: x["payment_method"]),
        "payments": [
            {
                "id": p.id,
                "created_at": p.created_at.isoformat() if p.created_at else None,
                "payment_method": p.payment_method,
                "currency": p.currency,
                "original_amount": float(p.original_amount or 0.0),
                "exchange_rate": float(p.exchange_rate or 1.0),
                "amount_usd": float(p.amount_usd or 0.0),
                "reference_no": p.reference_no,
                "allocation_mode": p.allocation_mode,
                "attachment_url": p.attachment_url,
                "attachment_name": p.attachment_name,
                "allocations": by_payment.get(p.id, []),
                "voided": p.voided_at is not None,
                "voided_at": p.voided_at.isoformat() if p.voided_at else None,
                "voided_by": p.voided_by,
                "void_reason": p.void_reason,
            }
            for p in payments
        ],
    }


@router.post("/api/suppliers/{supplier_id}/pay")
def pay_supplier(
    supplier_id: int,
    payload: SupplierPaymentPayload,
    session: Session = Depends(get_session),
    actor: Actor = Depends(RequirePermission("procurement:pay")),
):
    """供应商付款：默认按到期日自动核销，可切手动；凭证必传。"""
    attachment_url = require_attachment(payload.attachment_url)
    request_id = validate_request_id(payload.request_id)
    idem_key = operation_key("supplier_payment", request_id)
    idem_payload = {
        "supplier_id": supplier_id,
        **payload.model_dump(exclude={"request_id"}, mode="json"),
    }
    replayed = replay_or_conflict(session, idem_key, "supplier_payment", idem_payload)
    if replayed is not None:
        return replayed

    if request_id:
        existing = session.exec(
            select(SupplierPaymentRecord).where(
                SupplierPaymentRecord.request_id == request_id
            )
        ).first()
        if existing:
            # 新付款会先命中上面的 OperationRequest（含 supplier + 完整 payload
            # 指纹）。这里只兜底本修复前遗留、没有幂等记录的付款：至少校验
            # supplier，绝不能把别人的付款结果回放到当前供应商上。
            if existing.supplier_id != supplier_id:
                raise HTTPException(
                    status_code=409,
                    detail={
                        "code": "IDEMPOTENCY_CONFLICT",
                        "message": "请求号已被其他供应商使用",
                    },
                )
            existing_allocations = session.exec(
                select(SupplierPaymentAllocation, PurchaseOrder)
                .join(PurchaseOrder, PurchaseOrder.id == SupplierPaymentAllocation.purchase_order_id)
                .where(SupplierPaymentAllocation.payment_id == existing.id)
            ).all()
            return {
                "status": "success",
                "message": "Pago ya registrado",
                "idempotent": True,
                "payment_id": existing.id,
                "amount_usd": float(existing.amount_usd or 0.0),
                "allocation_mode": existing.allocation_mode,
                "allocations": [
                    {
                        "po_no": po.po_no,
                        "amount": round(float(allocation.amount_usd or 0.0), 2),
                        "status": po.payment_status,
                    }
                    for allocation, po in existing_allocations
                ],
                "remaining_debt": round(float(session.get(Supplier, supplier_id).debt_usd or 0.0), 2),
            }

    sup = session.exec(
        select(Supplier).where(Supplier.id == supplier_id).with_for_update()
    ).first()
    if not sup:
        raise HTTPException(status_code=404, detail=t("SUPPLIER_NOT_FOUND"))

    # 等供应商行锁期间，同 request_id 的首个请求可能已经提交；锁后必须
    # 再检一次幂等记录，否则第二个请求会走到 flush 的 unique 约束而 500。
    replayed = replay_or_conflict(session, idem_key, "supplier_payment", idem_payload)
    if replayed is not None:
        return replayed

    resolved = resolve_payment_amount(
        currency=payload.currency,
        amount_paid=payload.amount_paid,
        exchange_rate=payload.exchange_rate,
    )
    amount_usd = resolved.amount_usd
    original_amount = resolved.original_amount
    currency = resolved.currency
    effective_rate = resolved.effective_rate
    rate_snapshot = resolved.rate_snapshot

    current_debt = validate_payment_amount(amount_usd, sup.debt_usd)

    manual = payload.allocations or []
    mode = normalize_allocation_mode(payload.allocation_mode, manual)

    record = SupplierPaymentRecord(
        supplier_id=sup.id,
        supplier_name=sup.name,
        amount_usd=float(amount_usd),
        currency=currency,
        original_amount=float(original_amount),
        exchange_rate=float(effective_rate or 1),
        payment_method=payload.payment_method,
        reference_no=payload.reference_no,
        notes=payload.notes,
        attachment_url=attachment_url,
        attachment_name=payload.attachment_name,
        allocation_mode=mode,
        exchange_rate_note=payload.exchange_rate_note,
        request_id=request_id,
    )
    session.add(record)
    try:
        session.flush()
    except IntegrityError:
        session.rollback()
        replayed = replay_or_conflict(
            session, idem_key, "supplier_payment", idem_payload
        )
        if replayed is not None:
            return replayed
        raise HTTPException(
            status_code=409,
            detail={"code": "IDEMPOTENCY_CONFLICT", "message": "请求号并发冲突，请重试"},
        )

    target_ids = [item.purchase_order_id for item in manual]
    if mode == "MANUAL":
        po_rows = session.exec(
            select(PurchaseOrder)
            .where(
                PurchaseOrder.supplier_id == sup.id,
                PurchaseOrder.id.in_(target_ids),
                PurchaseOrder.status.in_(["RECEIVED", "PARTIALLY_RECEIVED", "OPENING"]),
                PurchaseOrder.payment_status.in_(["UNPAID", "PARTIAL"]),
            )
            .with_for_update()
        ).all()
        by_id = {po.id: po for po in po_rows}
        if len(target_ids) != len(set(target_ids)) or len(by_id) != len(set(target_ids)):
            raise HTTPException(status_code=400, detail="Orden de compra inválida o ya pagada")
        manual_plan = []
        for item in manual:
            item_amount = Decimal(str(item.amount_usd)).quantize(
                Decimal("0.01"), rounding=ROUND_HALF_UP
            )
            if item_amount <= 0:
                raise HTTPException(status_code=400, detail="El monto de asignación debe ser mayor a 0")
            po = by_id[item.purchase_order_id]
            payable = Decimal(str(po.payable_amount_usd or 0.0)).quantize(
                Decimal("0.01"), rounding=ROUND_HALF_UP
            )
            already_paid = Decimal(str(po.paid_amount_usd or 0.0)).quantize(
                Decimal("0.01"), rounding=ROUND_HALF_UP
            )
            unpaid = max(payable - already_paid, Decimal("0.00"))
            if item_amount > unpaid:
                raise HTTPException(status_code=400, detail="El monto asignado supera el saldo de la orden")
            manual_plan.append((po, item_amount))
        manual_amount = sum((amount for _, amount in manual_plan), Decimal("0.00"))
        if manual_amount != Decimal(str(amount_usd)).quantize(
            Decimal("0.01"), rounding=ROUND_HALF_UP
        ):
            raise HTTPException(status_code=400, detail="La suma manual debe igualar el monto pagado")
        allocation_plan = manual_plan
    else:
        po_rows = session.exec(
            select(PurchaseOrder)
            .where(
                PurchaseOrder.supplier_id == sup.id,
                PurchaseOrder.status.in_(["RECEIVED", "PARTIALLY_RECEIVED", "OPENING"]),
                PurchaseOrder.payment_status.in_(["UNPAID", "PARTIAL"]),
            )
            .order_by(
                func.coalesce(PurchaseOrder.due_date, PurchaseOrder.created_at).asc(),
                PurchaseOrder.id.asc(),
            )
            .with_for_update()
        ).all()
        allocation_plan = []
        remaining = Decimal(str(amount_usd))
        for po in po_rows:
            payable = Decimal(str(po.payable_amount_usd or 0)).quantize(Decimal("0.01"))
            unpaid = payable - Decimal(str(po.paid_amount_usd or 0)).quantize(Decimal("0.01"))
            if unpaid <= 0 or remaining <= 0:
                continue
            take = min(remaining, unpaid).quantize(Decimal("0.01"))
            allocation_plan.append((po, take))
            remaining -= take

    # 应付总额原子扣减，防并发超付；补 0.005 浮点容差（与退款冲欠款口径一致），
    # 差额小于容差时把欠款钳制到 0，避免留下 -0.00 或极小尾数。
    remaining_debt_expr = cast(
        func.round(
            cast(func.coalesce(Supplier.debt_usd, 0.0) - float(amount_usd), Numeric),
            2,
        ),
        Float,
    )
    paid = session.exec(
        update(Supplier)
        .where(
            Supplier.id == sup.id,
            func.coalesce(Supplier.debt_usd, 0.0) + 0.005 >= float(amount_usd),
        )
        .values(
            debt_usd=case(
                (remaining_debt_expr <= 0, 0.0),
                else_=remaining_debt_expr,
            )
        )
        .execution_options(synchronize_session=False)
    )
    if paid.rowcount != 1:
        session.rollback()
        raise HTTPException(status_code=409, detail=t("PO_PAYMENT_CONFLICT"))

    allocations = []
    for po, allocated in allocation_plan:
        payable = Decimal(str(po.payable_amount_usd or 0.0)).quantize(
            Decimal("0.01"), rounding=ROUND_HALF_UP
        )
        before_paid = Decimal(str(po.paid_amount_usd or 0.0)).quantize(
            Decimal("0.01"), rounding=ROUND_HALF_UP
        )
        new_paid = (before_paid + allocated).quantize(
            Decimal("0.01"), rounding=ROUND_HALF_UP
        )
        po.paid_amount_usd = float(new_paid)
        po.payment_status = (
            "PAID" if new_paid >= payable - Decimal("0.009") else "PARTIAL"
        )
        unpaid_remaining = max(payable - new_paid, Decimal("0.00"))
        session.add(SupplierPaymentAllocation(
            payment_id=record.id,
            purchase_order_id=po.id,
            amount_usd=float(allocated),
            effective_date=utc_to_ve_date(record.created_at),
            allocation_type="MANUAL" if mode == "MANUAL" else "FIFO",
            reconstructed=False,
        ))
        allocations.append({
            "po_no": po.po_no,
            "amount": float(allocated),
            "status": po.payment_status,
            "unpaid_remaining": float(unpaid_remaining),
        })
        session.add(po)

    rate_desc = (
        f", tasa {effective_rate} ({rate_snapshot.source})"
        if rate_snapshot
        else (f", tasa manual {effective_rate}" if currency in {"CNY", "BS", "VES"} else "")
    )
    log_action(
        session, actor.username, actor.role, "SUPPLIER_PAYMENT",
        audit_detail(
            'Pago a proveedor {name}: ${amount_usd} USD (moneda original {amount_paid} {currency}{rate_desc}, modo {mode}, comprobante {attachment_url})',
            name=sup.name,
            amount_usd=format_money_ve(amount_usd),
            amount_paid=payload.amount_paid,
            currency=currency,
            rate_desc=rate_desc,
            mode=mode,
            attachment_url=attachment_url,
        ),
    )
    result = {
        "status": "success",
        "message": "Pago registrado con éxito",
        "payment_id": record.id,
        "amount_usd": float(amount_usd),
        "allocation_mode": mode,
        "allocations": allocations,
        "remaining_debt": round(float(current_debt) - float(amount_usd), 2),
    }
    result, replayed = commit_idempotent(
        session, idem_key, "supplier_payment", idem_payload, result
    )
    if replayed:
        return result
    return result


class SupplierPaymentVoidPayload(BaseModel):
    reason: str = Field(..., min_length=3, max_length=255)


@router.post("/api/suppliers/payments/{payment_id}/void")
def void_supplier_payment(
    payment_id: int,
    payload: SupplierPaymentVoidPayload,
    session: Session = Depends(get_session),
    actor: Actor = Depends(require_admin),
):
    """作废/红冲一笔供应商付款（仅管理员；保留记录，不物理删除）。

    同一事务内：标记作废 + 恢复供应商欠款 + 冲回采购单核销与付款状态 + 写审计日志。
    实时付款汇总、对账单、应付账龄均按 voided_at IS NULL 自动排除该笔付款。
    """
    reason = (payload.reason or "").strip()
    if len(reason) < 3:
        raise HTTPException(
            status_code=400,
            detail="Indique el motivo de anulación (mínimo 3 caracteres).",
        )

    payment = session.exec(
        select(SupplierPaymentRecord)
        .where(SupplierPaymentRecord.id == payment_id)
        .with_for_update()
    ).first()
    if not payment:
        raise HTTPException(status_code=404, detail="Pago no encontrado.")
    if payment.voided_at is not None:
        raise HTTPException(status_code=409, detail="Este pago ya fue anulado.")

    allocations = session.exec(
        select(SupplierPaymentAllocation)
        .where(SupplierPaymentAllocation.payment_id == payment.id)
        .order_by(
            SupplierPaymentAllocation.purchase_order_id.asc(),
            SupplierPaymentAllocation.id.asc(),
        )
    ).all()

    po_map: dict[int, PurchaseOrder] = {}
    if allocations:
        po_ids = sorted({int(a.purchase_order_id) for a in allocations})
        pos = session.exec(
            select(PurchaseOrder)
            .where(PurchaseOrder.id.in_(po_ids))
            .order_by(PurchaseOrder.id.asc())
            .with_for_update()
        ).all()
        po_map = {int(po.id): po for po in pos}
        if any(pid not in po_map for pid in po_ids):
            raise HTTPException(
                status_code=409,
                detail="No se encontraron todas las órdenes aplicadas; no se puede anular con seguridad.",
            )

    supplier = session.exec(
        select(Supplier).where(Supplier.id == payment.supplier_id).with_for_update()
    ).first()
    if not supplier:
        raise HTTPException(
            status_code=409,
            detail="No se encontró el proveedor de este pago.",
        )

    debt_before = round(float(supplier.debt_usd or 0.0), 2)
    allocated_sum = Decimal("0.00")
    reverted_pos = []
    allocation_snapshot = []

    for allocation in allocations:
        amount = Decimal(str(allocation.amount_usd or 0)).quantize(
            Decimal("0.01"), rounding=ROUND_HALF_UP
        )
        if amount <= Decimal("0.00"):
            continue
        po = po_map[int(allocation.purchase_order_id)]
        paid_before = round(float(po.paid_amount_usd or 0.0), 2)
        new_paid = Decimal(str(paid_before)) - amount
        if new_paid < Decimal("0.00"):
            new_paid = Decimal("0.00")
        new_paid = new_paid.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        payable = Decimal(str(po.payable_amount_usd or 0.0)).quantize(
            Decimal("0.01"), rounding=ROUND_HALF_UP
        )
        if new_paid + Decimal("0.005") >= payable and payable > Decimal("0.00"):
            po.payment_status = "PAID"
        elif new_paid > Decimal("0.005"):
            po.payment_status = "PARTIAL"
        else:
            po.payment_status = "UNPAID"
        po.paid_amount_usd = float(new_paid)
        session.add(po)
        allocated_sum += amount
        allocation_snapshot.append({
            "po_id": po.id,
            "po_no": po.po_no,
            "amount_usd": float(amount),
        })
        reverted_pos.append({
            "po_id": po.id,
            "po_no": po.po_no,
            "amount_reverted_usd": float(amount),
            "paid_before_usd": paid_before,
            "paid_after_usd": float(new_paid),
            "payment_status": po.payment_status,
        })

    if allocated_sum > Decimal("0.00"):
        restored_usd = allocated_sum
    else:
        restored_usd = Decimal(str(payment.amount_usd or 0))
        if restored_usd < Decimal("0.00"):
            restored_usd = Decimal("0.00")
        restored_usd = restored_usd.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)

    new_debt = (Decimal(str(supplier.debt_usd or 0)) + restored_usd).quantize(
        Decimal("0.01"), rounding=ROUND_HALF_UP
    )
    supplier.debt_usd = float(new_debt)
    session.add(supplier)

    voided_at = datetime.now(timezone.utc).replace(tzinfo=None)
    payment.voided_at = voided_at
    payment.voided_by = actor.username
    payment.void_reason = reason
    session.add(payment)

    session.flush()
    log_action(
        session=session,
        username=actor.username,
        role=actor.role,
        action="VOID_SUPPLIER_PAYMENT",
        details=(
            audit_detail(
                'Pago a proveedor anulado (ID:{id}) {name}: ${v}; motivo: {reason}',
                id=payment.id,
                name=supplier.name,
                v=format_money_ve(float(payment.amount_usd or 0)),
                reason=reason,
            )
        ),
        before={
            "voided": False,
            "amount_usd": float(payment.amount_usd or 0),
            "supplier_id": supplier.id,
            "supplier_debt_usd": debt_before,
            "allocations": allocation_snapshot,
        },
        after={
            "voided": True,
            "voided_by": actor.username,
            "void_reason": reason,
            "voided_at": voided_at.isoformat(),
            "restored_debt_usd": float(restored_usd),
            "supplier_debt_usd": supplier.debt_usd,
            "reverted_pos": reverted_pos,
        },
    )
    session.commit()

    return {
        "status": "success",
        "payment_id": payment.id,
        "restored_debt_usd": float(restored_usd),
        "remaining_debt": supplier.debt_usd,
        "voided_at": voided_at.isoformat(),
    }


# ──────────────────────────── 采购订单接口 ────────────────────────────
@router.post("/api/purchase-orders")
def create_purchase_order(
    payload: CreatePurchaseOrderRequest,
    actor: Actor = Depends(RequirePermission("procurement:create")),
    _cost_actor: Actor = Depends(RequirePermission("data:cost_view")),
    session: Session = Depends(get_session),
    x_store_id: Optional[str] = Header(default=None, alias="X-Store-Id"),
):
    from app.services.store_context import attribution_for_store, resolve_active_store

    _store = resolve_active_store(session, actor=actor, requested=x_store_id)
    _store_id, _ledger_id = attribution_for_store(session, _store)
    _warehouse_id = _store.default_warehouse_id or get_default_warehouse_id(session)
    # 同 (code, brand) 行在收货时按 key 归一，创建时若不拦，金额会按两行算、
    # 数量却只按后一行收（dict 覆盖），100 的订单会只收 50 还标 RECEIVED。
    seen_item_keys: set[tuple[str, str]] = set()
    for item in payload.items:
        duplicate_key = (normalize_product_code(item.code), normalize_brand(item.brand))
        if duplicate_key in seen_item_keys:
            raise HTTPException(
                status_code=400,
                detail={
                    "code": "PO_DUPLICATE_ITEM",
                    "message": f"Artículo duplicado en la orden: {item.code} / {item.brand or 'GENERAL'}",
                    "product_code": item.code,
                    "brand": item.brand or "GENERAL",
                },
            )
        seen_item_keys.add(duplicate_key)

    supplier_name = payload.supplier_name.strip()
    if not supplier_name:
        supplier_name = "Proveedor general / Cliente ocasional"
        
    supplier = session.exec(select(Supplier).where(Supplier.name == supplier_name)).first()
    if not supplier:
        if not has_permission(actor, "procurement:suppliers"):
            raise HTTPException(
                status_code=403,
                detail=t("AUTH_PERMISSION_MISSING", permission="procurement:suppliers"),
            )
        supplier = Supplier(name=supplier_name, contact_person="Contacto predeterminado", debt_usd=0.0)
        session.add(supplier)
        session.flush()

    po_no = payload.po_no.strip() if payload.po_no and payload.po_no.strip() else make_po_no(session)
    
    existing_po = session.exec(select(PurchaseOrder).where(PurchaseOrder.po_no == po_no)).first()
    if existing_po:
        raise HTTPException(status_code=400, detail=t("PO_NO_EXISTS", po_no=po_no))

    total_amount_cents = 0
    items_snapshot = []
    
    for item in payload.items:
        d_price = Decimal(str(item.unit_price))
        d_qty = Decimal(str(item.quantity))
        line_total = (d_price * d_qty).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        total_amount_cents += int(line_total * 100)
        
        snapshot = item.model_dump()
        # items_json 是 JSON 字符串，Decimal 不能直接序列化；数量保留
        # 4 位小数的数值形式，读取端再转 Decimal。
        snapshot["quantity"] = float(d_qty)
        snapshot["unit_price"] = float(item.unit_price)
        items_snapshot.append(snapshot)

    base_amount_usd = total_amount_cents / 100
    iva_amount_usd = round(float(payload.iva_amount_usd or 0.0), 2)
    igtf_amount_usd = round(float(payload.igtf_amount_usd or 0.0), 2)
    total_amount_usd = round(base_amount_usd + iva_amount_usd + igtf_amount_usd, 2)

    terms_days = (
        int(payload.payment_terms_days)
        if payload.payment_terms_days is not None
        else int(supplier.payment_terms if supplier.payment_terms is not None else 30)
    )
    po = PurchaseOrder(
        store_id=_store_id,
        ledger_id=_ledger_id,
        warehouse_id=_warehouse_id,
        po_no=po_no,
        supplier_id=supplier.id,
        status="PENDING",
        base_amount_usd=base_amount_usd,
        iva_amount_usd=iva_amount_usd,
        igtf_amount_usd=igtf_amount_usd,
        total_amount_usd=total_amount_usd,
        expected_date=payload.expected_date,
        payment_terms_days=terms_days,
        supplier_invoice_no=(payload.supplier_invoice_no or "").strip() or None,
        notes=(payload.notes or "").strip() or None,
        items_json=json.dumps(items_snapshot, ensure_ascii=False),
        bcv_rate=float(getattr(read_system_settings(session), "bcv_rate", 0) or 0) or None,
    )
    session.add(po)
    log_action(
        session=session,
        username=actor.username,
        role=actor.role,
        action="CREATE_PURCHASE_ORDER",
        details=audit_detail(
            'Crear orden de compra: {po_no}, proveedor: {supplier_name}, base: ${base_amount_usd}, IVA: ${iva_amount_usd}, IGTF: ${igtf_amount_usd}, total: ${total_amount_usd}, llegada estimada: {v}',
            po_no=po_no,
            supplier_name=supplier_name,
            base_amount_usd=format_money_ve(base_amount_usd),
            iva_amount_usd=format_money_ve(iva_amount_usd),
            igtf_amount_usd=format_money_ve(igtf_amount_usd),
            total_amount_usd=format_money_ve(total_amount_usd),
            v=payload.expected_date or 'N/A',
        ),
    )
    session.commit()
    session.refresh(po)
    po_id = po.id

    return {"status": "success", "po_id": po_id, "po_no": po_no, "message": "Orden de compra creada (pendiente de recepción)"}


@router.put("/api/purchase-orders/{po_id}")
def update_purchase_order(
    po_id: int,
    payload: CreatePurchaseOrderRequest,
    actor: Actor = Depends(RequirePermission("procurement:create")),
    _cost_actor: Actor = Depends(RequirePermission("data:cost_view")),
    session: Session = Depends(get_session),
):
    po = session.exec(
        select(PurchaseOrder).where(PurchaseOrder.id == po_id).with_for_update()
    ).first()
    if not po:
        raise HTTPException(status_code=404, detail="Orden de compra no encontrada")
    if po.status != "PENDING":
        raise HTTPException(status_code=400, detail=t("PO_MUST_BE_PENDING"))

    seen_item_keys: set[tuple[str, str]] = set()
    for item in payload.items:
        duplicate_key = (normalize_product_code(item.code), normalize_brand(item.brand))
        if duplicate_key in seen_item_keys:
            raise HTTPException(
                status_code=400,
                detail={
                    "code": "PO_DUPLICATE_ITEM",
                    "message": f"Artículo duplicado en la orden: {item.code} / {item.brand or 'GENERAL'}",
                    "product_code": item.code,
                    "brand": item.brand or "GENERAL",
                },
            )
        seen_item_keys.add(duplicate_key)

    supplier_name = payload.supplier_name.strip()
    if not supplier_name:
        supplier_name = "Proveedor general / Cliente ocasional"

    supplier = session.exec(select(Supplier).where(Supplier.name == supplier_name)).first()
    if not supplier:
        if not has_permission(actor, "procurement:suppliers"):
            raise HTTPException(
                status_code=403,
                detail=t("AUTH_PERMISSION_MISSING", permission="procurement:suppliers"),
            )
        supplier = Supplier(name=supplier_name, contact_person="Contacto predeterminado", debt_usd=0.0)
        session.add(supplier)
        session.flush()

    requested_po_no = payload.po_no.strip() if payload.po_no and payload.po_no.strip() else po.po_no
    if requested_po_no != po.po_no:
        dup_po = session.exec(
            select(PurchaseOrder).where(
                PurchaseOrder.po_no == requested_po_no,
                PurchaseOrder.id != po_id,
            )
        ).first()
        if dup_po:
            raise HTTPException(status_code=400, detail=t("PO_NO_EXISTS", po_no=requested_po_no))

    total_amount_cents = 0
    items_snapshot = []
    for item in payload.items:
        d_price = Decimal(str(item.unit_price))
        d_qty = Decimal(str(item.quantity))
        line_total = (d_price * d_qty).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        total_amount_cents += int(line_total * 100)

        snapshot = item.model_dump()
        snapshot["quantity"] = float(d_qty)
        snapshot["unit_price"] = float(item.unit_price)
        items_snapshot.append(snapshot)

    base_amount_usd = total_amount_cents / 100
    iva_amount_usd = round(float(payload.iva_amount_usd or 0.0), 2)
    igtf_amount_usd = round(float(payload.igtf_amount_usd or 0.0), 2)
    total_amount_usd = round(base_amount_usd + iva_amount_usd + igtf_amount_usd, 2)

    terms_days = (
        int(payload.payment_terms_days)
        if payload.payment_terms_days is not None
        else int(supplier.payment_terms if supplier.payment_terms is not None else 30)
    )

    po.po_no = requested_po_no
    po.supplier_id = supplier.id
    po.base_amount_usd = base_amount_usd
    po.iva_amount_usd = iva_amount_usd
    po.igtf_amount_usd = igtf_amount_usd
    po.total_amount_usd = total_amount_usd
    po.expected_date = payload.expected_date
    po.payment_terms_days = terms_days
    po.supplier_invoice_no = (payload.supplier_invoice_no or "").strip() or None
    po.notes = (payload.notes or "").strip() or None
    po.items_json = json.dumps(items_snapshot, ensure_ascii=False)

    log_action(
        session=session,
        username=actor.username,
        role=actor.role,
        action="UPDATE_PURCHASE_ORDER",
        details=audit_detail(
            'Actualizar orden de compra: {po_no}, proveedor: {supplier_name}, base: ${base_amount_usd}, IVA: ${iva_amount_usd}, IGTF: ${igtf_amount_usd}, total: ${total_amount_usd}',
            po_no=po.po_no,
            supplier_name=supplier_name,
            base_amount_usd=format_money_ve(base_amount_usd),
            iva_amount_usd=format_money_ve(iva_amount_usd),
            igtf_amount_usd=format_money_ve(igtf_amount_usd),
            total_amount_usd=format_money_ve(total_amount_usd),
        ),
    )
    session.commit()
    session.refresh(po)
    return {
        "status": "success",
        "po_id": po.id,
        "po_no": po.po_no,
        "message": "Orden de compra actualizada",
    }


@router.put("/api/purchase-orders/{po_id}/cancel")
def cancel_purchase_order(
    po_id: int,
    session: Session = Depends(get_session),
    actor: Actor = Depends(RequirePermission("procurement:cancel"))
):
    po = session.get(PurchaseOrder, po_id)
    if not po:
        raise HTTPException(status_code=404, detail="Orden de compra no encontrada")
    # 原子条件更新：收货端用 FOR UPDATE 串行化，这里绝不能拿陈旧对象覆盖状态，
    # 否则收货刚提交 RECEIVED（库存+应付已入账）会被覆盖回 CANCELLED（审计批次2 G5）。
    changed = session.exec(
        update(PurchaseOrder)
        .where(PurchaseOrder.id == po_id, PurchaseOrder.status == "PENDING")
        .values(status="CANCELLED")
    )
    if changed.rowcount != 1:
        session.rollback()
        raise HTTPException(status_code=400, detail=t("PO_MUST_BE_PENDING"))

    log_action(session, actor.username, actor.role, "CANCEL_PURCHASE_ORDER", audit_detail(
        'Anular orden de compra: {po_no}',
        po_no=po.po_no,
    ))
    session.commit()

    return {"status": "success", "message": "Orden de compra anulada"}


@router.post("/api/purchase-orders/{po_id}/receive")
def receive_purchase_order(
    po_id: int,
    payload: Optional[ReceivePurchaseOrderRequest] = None,
    actor: Actor = Depends(RequirePermission("procurement:receive")),
    session: Session = Depends(get_session),
):
    """收货：支持整单收货和部分收货；库存/成本/应付只按实收数量入账。"""
    req_id = ((payload.request_id if payload else None) or "").strip() or None
    idem_key = operation_key("purchase_receive", req_id)
    idem_payload = {
        "po_id": po_id,
        **(payload.model_dump(exclude={"request_id"}, mode="json") if payload else {}),
    }
    replayed = replay_or_conflict(session, idem_key, "purchase_receive", idem_payload)
    if replayed is not None:
        return replayed

    try:
        # 行锁串行化同一采购单的并发收货，避免两笔请求重复加库存。
        po = session.exec(
            select(PurchaseOrder)
            .where(PurchaseOrder.id == po_id)
            .with_for_update()
        ).first()
        if not po:
            raise HTTPException(status_code=404, detail="Orden de compra no encontrada")

        # 入库仓：请求指定 > 采购单归属仓 > 门店默认仓 > W-S01；在途仓不接收采购。
        from app.models import Store, Warehouse
        from app.services.inventory_balance import get_default_warehouse_id

        target_warehouse_id = (payload.warehouse_id if payload else None) or po.warehouse_id
        if not target_warehouse_id and po.store_id:
            po_store = session.get(Store, po.store_id)
            if po_store is not None:
                target_warehouse_id = po_store.default_warehouse_id
        if target_warehouse_id:
            target_warehouse = session.get(Warehouse, target_warehouse_id)
            if target_warehouse is None:
                raise HTTPException(status_code=404, detail="Almacén de destino no encontrado")
            if not target_warehouse.is_active:
                raise HTTPException(status_code=400, detail="El almacén de destino está inactivo")
            if str(target_warehouse.kind or "").upper() == "TRANSIT":
                raise HTTPException(status_code=400, detail="No se puede recibir compras en un almacén en tránsito")
            receive_warehouse_id = int(target_warehouse.id)
        else:
            target_warehouse = None
            receive_warehouse_id = get_default_warehouse_id(session)

        # 库存与应付按入库仓账套归属：总部仓采购进总部账套，门店仓采购跟门店账套。
        if target_warehouse is not None:
            if target_warehouse.ledger_id:
                po.ledger_id = int(target_warehouse.ledger_id)
            bound_store = session.exec(
                select(Store).where(Store.default_warehouse_id == target_warehouse.id)
            ).first()
            if bound_store is not None:
                po.store_id = int(bound_store.id)
            elif str(target_warehouse.kind or "").upper() in ("HQ", "REGION"):
                po.store_id = None
            po.warehouse_id = int(target_warehouse.id)
        # 等锁期间同 request_id 的首个请求可能已提交：先回放，再判状态。
        # 否则并发重试会落到 PO_ALREADY_RECEIVED（400），而不是幂等结果。
        replayed = replay_or_conflict(session, idem_key, "purchase_receive", idem_payload)
        if replayed is not None:
            return replayed
        if po.status == "RECEIVED":
            raise HTTPException(status_code=400, detail=t("PO_ALREADY_RECEIVED"))
        if po.status not in ("PENDING", "PARTIALLY_RECEIVED"):
            raise HTTPException(
                status_code=400,
                detail=t("PO_STATUS_NOT_RECEIVABLE", status=po.status),
            )

        supplier = session.get(Supplier, po.supplier_id)
        parsed_items, _total_order_amount = purchase_receive.parse_po_items(po.items_json)
        # 采购 IVA / IGTF 不可抵扣：按累计底价比例分摊，进库存成本，也进供应商应付。
        # 分多次/多行收货时用「累计应收」反推本批含税总额，由最后一行吸收分币差，
        # 保证全部收完后 Σreceived_amount_usd == po.total_amount_usd。
        CENT = Decimal("0.01")
        po_iva = Decimal(str(po.iva_amount_usd or 0.0)).quantize(CENT, rounding=ROUND_HALF_UP)
        po_igtf = Decimal(str(po.igtf_amount_usd or 0.0)).quantize(CENT, rounding=ROUND_HALF_UP)
        po_total = Decimal(str(po.total_amount_usd or 0.0)).quantize(CENT, rounding=ROUND_HALF_UP)
        po_base = Decimal(str(po.base_amount_usd or 0.0)).quantize(CENT, rounding=ROUND_HALF_UP)
        if po_base <= 0:
            # 老数据兜底：底额缺失时从总额反推，避免把税额重复计入底价。
            po_base = max(Decimal("0.00"), (po_total - po_iva - po_igtf).quantize(CENT, rounding=ROUND_HALF_UP))
        if po_total <= 0:
            po_total = (po_base + po_iva + po_igtf).quantize(CENT, rounding=ROUND_HALF_UP)
        po_tax_total = (po_iva + po_igtf).quantize(CENT, rounding=ROUND_HALF_UP)

        def item_key(code, brand):
            return (
                (code or "").strip().upper(),
                (brand or "GENERAL").strip().upper() or "GENERAL",
            )

        def line_base_at(item, received_quantity):
            """某一行累计收货数量对应的不含税底额（按订单行总额比例，尾批刚好收满）。"""
            if received_quantity <= 0:
                return Decimal("0.00")
            ordered_qty = qty(item["quantity"])
            if ordered_qty <= 0:
                return Decimal("0.00")
            raw_line_total = item.get("line_total")
            if raw_line_total is None:
                raw_line_total = Decimal(str(item["unit_price"])) * ordered_qty
            line_total = Decimal(str(raw_line_total)).quantize(CENT, rounding=ROUND_HALF_UP)
            if received_quantity >= ordered_qty:
                return line_total
            return (line_total * received_quantity / ordered_qty).quantize(
                CENT, rounding=ROUND_HALF_UP
            )

        ordered = {}
        for item in parsed_items:
            key = item_key(item["code"], item["brand"])
            previous = ordered.get(key)
            if previous is None:
                ordered[key] = item
                continue
            # 兼容修复前已存在、items_json 里同一 (code,brand) 出现多行的订单：
            # 必须合并数量与金额，不能静默丢掉前一行。
            merged_qty = qty(previous["quantity"]) + qty(item["quantity"])
            merged_line_total = (
                Decimal(str(previous["line_total"]))
                + Decimal(str(item["line_total"]))
            )
            ordered[key] = {
                **previous,
                "quantity": merged_qty,
                "line_total": float(merged_line_total),
                "unit_price": float(
                    (merged_line_total / merged_qty).quantize(
                        Decimal("0.0001"), rounding=ROUND_HALF_UP
                    )
                ),
            }

        received_map = {}
        if po.received_items_json:
            try:
                for item in json.loads(po.received_items_json):
                    key = item_key(item.get("code"), item.get("brand"))
                    received_map[key] = (
                        received_map.get(key, Decimal("0"))
                        + qty(item.get("received_quantity") or 0)
                    )
            except Exception:
                received_map = {}

        requested = {}
        # payload.items 为空（如旧客户端发送 {}）时按“收剩余全部”兼容处理。
        if payload is not None and payload.items:
            for line in payload.items:
                key = item_key(line.code, line.brand)
                if key not in ordered:
                    raise HTTPException(
                        status_code=400,
                        detail=t("PO_RECEIVE_ITEM_NOT_FOUND", code=line.code),
                    )
                requested[key] = requested.get(key, Decimal("0")) + qty(line.quantity)
        else:
            # 兼容旧调用：不带明细时整单收剩余数量。
            for key, item in ordered.items():
                remaining = qty(item["quantity"]) - qty(received_map.get(key, 0))
                if remaining > 0:
                    requested[key] = remaining

        prior_base_total = sum(
            (
                line_base_at(item, qty(received_map.get(key, 0)))
                for key, item in ordered.items()
            ),
            Decimal("0.00"),
        )
        prior_received_total = Decimal(str(po.received_amount_usd or 0.0)).quantize(
            CENT, rounding=ROUND_HALF_UP
        )

        receive_rows = []
        rows_base_total = Decimal("0.00")
        for key, item in ordered.items():
            received_qty = qty(requested.get(key, 0))
            if received_qty <= 0:
                continue
            prior_qty = qty(received_map.get(key, 0))
            remaining = qty(item["quantity"]) - prior_qty
            if received_qty > remaining:
                raise HTTPException(
                    status_code=400,
                    detail=t("PO_RECEIVE_EXCEEDS", code=item["code"], pending=remaining),
                )
            before_line_base = line_base_at(item, prior_qty)
            after_line_base = line_base_at(item, prior_qty + received_qty)
            base_delta = (after_line_base - before_line_base).quantize(
                CENT, rounding=ROUND_HALF_UP
            )
            receive_rows.append({
                "key": key,
                "item": item,
                "quantity": received_qty,
                "line_base_dec": base_delta,
            })
            rows_base_total += base_delta

        if not receive_rows:
            raise HTTPException(status_code=400, detail=t("PO_RECEIVE_EMPTY"))

        after_base_total = (prior_base_total + rows_base_total).quantize(
            CENT, rounding=ROUND_HALF_UP
        )
        if po_base > 0:
            if after_base_total >= po_base:
                target_total = po_total
            else:
                allocated_tax = (
                    po_tax_total * after_base_total / po_base
                ).quantize(CENT, rounding=ROUND_HALF_UP)
                target_total = (after_base_total + allocated_tax).quantize(
                    CENT, rounding=ROUND_HALF_UP
                )
        else:
            target_total = after_base_total
        batch_total = (target_total - prior_received_total).quantize(
            CENT, rounding=ROUND_HALF_UP
        )

        allocated_total = Decimal("0.00")
        for idx, row in enumerate(receive_rows):
            if idx == len(receive_rows) - 1:
                line_cost_total = (batch_total - allocated_total).quantize(
                    CENT, rounding=ROUND_HALF_UP
                )
            elif rows_base_total > 0:
                line_cost_total = (
                    batch_total * row["line_base_dec"] / rows_base_total
                ).quantize(CENT, rounding=ROUND_HALF_UP)
                allocated_total += line_cost_total
            else:
                line_cost_total = (
                    batch_total / Decimal(len(receive_rows))
                ).quantize(CENT, rounding=ROUND_HALF_UP)
                allocated_total += line_cost_total
            row["line_total"] = float(row.pop("line_base_dec"))
            row["line_cost_total"] = float(line_cost_total)
            row["unit_cost"] = float(
                (line_cost_total / row["quantity"]).quantize(
                    Decimal("0.0001"), rounding=ROUND_HALF_UP
                )
            )

        # 价格红线：异常先拦，确认后才允许真正加库存/成本。
        price_approver = purchase_receive.assert_price_anomalies(
            session,
            receive_rows,
            actor,
            bool(payload and payload.confirm_price_anomaly),
            payload.approval_pin if payload else None,
        )

        for row in receive_rows:
            item = row["item"]
            purchase_receive.process_part_receive(
                session,
                {
                    **item,
                    "quantity": row["quantity"],
                    "line_total": row["line_cost_total"],
                    "cost_unit_price": row["unit_cost"],
                    "cost_line_total": row["line_cost_total"],
                },
                supplier.name if supplier else "Unknown Supplier",
                actor.username,
                warehouse_id=receive_warehouse_id,
            )
            key = row["key"]
            received_map[key] = qty(received_map.get(key, 0)) + qty(row["quantity"])

        # 供应商应付增量 = Σ行级含税成本（与 InventoryTransaction.total_amount 同一口径，
        # 审计批次2 G6）：整单一次舍入会让欠款与流水合计差 1–2 分。
        received_amount = sum(
            (Decimal(str(row["line_cost_total"])) for row in receive_rows),
            Decimal("0.00"),
        ).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        purchase_receive.update_supplier_debt(session, supplier, received_amount)

        received_snapshot = []
        fully_received = True
        tax_ratio = (po_tax_total / po_base) if po_base > 0 else Decimal("0")
        for key, item in ordered.items():
            received_qty = qty(received_map.get(key, 0))
            if received_qty < qty(item["quantity"]):
                fully_received = False
            cumulative_base = line_base_at(item, received_qty)
            received_snapshot.append({
                **item,
                "quantity": float(qty(item["quantity"])),
                "received_quantity": float(received_qty),
                "received_line_total": float(cumulative_base),
                "received_line_total_with_tax": float(
                    (cumulative_base * (Decimal("1") + tax_ratio)).quantize(
                        CENT, rounding=ROUND_HALF_UP
                    )
                ),
            })

        po.received_amount_usd = round(
            float(po.received_amount_usd or 0.0) + float(received_amount), 2
        )
        po.received_items_json = json.dumps(received_snapshot, ensure_ascii=False)
        po.received_at = datetime.now(timezone.utc).replace(tzinfo=None)
        po.status = "RECEIVED" if fully_received else "PARTIALLY_RECEIVED"
        if po.due_date is None:
            terms_days = int(po.payment_terms_days or 0)
            po.due_date = po.received_at + timedelta(days=terms_days)

        paid = float(po.paid_amount_usd or 0.0)
        if paid >= float(po.received_amount_usd) - 0.009:
            po.payment_status = "PAID"
        elif paid > 0.009:
            po.payment_status = "PARTIAL"
        else:
            po.payment_status = "UNPAID"

        session.add(po)
        status_label = "completa" if fully_received else "parcial"
        result = {
            "status": "success",
            "po_id": po_id,
            "po_status": po.status,
            "received_now_usd": float(received_amount),
            "received_total_usd": po.received_amount_usd,
            "message": (
                "Recepción completa: stock, costo y cuenta por pagar actualizados"
                if fully_received
                else "Recepción parcial registrada: stock, costo y cuenta por pagar actualizados según lo recibido"
            ),
        }
        if price_approver:
            log_action(
                session=session,
                username=actor.username,
                role=actor.role,
                action="PURCHASE_PRICE_ANOMALY_APPROVED",
                details=audit_detail(
                    'Recepción con precio anormal autorizada, N°: {po_no}, autorizado por: {price_approver}',
                    po_no=po.po_no,
                    price_approver=price_approver,
                ),
            )

        log_action(
            session=session,
            username=actor.username,
            role=actor.role,
            action="RECEIVE_PURCHASE_ORDER",
            details=(
                audit_detail(
                    "Recepción {status_label_i18n} de compra: {po_no}, proveedor: {supplier_name_i18n}, recibido ahora: ${received_amount}, acumulado: ${received_amount_usd}, estado: {status}",
                    status_label_i18n=status_label,
                    po_no=po.po_no,
                    supplier_name_i18n=supplier.name if supplier else "Desconocido",
                    received_amount=format_money_ve(float(received_amount)),
                    received_amount_usd=format_money_ve(po.received_amount_usd),
                    status=po.status,
                )
            ),
        )
        result, replayed = commit_idempotent(
            session, idem_key, "purchase_receive", idem_payload, result
        )
        if replayed:
            return result

        return result

    except HTTPException:
        session.rollback()
        raise
    except IntegrityError:
        session.rollback()
        # SQLite 没有 FOR UPDATE 行锁时，同 request_id 的并发请求可能先撞上
        # 唯一约束；回滚后再看幂等记录，有则回放，不能把成功回执变成 409。
        replayed = replay_or_conflict(session, idem_key, "purchase_receive", idem_payload)
        if replayed is not None:
            return replayed
        raise HTTPException(status_code=409, detail=t("PO_PART_CONFLICT"))
    except Exception as e:
        session.rollback()
        logger.exception(f"❌ Error grave en recepción de compra, rollback ejecutado. Detalle: {e}")
        raise HTTPException(status_code=500, detail=t("INTERNAL_ERROR"))


class ReturnPurchaseOrderItem(BaseModel):
    code: str
    brand: Optional[str] = "GENERAL"
    quantity: float = Field(gt=0)


class ReturnPurchaseOrderRequest(BaseModel):
    items: List[ReturnPurchaseOrderItem] = Field(min_length=1)
    reason: Optional[str] = None
    request_id: Optional[str] = None


@router.post("/api/purchase-orders/{po_id}/return")
def return_purchase_order(
    po_id: int,
    payload: ReturnPurchaseOrderRequest,
    actor: Actor = Depends(RequirePermission("procurement:receive")),
    session: Session = Depends(get_session),
):
    """采购退货/收货冲销：仅针对已收货或部分收货订单，原子扣减库存、流水、已收金额与供应商欠款。"""
    req_id = (payload.request_id or "").strip() or None
    idem_key = operation_key("purchase_return", req_id)
    idem_payload = {
        "po_id": po_id,
        **payload.model_dump(exclude={"request_id"}, mode="json"),
    }
    replayed = replay_or_conflict(session, idem_key, "purchase_return", idem_payload)
    if replayed is not None:
        return replayed

    try:
        po = session.exec(
            select(PurchaseOrder)
            .where(PurchaseOrder.id == po_id)
            .with_for_update()
        ).first()
        if not po:
            raise HTTPException(status_code=404, detail="Orden de compra no encontrada")

        replayed = replay_or_conflict(session, idem_key, "purchase_return", idem_payload)
        if replayed is not None:
            return replayed

        if po.status not in ("PARTIALLY_RECEIVED", "RECEIVED"):
            raise HTTPException(
                status_code=400,
                detail=f"No se puede devolver una orden en estado {po.status}",
            )

        def item_key(code, brand):
            return (normalize_product_code(code), normalize_brand(brand))

        ordered_items = json.loads(po.items_json or "[]")
        ordered = {item_key(it.get("code"), it.get("brand")): it for it in ordered_items}
        received_map: dict[tuple[str, str], Decimal] = {}
        if po.received_items_json:
            for it in json.loads(po.received_items_json):
                received_map[item_key(it.get("code"), it.get("brand"))] = qty(
                    it.get("received_quantity", 0)
                )

        po_base = Decimal(str(po.base_amount_usd or 0))
        po_tax_total = Decimal(str(po.iva_amount_usd or 0)) + Decimal(str(po.igtf_amount_usd or 0))
        tax_ratio = (po_tax_total / po_base) if po_base > 0 else Decimal("0")
        CENT = Decimal("0.01")

        def line_base_at(item, q: Decimal) -> Decimal:
            return (Decimal(str(item.get("unit_price", 0))) * q).quantize(CENT, rounding=ROUND_HALF_UP)

        requested: dict[tuple[str, str], Decimal] = {}
        for req_item in payload.items:
            k = item_key(req_item.code, req_item.brand)
            if k not in ordered:
                raise HTTPException(
                    status_code=400,
                    detail=f"Artículo no pertenece a la orden: {req_item.code} / {req_item.brand or 'GENERAL'}",
                )
            rq = qty(req_item.quantity)
            if rq <= 0:
                raise HTTPException(status_code=400, detail="La cantidad a devolver debe ser mayor a 0")
            requested[k] = requested.get(k, Decimal("0")) + rq

        supplier = session.exec(
            select(Supplier).where(Supplier.id == po.supplier_id).with_for_update()
        ).first()
        supplier_name = supplier.name if supplier else "Desconocido"
        reason_text = (payload.reason or "").strip() or f"Devolución PO {po.po_no}"

        total_return_amount = Decimal("0.00")
        returned_lines = []

        for k, ret_qty in requested.items():
            item = ordered[k]
            already_received = qty(received_map.get(k, 0))
            if ret_qty > already_received:
                raise HTTPException(
                    status_code=400,
                    detail=f"No se puede devolver más de lo recibido para {item.get('code')} (recibido: {float(already_received)}, solicitado: {float(ret_qty)})",
                )

            norm_code = normalize_product_code(item.get("code"))
            norm_brand = normalize_brand(item.get("brand"))
            candidates = session.exec(
                select(Product)
                .where(Product.is_active == True)  # noqa: E712
                .where(func.upper(Product.code) == norm_code)
                .with_for_update()
            ).all()
            part = None
            for cand in candidates:
                if normalize_brand(cand.brand) == norm_brand:
                    part = cand
                    break
            if part is None and len(candidates) == 1:
                part = candidates[0]
            if part is None:
                raise HTTPException(
                    status_code=409,
                    detail=f"Producto no encontrado en inventario para devolución: {item.get('code')}",
                )

            current_stock = qty(part.stock)
            if current_stock < ret_qty:
                raise HTTPException(
                    status_code=409,
                    detail=f"Stock insuficiente para devolver {item.get('code')} (stock: {float(current_stock)}, devolución: {float(ret_qty)})",
                )

            new_stock = (current_stock - ret_qty).quantize(Decimal("0.0001"))
            if po.warehouse_id:
                ret_wh = session.get(Warehouse, po.warehouse_id)
                warehouse_id = int(ret_wh.id) if ret_wh is not None and ret_wh.is_active else get_default_warehouse_id(session)
            else:
                warehouse_id = get_default_warehouse_id(session)
            apply_balance_delta(
                session,
                part,
                delta=-ret_qty,
                warehouse_id=warehouse_id,
            )

            prev_base = line_base_at(item, already_received)
            new_received = (already_received - ret_qty).quantize(Decimal("0.0001"))
            new_base = line_base_at(item, new_received)
            line_base_delta = prev_base - new_base
            line_cost_total = (line_base_delta * (Decimal("1") + tax_ratio)).quantize(
                CENT, rounding=ROUND_HALF_UP
            )
            unit_cost = (line_cost_total / ret_qty).quantize(CENT, rounding=ROUND_HALF_UP)

            received_map[k] = new_received
            total_return_amount += line_cost_total

            session.add(
                InventoryTransaction(
                    part_id=part.id,
                    part_code=part.code,
                    part_name=part.name,
                    type="PURCHASE_RETURN",
                    kind=classify_inventory_kind("PURCHASE_RETURN", supplier_name, None, reason_text),
                    quantity=-ret_qty,
                    balance_after=new_stock,
                    unit_price=float(unit_cost),
                    total_amount=-float(line_cost_total),
                    customer_or_supplier=supplier_name,
                    operator=actor.username,
                    warehouse_id=warehouse_id,
                    reason=reason_text,
                )
            )
            returned_lines.append({
                "code": item.get("code"),
                "brand": item.get("brand") or "GENERAL",
                "returned_quantity": float(ret_qty),
                "amount_usd": float(line_cost_total),
            })

        total_return_amount = total_return_amount.quantize(CENT, rounding=ROUND_HALF_UP)
        purchase_receive.update_supplier_debt(session, supplier, -total_return_amount)

        received_snapshot = []
        any_received = False
        fully_received = True
        for k, item in ordered.items():
            rq = qty(received_map.get(k, 0))
            if rq > 0:
                any_received = True
            if rq < qty(item["quantity"]):
                fully_received = False
            cum_base = line_base_at(item, rq)
            received_snapshot.append({
                **item,
                "quantity": float(qty(item["quantity"])),
                "received_quantity": float(rq),
                "received_line_total": float(cum_base),
                "received_line_total_with_tax": float(
                    (cum_base * (Decimal("1") + tax_ratio)).quantize(CENT, rounding=ROUND_HALF_UP)
                ),
            })

        po.received_amount_usd = max(
            0.0,
            round(float(po.received_amount_usd or 0.0) - float(total_return_amount), 2),
        )
        po.received_items_json = json.dumps(received_snapshot, ensure_ascii=False)
        if not any_received:
            po.status = "PENDING"
        elif fully_received:
            po.status = "RECEIVED"
        else:
            po.status = "PARTIALLY_RECEIVED"

        paid = float(po.paid_amount_usd or 0.0)
        if po.received_amount_usd <= 0.009:
            po.payment_status = "PAID" if paid > 0.009 else "UNPAID"
        elif paid >= float(po.received_amount_usd) - 0.009:
            po.payment_status = "PAID"
        elif paid > 0.009:
            po.payment_status = "PARTIAL"
        else:
            po.payment_status = "UNPAID"

        session.add(po)
        result = {
            "status": "success",
            "po_id": po_id,
            "po_status": po.status,
            "returned_now_usd": float(total_return_amount),
            "received_total_usd": po.received_amount_usd,
            "items": returned_lines,
            "message": "Devolución registrada: stock y cuenta por pagar actualizados",
        }
        log_action(
            session=session,
            username=actor.username,
            role=actor.role,
            action="RETURN_PURCHASE_ORDER",
            details=(
                audit_detail(
                    'Devolución de compra: {po_no}, proveedor: {supplier_name}, devuelto: ${total_return_amount}, acumulado: ${received_amount_usd}, estado: {status}, motivo: {reason_text}',
                    po_no=po.po_no,
                    supplier_name=supplier_name,
                    total_return_amount=format_money_ve(float(total_return_amount)),
                    received_amount_usd=format_money_ve(po.received_amount_usd),
                    status=po.status,
                    reason_text=reason_text,
                )
            ),
        )
        result, _replayed = commit_idempotent(session, idem_key, "purchase_return", idem_payload, result)
        return result
    except Exception:
        session.rollback()
        raise


@router.get("/api/purchase-orders", response_model=None)
def get_purchase_orders(
    session: Session = Depends(get_session),
    actor: Actor = Depends(RequirePermission("procurement:view"))
):
    orders = session.exec(
        select(PurchaseOrder)
        .where(PurchaseOrder.status != "OPENING")
        .order_by(PurchaseOrder.id.desc())
        .limit(500)
    ).all()
    return serialize_purchase_orders(orders, actor)

@router.get("/api/purchase-orders/{po_id}")
def get_purchase_order(
    po_id: int,
    session: Session = Depends(get_session),
    actor: Actor = Depends(RequirePermission("procurement:view")),
):
    """采购单 JSON 明细，供报表钻取。"""
    po = session.get(PurchaseOrder, po_id)
    if not po:
        raise HTTPException(status_code=404, detail="Orden de compra no encontrada")
    payload = serialize_purchase_order(po, actor)
    supplier = session.get(Supplier, po.supplier_id)
    payload["supplier_name"] = supplier.name if supplier else "-"
    return payload


@router.get("/api/purchase-orders/{po_id}/pdf")
def get_purchase_order_pdf(
    po_id: int,
    copy: str = Query("full", description="full=含价格；receipt=收货联，不含价格"),
    paper: Optional[str] = Query(None, description="Papel: a4 / a5 / letter"),
    session: Session = Depends(get_session),
    actor: Actor = Depends(RequirePermission("procurement:view")),
):
    """采购订单 A4 PDF：full 需成本权限；receipt 收货联只显示数量。"""
    from app.services.doc_pdf import build_purchase_order_pdf
    from app.services.print_templates import template_layout

    paper = (paper or "a4").strip().lower()
    if paper not in ("a4", "a5", "letter"):
        raise HTTPException(status_code=400, detail="Invalid paper")

    copy = (copy or "full").strip().lower()
    if copy not in {"full", "receipt"}:
        raise HTTPException(status_code=400, detail="copy must be full or receipt")
    if copy == "full" and not can_view_cost(actor):
        raise HTTPException(
            status_code=403,
            detail=t("AUTH_PERMISSION_MISSING", permission="data:cost_view"),
        )

    po = session.get(PurchaseOrder, po_id)
    if not po:
        raise HTTPException(status_code=404, detail="Orden de compra no encontrada")

    supplier_obj = session.get(Supplier, po.supplier_id)
    try:
        items = json.loads(po.items_json or "[]")
    except Exception:
        items = []

    settings = read_system_settings(session)

    buf = io.BytesIO()
    build_purchase_order_pdf(
        layout=template_layout(session, "purchase_order", paper),
        paper=paper,
        pdf_path=buf,
        po=po,
        supplier_obj=supplier_obj,
        items=items,
        settings=settings,
        vendor_name=actor.username,
        rate=float(getattr(settings, "bcv_rate", 0) or 0),
        show_costs=(copy == "full"),
    )
    buf.seek(0)
    suffix = "receipt" if copy == "receipt" else "full"
    return StreamingResponse(
        buf,
        media_type="application/pdf",
        headers={"Content-Disposition": f'inline; filename="PO_{po.po_no}_{suffix}.pdf"'},
    )


@router.get(
    "/api/suppliers/{supplier_id}/statement",
    dependencies=[Depends(RequireAnyPermission("financial:view", "procurement:pay"))],
)
def get_supplier_statement(
    supplier_id: int,
    lang: str = "zh",
    session: Session = Depends(get_session),
    actor: Actor = Depends(RequirePermission("procurement:view"))
):
    """下载供应商对账单 PDF（支持 ?lang=zh/en/es）"""
    if not can_view_supplier_debt(actor):
        raise HTTPException(
            status_code=403,
            detail=t("AUTH_PERMISSION_MISSING", permission="financial:view | procurement:pay"),
        )
    sup = session.get(Supplier, supplier_id)
    if not sup:
        raise HTTPException(status_code=404, detail=t("SUPPLIER_NOT_FOUND"))
        
    # 查询该供应商的所有采购单和付款记录
    orders = session.exec(select(PurchaseOrder).where(PurchaseOrder.supplier_id == supplier_id)).all()
    payments = session.exec(
        select(SupplierPaymentRecord)
        .where(SupplierPaymentRecord.supplier_id == supplier_id)
        .where(SupplierPaymentRecord.voided_at.is_(None))
    ).all()
    
    pdf_bytes = generate_supplier_statement(sup, orders, payments, lang=lang, db_session=session)
    
    return StreamingResponse(
        io.BytesIO(pdf_bytes),
        media_type="application/pdf",
        headers={"Content-Disposition": f"attachment; filename=statement_{supplier_id}.pdf"}
    )


@router.get(
    "/api/suppliers/aging-report",
    dependencies=[Depends(RequireAnyPermission("financial:view", "procurement:pay"))],
)
def get_aging_report(
    as_of: Optional[str] = None,
    session: Session = Depends(get_session),
    actor: Actor = Depends(RequirePermission("procurement:view")),
):
    """供应商应付账龄；as_of 为委内瑞拉业务截止日，缺省今天。"""
    if not can_view_supplier_debt(actor):
        raise HTTPException(
            status_code=403,
            detail=t("AUTH_PERMISSION_MISSING", permission="financial:view | procurement:pay"),
        )
    try:
        as_of_date = parse_as_of(as_of)
    except ValueError:
        raise HTTPException(status_code=400, detail=t("DATE_FORMAT_INVALID"))
    return get_ap_aging(session, as_of_date)["entities"]
