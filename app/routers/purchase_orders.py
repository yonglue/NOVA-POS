import logging
logger = logging.getLogger(__name__)

import io
"""采购订单：创建 / 收货入库（联动库存、成本、应付账款、流水）/ 列表。"""

import json
from decimal import Decimal, ROUND_HALF_UP
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException
from app.i18n import t
from pydantic import BaseModel
from sqlalchemy import func, cast, Numeric, Float
from sqlalchemy.exc import IntegrityError
from sqlmodel import Session, select, update

from app.database import get_session
from app.deps import Actor, RequirePermission
from app.models import AutoPart, InventoryTransaction, PurchaseOrder, Supplier, SupplierPaymentRecord
from fastapi.responses import StreamingResponse
from app.services.supplier_statement_pdf import generate_supplier_statement
from app.schemas import CreatePurchaseOrderRequest, SupplierPaymentPayload
from app.services.numbering import make_po_no
from app.services.audit import log_action
import app.services.purchase_receive as purchase_receive
from app.services.fx import to_usd
from datetime import datetime, timezone, timedelta


router = APIRouter(tags=["采购"])


# ──────────────────────────── 供应商接口 ────────────────────────────
class SupplierCreatePayload(BaseModel):
    name: str
    contact_person: Optional[str] = None
    phone: Optional[str] = None
    address: Optional[str] = None

class SupplierUpdatePayload(BaseModel):
    name: str
    contact_person: Optional[str] = None
    phone: Optional[str] = None
    address: Optional[str] = None


@router.get("/api/suppliers")
def get_suppliers(
    session: Session = Depends(get_session),
    actor: Actor = Depends(RequirePermission("procurement:view"))
):
    """获取所有供应商列表"""
    return session.exec(select(Supplier).order_by(Supplier.name)).all()


@router.post("/api/suppliers")
def create_supplier(
    payload: SupplierCreatePayload,
    session: Session = Depends(get_session),
    actor: Actor = Depends(RequirePermission("procurement:manage"))
):
    """新建供应商"""
    existing = session.exec(select(Supplier).where(Supplier.name == payload.name)).first()
    if existing:
        raise HTTPException(status_code=400, detail=t("SUPPLIER_NAME_EXISTS"))
    
    sup = Supplier(
        name=payload.name,
        contact_person=payload.contact_person or "",
        phone=payload.phone or "",
        address=payload.address or "",
        debt_usd=0.0
    )
    session.add(sup)
    session.commit()
    session.refresh(sup)
    return sup


@router.put("/api/suppliers/{supplier_id}")
def update_supplier(
    supplier_id: int,
    payload: SupplierUpdatePayload,
    session: Session = Depends(get_session),
    actor: Actor = Depends(RequirePermission("procurement:manage"))
):
    """修改供应商"""
    sup = session.get(Supplier, supplier_id)
    if not sup:
        raise HTTPException(status_code=404, detail=t("SUPPLIER_NOT_FOUND"))
        
    if sup.name != payload.name:
        existing = session.exec(select(Supplier).where(Supplier.name == payload.name)).first()
        if existing:
            raise HTTPException(status_code=400, detail=t("SUPPLIER_NAME_EXISTS"))
            
    sup.name = payload.name
    sup.contact_person = payload.contact_person or ""
    sup.phone = payload.phone or ""
    sup.address = payload.address or ""
    
    session.add(sup)
    session.commit()
    session.refresh(sup)
    return sup


@router.delete("/api/suppliers/{supplier_id}")
def delete_supplier(
    supplier_id: int,
    session: Session = Depends(get_session),
    actor: Actor = Depends(RequirePermission("procurement:manage"))
):
    """删除供应商（带有安全检查）"""
    sup = session.get(Supplier, supplier_id)
    if not sup:
        raise HTTPException(status_code=404, detail=t("SUPPLIER_NOT_FOUND"))
        
    if sup.debt_usd > 0:
        raise HTTPException(status_code=400, detail=t("SUPPLIER_HAS_DEBT", amount=f"{sup.debt_usd:.2f}"))
        
    has_po = session.exec(select(PurchaseOrder).where(PurchaseOrder.supplier_id == supplier_id)).first()
    if has_po:
        raise HTTPException(status_code=400, detail=t("SUPPLIER_HAS_PO"))

    session.delete(sup)
    session.commit()
    return {"status": "success", "message": "Proveedor eliminado"}


# ──────────────────────────── 供应商付款 ────────────────────────────
@router.post("/api/suppliers/{supplier_id}/pay")
def pay_supplier(
    supplier_id: int,
    payload: SupplierPaymentPayload,
    session: Session = Depends(get_session),
    actor: Actor = Depends(RequirePermission("procurement:manage")),
):
    sup = session.get(Supplier, supplier_id)
    if not sup:
        raise HTTPException(status_code=404, detail=t("SUPPLIER_NOT_FOUND"))

    # 🌟 强制使用服务端权威汇率折算，忽略前端传入的 exchange_rate
    try:
        amount_usd, rate_snapshot = to_usd(payload.amount_paid, payload.currency)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))  # ✅ fx.py 已三语化，str(exc) 自动跟随当前语言

    if amount_usd <= 0:
        raise HTTPException(status_code=400, detail=t("PO_PAYMENT_POSITIVE"))

    current_debt = Decimal(str(sup.debt_usd or 0)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    if amount_usd > current_debt:
        raise HTTPException(status_code=400, detail=t("PO_PAYMENT_EXCEEDED", amount=f"{amount_usd:.2f}", debt=f"{current_debt:.2f}"))

    # 原子扣减应付账款，防并发冲突
    paid = session.exec(
        update(Supplier)
        .where(
            Supplier.id == sup.id,
            func.coalesce(Supplier.debt_usd, 0.0) >= float(amount_usd),
        )
        .values(
            debt_usd=cast(func.round(cast(func.coalesce(Supplier.debt_usd, 0.0) - float(amount_usd), Numeric), 2), Float)
        )
        .execution_options(synchronize_session=False)
    )
    if paid.rowcount != 1:
        session.rollback()
        raise HTTPException(status_code=409, detail=t("PO_PAYMENT_CONFLICT"))

    record = SupplierPaymentRecord(
        supplier_id=sup.id,
        supplier_name=sup.name,
        amount_usd=float(amount_usd),
        currency=payload.currency.strip().upper(),
        original_amount=float(payload.amount_paid),
        exchange_rate=float(rate_snapshot.rate) if rate_snapshot else 1.0,
        payment_method=payload.payment_method,
        reference_no=payload.reference_no,
        notes=payload.notes,
    )
    session.add(record)

    # 🌟 新增：FIFO 核销未结清采购单
    allocations = []
    remaining_to_allocate = float(amount_usd)
    unpaid_pos = session.exec(
        select(PurchaseOrder)
        .where(
            PurchaseOrder.supplier_id == sup.id,
            PurchaseOrder.status == "received",
            PurchaseOrder.payment_status.in_(["UNPAID", "PARTIAL"])
        )
        .order_by(PurchaseOrder.created_at.asc())
    ).all()

    for po in unpaid_pos:
        if remaining_to_allocate <= 0:
            break
        
        po_unpaid = po.total_amount_usd - po.paid_amount_usd
        if po_unpaid <= 0:
            continue
            
        before_paid = po.paid_amount_usd
        if remaining_to_allocate >= po_unpaid:
            po.paid_amount_usd = po.total_amount_usd
            po.payment_status = "PAID"
            remaining_to_allocate -= po_unpaid
        else:
            po.paid_amount_usd += remaining_to_allocate
            po.payment_status = "PARTIAL"
            remaining_to_allocate = 0
        
        allocations.append({
            "po_no": po.po_no,
            "amount": round(po.paid_amount_usd - before_paid, 2),
            "status": po.payment_status,
            "unpaid_remaining": round(po.total_amount_usd - po.paid_amount_usd, 2),
        })
        session.add(po)

    session.commit()

    rate_desc = f", tasa {rate_snapshot.rate} ({rate_snapshot.source})" if rate_snapshot else ""
    log_action(
        session, actor.username, actor.role, "SUPPLIER_PAYMENT",
        f"Pago a proveedor {sup.name}: ${amount_usd:.2f} USD (moneda original {payload.amount_paid} {payload.currency}{rate_desc})",
    )
    remaining_debt_after = round(float(current_debt) - float(amount_usd), 2)
    return {
        "status": "success",
        "message": "Pago registrado con éxito",
        "amount_usd": float(amount_usd),
        "allocations": allocations,
        "remaining_debt": remaining_debt_after,
    }


# ──────────────────────────── 采购订单接口 ────────────────────────────
@router.post("/api/purchase-orders")
def create_purchase_order(
    payload: CreatePurchaseOrderRequest,
    actor: Actor = Depends(RequirePermission("procurement:manage")),
    session: Session = Depends(get_session),
):
    supplier_name = payload.supplier_name.strip()
    if not supplier_name:
        supplier_name = "Proveedor general / Cliente ocasional"
        
    supplier = session.exec(select(Supplier).where(Supplier.name == supplier_name)).first()
    if not supplier:
        supplier = Supplier(name=supplier_name, contact_person="Contacto predeterminado", debt_usd=0.0)
        session.add(supplier)
        session.flush()

    po_no = payload.po_no.strip() if payload.po_no and payload.po_no.strip() else make_po_no()
    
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
        snapshot["unit_price"] = float(item.unit_price)
        items_snapshot.append(snapshot)

    total_amount_usd = total_amount_cents / 100

    po = PurchaseOrder(
        po_no=po_no,
        supplier_id=supplier.id,
        status="PENDING",
        total_amount_usd=total_amount_usd,
        items_json=json.dumps(items_snapshot, ensure_ascii=False),
    )
    session.add(po)
    session.commit()
    session.refresh(po)
    po_id = po.id

    log_action(
        session=session,
        username=actor.username,
        role=actor.role,
        action="CREATE_PURCHASE_ORDER",
        details=f"Crear orden de compra: {po_no}, proveedor: {supplier_name}, total estimado: ${total_amount_usd:.2f}",
    )

    return {"status": "success", "po_id": po_id, "po_no": po_no, "message": "Orden de compra creada (pendiente de recepción)"}


@router.put("/api/purchase-orders/{po_id}/cancel")
def cancel_purchase_order(
    po_id: int,
    session: Session = Depends(get_session),
    actor: Actor = Depends(RequirePermission("procurement:view"))
):
    po = session.get(PurchaseOrder, po_id)
    if not po:
        raise HTTPException(status_code=404, detail=t("PO_NOT_FOUND"))
    if po.status != "PENDING":
        raise HTTPException(status_code=400, detail=t("PO_MUST_BE_PENDING"))
    
    po.status = "CANCELLED"
    session.add(po)
    session.commit()
    
    log_action(session, actor.username, actor.role, "CANCEL_PURCHASE_ORDER", f"Anular orden de compra: {po.po_no}")
    return {"status": "success", "message": "Orden de compra anulada"}


@router.post("/api/purchase-orders/{po_id}/receive")
def receive_purchase_order(
    po_id: int, 
    actor: Actor = Depends(RequirePermission("procurement:manage")),
    session: Session = Depends(get_session)
):
    try:
        # 1. 抢占 PO 状态，防止并发重复收货
        claimed = session.exec(
            update(PurchaseOrder)
            .where(PurchaseOrder.id == po_id, PurchaseOrder.status == "PENDING")
            .values(status="RECEIVING")
        )
        if claimed.rowcount == 0:
            po_check = session.get(PurchaseOrder, po_id)
            if not po_check:
                raise HTTPException(status_code=404, detail=t("PO_NOT_FOUND"))
            raise HTTPException(status_code=400, detail=t("PO_ALREADY_RECEIVED"))

        po = session.get(PurchaseOrder, po_id)
        supplier = session.get(Supplier, po.supplier_id)

        # 2. 解析并校验明细
        parsed_items, total_order_amount = purchase_receive.parse_po_items(po.items_json)

        # 3. 循环处理商品入库、更新成本和记录流水
        for item in parsed_items:
            purchase_receive.process_part_receive(
                session,
                item,
                supplier.name if supplier else "Unknown Supplier",
                actor.username,
            )

        # 4. 更新供应商应付账款
        purchase_receive.update_supplier_debt(session, supplier, total_order_amount)

        # 5. 更新 PO 状态与账期
        terms_days = supplier.payment_terms if supplier else 30
        po.due_date = datetime.now(timezone.utc).replace(tzinfo=None) + timedelta(days=terms_days)
        po.payment_status = "UNPAID"
        po.paid_amount_usd = 0.0
        po.status = "received"
        po.received_at = datetime.now(timezone.utc).replace(tzinfo=None)
        session.add(po)
        
        session.commit()

        log_action(
            session=session,
            username=actor.username,
            role=actor.role,
            action="RECEIVE_PURCHASE_ORDER",
            details=f"Recepción de compra completada: {po.po_no}, proveedor: {supplier.name if supplier else 'Desconocido'}, total: ${total_order_amount:.2f}",
        )

        return {
            "status": "success",
            "po_id": po_id,
            "message": "Recepción exitosa: stock incrementado, movimiento registrado, cuenta por pagar acumulada",
        }

    except HTTPException:
        session.rollback()
        raise
    except IntegrityError:
        session.rollback()
        raise HTTPException(status_code=409, detail=t("PO_PART_CONFLICT"))
    except Exception as e:
        session.rollback()
        logger.exception(f"❌ Error grave en recepción de compra, rollback ejecutado. Detalle: {e}")
        raise HTTPException(status_code=500, detail=t("PO_RECEIVE_FAILED", error=str(e)))


@router.get("/api/purchase-orders")
def get_purchase_orders(
    session: Session = Depends(get_session),
    actor: Actor = Depends(RequirePermission("procurement:view"))
):
    return session.exec(
        select(PurchaseOrder).order_by(PurchaseOrder.id.desc()).limit(500)
    ).all()

@router.get("/api/suppliers/{supplier_id}/statement")
def get_supplier_statement(
    supplier_id: int,
    lang: str = "zh",
    session: Session = Depends(get_session),
    actor: Actor = Depends(RequirePermission("procurement:view"))
):
    """下载供应商对账单 PDF（支持 ?lang=zh/en/es）"""
    sup = session.get(Supplier, supplier_id)
    if not sup:
        raise HTTPException(status_code=404, detail=t("SUPPLIER_NOT_FOUND"))
        
    # 查询该供应商的所有采购单和付款记录
    orders = session.exec(select(PurchaseOrder).where(PurchaseOrder.supplier_id == supplier_id)).all()
    payments = session.exec(select(SupplierPaymentRecord).where(SupplierPaymentRecord.supplier_id == supplier_id)).all()
    
    pdf_bytes = generate_supplier_statement(sup, orders, payments, lang=lang, db_session=session)
    
    return StreamingResponse(
        io.BytesIO(pdf_bytes),
        media_type="application/pdf",
        headers={"Content-Disposition": f"attachment; filename=statement_{supplier_id}.pdf"}
    )


@router.get("/api/suppliers/aging-report")
def get_aging_report(
    session: Session = Depends(get_session),
    actor: Actor = Depends(RequirePermission("procurement:view"))
):
    """获取供应商应付账款账龄分析数据"""
    suppliers = session.exec(select(Supplier).where(Supplier.debt_usd > 0)).all()
    result = []
    now = datetime.now(timezone.utc).replace(tzinfo=None)

    for sup in suppliers:
        unpaid_pos = session.exec(
            select(PurchaseOrder).where(
                PurchaseOrder.supplier_id == sup.id,
                PurchaseOrder.status == "received",
                PurchaseOrder.payment_status.in_(["UNPAID", "PARTIAL"])
            ).order_by(PurchaseOrder.due_date.asc())
        ).all()

        total_overdue = 0.0
        current_due = 0.0
        over_1_30 = 0.0
        over_31_plus = 0.0
        details = []

        for po in unpaid_pos:
            unpaid_amt = po.total_amount_usd - po.paid_amount_usd
            if unpaid_amt <= 0:
                continue

            overdue_days = 0
            if po.due_date:
                overdue_days = (now - po.due_date).days
            
            if overdue_days <= 0:
                current_due += unpaid_amt
            elif overdue_days <= 30:
                over_1_30 += unpaid_amt
                total_overdue += unpaid_amt
            else:
                over_31_plus += unpaid_amt
                total_overdue += unpaid_amt

            details.append({
                "po_no": po.po_no,
                "total": round(po.total_amount_usd, 2),
                "paid": round(po.paid_amount_usd, 2),
                "unpaid": round(unpaid_amt, 2),
                "due_date": po.due_date.strftime("%Y-%m-%d") if po.due_date else "N/A",
                "overdue_days": overdue_days
            })

        result.append({
            "supplier_id": sup.id,
            "supplier_name": sup.name,
            "payment_terms": sup.payment_terms,
            "total_debt": round(sup.debt_usd, 2),
            "current_due": round(current_due, 2),
            "overdue_1_30": round(over_1_30, 2),
            "overdue_31_plus": round(over_31_plus, 2),
            "total_overdue": round(total_overdue, 2),
            "details": details
        })

    return result


