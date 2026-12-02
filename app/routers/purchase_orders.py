import logging
logger = logging.getLogger(__name__)

import io
"""采购订单：创建 / 收货入库（联动库存、成本、应付账款、流水）/ 列表。"""

import json
from decimal import Decimal, ROUND_HALF_UP
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from app.i18n import t
from pydantic import BaseModel
from sqlalchemy import and_, func, cast, Numeric, Float
from sqlalchemy.exc import IntegrityError
from sqlmodel import Session, select, update

from app.database import get_session
from app.services.idempotency import (
    commit_idempotent,
    operation_key,
    replay_or_conflict,
)
from app.services.search import search_clauses
from app.deps import Actor, RequirePermission, can_view_supplier_debt, can_view_cost
from app.models import (
    Product,
    InventoryTransaction,
    PurchaseOrder,
    Supplier,
    SupplierPaymentRecord,
    SupplierPaymentAllocation,
)
from app.services.aging import get_ap_aging, parse_as_of, utc_to_ve_date
from fastapi.responses import StreamingResponse
from app.services.supplier_statement_pdf import generate_supplier_statement
from app.schemas import CreatePurchaseOrderRequest, SupplierPaymentPayload, ReceivePurchaseOrderRequest
from app.services.numbering import make_po_no
from app.services.config_service import read_system_settings
from app.services.audit import log_action
from app.services.data_visibility import serialize_purchase_order, serialize_purchase_orders
import app.services.purchase_receive as purchase_receive
from app.services.fx import to_usd
from datetime import datetime, timezone, timedelta


router = APIRouter(tags=["采购"])


# ──────────────────────────── 供应商接口 ────────────────────────────
class SupplierCreatePayload(BaseModel):
    name: str
    contact_person: Optional[str] = None
    phone: Optional[str] = None
    rif_or_cedula: Optional[str] = None
    address: Optional[str] = None

class SupplierUpdatePayload(BaseModel):
    name: str
    contact_person: Optional[str] = None
    phone: Optional[str] = None
    rif_or_cedula: Optional[str] = None
    address: Optional[str] = None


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
    rows = []
    for supplier in suppliers:
        payload = supplier.model_dump()
        if not can_view_supplier_debt(actor):
            payload.pop("debt_usd", None)
            payload.pop("credit_limit", None)
            payload.pop("payment_terms", None)
        rows.append(payload)
    return rows


@router.post("/api/suppliers")
def create_supplier(
    payload: SupplierCreatePayload,
    session: Session = Depends(get_session),
    actor: Actor = Depends(RequirePermission("procurement:suppliers"))
):
    """新建供应商"""
    existing = session.exec(select(Supplier).where(Supplier.name == payload.name)).first()
    if existing:
        raise HTTPException(status_code=400, detail=t("SUPPLIER_NAME_EXISTS"))
    
    sup = Supplier(
        name=payload.name,
        contact_person=payload.contact_person or "",
        phone=payload.phone or "",
        rif_or_cedula=(payload.rif_or_cedula or "").strip() or None,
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
    actor: Actor = Depends(RequirePermission("procurement:suppliers"))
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
    sup.rif_or_cedula = (payload.rif_or_cedula or "").strip() or None
    sup.address = payload.address or ""
    
    session.add(sup)
    session.commit()
    session.refresh(sup)
    return sup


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
        raise HTTPException(status_code=400, detail=t("SUPPLIER_HAS_DEBT", amount=f"{sup.debt_usd:.2f}"))
        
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
    session.delete(sup)
    session.commit()
    return {"status": "success", "message": "Proveedor eliminado"}


# ──────────────────────────── 供应商付款 ────────────────────────────
@router.post("/api/suppliers/{supplier_id}/pay")
def pay_supplier(
    supplier_id: int,
    payload: SupplierPaymentPayload,
    session: Session = Depends(get_session),
    actor: Actor = Depends(RequirePermission("procurement:pay")),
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
    session.flush()  # 先拿到 payment id，再写核销明细

    # 🌟 新增：FIFO 核销未结清采购单
    allocations = []
    remaining_to_allocate = float(amount_usd)
    unpaid_pos = session.exec(
        select(PurchaseOrder)
        .where(
            PurchaseOrder.supplier_id == sup.id,
            PurchaseOrder.status.in_(["RECEIVED", "PARTIALLY_RECEIVED", "OPENING"]),
            PurchaseOrder.payment_status.in_(["UNPAID", "PARTIAL"])
        )
        .order_by(PurchaseOrder.created_at.asc())
    ).all()

    for po in unpaid_pos:
        if remaining_to_allocate <= 0:
            break
        
        po_payable = round(float(po.payable_amount_usd or 0.0), 2)
        po_unpaid = round(po_payable - float(po.paid_amount_usd or 0.0), 2)
        if po_unpaid <= 0:
            continue

        before_paid = float(po.paid_amount_usd or 0.0)
        allocated = round(min(float(remaining_to_allocate), po_unpaid), 2)
        po.paid_amount_usd = round(before_paid + allocated, 2)
        po.payment_status = "PAID" if po.paid_amount_usd >= po_payable - 0.009 else "PARTIAL"
        remaining_to_allocate = round(float(remaining_to_allocate) - allocated, 2)
        
        allocation_amount = round(po.paid_amount_usd - before_paid, 2)
        session.add(SupplierPaymentAllocation(
            payment_id=record.id,
            purchase_order_id=po.id,
            amount_usd=allocation_amount,
            effective_date=utc_to_ve_date(record.created_at),
            allocation_type="FIFO",
            reconstructed=False,
        ))
        allocations.append({
            "po_no": po.po_no,
            "amount": allocation_amount,
            "status": po.payment_status,
            "unpaid_remaining": round(po_payable - po.paid_amount_usd, 2),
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
    actor: Actor = Depends(RequirePermission("procurement:create")),
    _cost_actor: Actor = Depends(RequirePermission("data:cost_view")),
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
    session.commit()
    session.refresh(po)
    po_id = po.id

    log_action(
        session=session,
        username=actor.username,
        role=actor.role,
        action="CREATE_PURCHASE_ORDER",
        details=f"Crear orden de compra: {po_no}, proveedor: {supplier_name}, base: ${base_amount_usd:.2f}, IVA: ${iva_amount_usd:.2f}, IGTF: ${igtf_amount_usd:.2f}, total: ${total_amount_usd:.2f}, llegada estimada: {payload.expected_date or 'N/A'}",
    )

    return {"status": "success", "po_id": po_id, "po_no": po_no, "message": "Orden de compra creada (pendiente de recepción)"}


@router.put("/api/purchase-orders/{po_id}/cancel")
def cancel_purchase_order(
    po_id: int,
    session: Session = Depends(get_session),
    actor: Actor = Depends(RequirePermission("procurement:cancel"))
):
    po = session.get(PurchaseOrder, po_id)
    if not po:
        raise HTTPException(status_code=404, detail="Orden de compra no encontrada")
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
        if po.status == "RECEIVED":
            raise HTTPException(status_code=400, detail=t("PO_ALREADY_RECEIVED"))
        if po.status not in ("PENDING", "PARTIALLY_RECEIVED"):
            raise HTTPException(
                status_code=400,
                detail=t("PO_STATUS_NOT_RECEIVABLE", status=po.status),
            )

        supplier = session.get(Supplier, po.supplier_id)
        parsed_items, _total_order_amount = purchase_receive.parse_po_items(po.items_json)
        # 采购 IVA / IGTF 不可抵扣：按底价比例分摊，进库存成本，也进供应商应付。
        po_iva = float(po.iva_amount_usd or 0.0)
        po_igtf = float(po.igtf_amount_usd or 0.0)
        po_base = float(po.base_amount_usd or 0.0)
        if po_base <= 0:
            # 老数据兜底：底额缺失时从总额反推，避免把税额重复计入底价。
            po_base = max(0.0, float(po.total_amount_usd or 0.0) - po_iva - po_igtf)
        iva_rate = po_iva / po_base if po_base > 0 else 0.0
        igtf_rate = po_igtf / po_base if po_base > 0 else 0.0

        def item_key(oem, brand):
            return (
                (oem or "").strip().upper(),
                (brand or "GENERAL").strip().upper() or "GENERAL",
            )

        ordered = {}
        for item in parsed_items:
            ordered[item_key(item["oem"], item["brand"])] = item

        received_map = {}
        if po.received_items_json:
            try:
                for item in json.loads(po.received_items_json):
                    key = item_key(item.get("oem"), item.get("brand"))
                    received_map[key] = int(item.get("received_quantity") or 0)
            except Exception:
                received_map = {}

        requested = {}
        # payload.items 为空（如旧客户端发送 {}）时按“收剩余全部”兼容处理。
        if payload is not None and payload.items:
            for line in payload.items:
                key = item_key(line.oem, line.brand)
                if key not in ordered:
                    raise HTTPException(
                        status_code=400,
                        detail=t("PO_RECEIVE_ITEM_NOT_FOUND", oem=line.oem),
                    )
                requested[key] = requested.get(key, 0) + int(line.quantity)
        else:
            # 兼容旧调用：不带明细时整单收剩余数量。
            for key, item in ordered.items():
                remaining = int(item["quantity"]) - received_map.get(key, 0)
                if remaining > 0:
                    requested[key] = remaining

        receive_rows = []
        received_amount_cents = 0
        for key, item in ordered.items():
            qty = int(requested.get(key, 0))
            if qty <= 0:
                continue
            remaining = int(item["quantity"]) - received_map.get(key, 0)
            if qty > remaining:
                raise HTTPException(
                    status_code=400,
                    detail=t("PO_RECEIVE_EXCEEDS", oem=item["oem"], pending=remaining),
                )
            line_total = (
                Decimal(str(item["unit_price"])) * Decimal(str(qty))
            ).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
            line_iva = (line_total * Decimal(str(iva_rate))).quantize(
                Decimal("0.01"), rounding=ROUND_HALF_UP
            )
            line_igtf = (line_total * Decimal(str(igtf_rate))).quantize(
                Decimal("0.01"), rounding=ROUND_HALF_UP
            )
            line_cost_total = line_total + line_iva + line_igtf
            unit_cost = (
                Decimal(str(item["unit_price"]))
                * (Decimal("1") + Decimal(str(iva_rate)) + Decimal(str(igtf_rate)))
            ).quantize(Decimal("0.0001"), rounding=ROUND_HALF_UP)
            receive_rows.append({
                "key": key,
                "item": item,
                "quantity": qty,
                "line_total": float(line_total),
                "line_cost_total": float(line_cost_total),
                "unit_cost": float(unit_cost),
            })
            received_amount_cents += int(line_total * 100)

        if not receive_rows:
            raise HTTPException(status_code=400, detail=t("PO_RECEIVE_EMPTY"))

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
            )
            key = row["key"]
            received_map[key] = received_map.get(key, 0) + row["quantity"]

        received_base_amount = Decimal(received_amount_cents) / Decimal("100")
        received_amount = (
            received_base_amount
            + (received_base_amount * Decimal(str(iva_rate))).quantize(
                Decimal("0.01"), rounding=ROUND_HALF_UP
            )
            + (received_base_amount * Decimal(str(igtf_rate))).quantize(
                Decimal("0.01"), rounding=ROUND_HALF_UP
            )
        )
        purchase_receive.update_supplier_debt(session, supplier, received_amount)

        received_snapshot = []
        fully_received = True
        for key, item in ordered.items():
            received_qty = received_map.get(key, 0)
            if received_qty < int(item["quantity"]):
                fully_received = False
            received_snapshot.append({
                **item,
                "received_quantity": received_qty,
                "received_line_total": round(
                    float(Decimal(str(item["unit_price"])) * Decimal(str(received_qty))), 2
                ),
                "received_line_total_with_tax": round(
                    float(Decimal(str(item["unit_price"])) * Decimal(str(received_qty)))
                    * (1 + iva_rate + igtf_rate), 2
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
        result, replayed = commit_idempotent(
            session, idem_key, "purchase_receive", idem_payload, result
        )
        if replayed:
            return result

        if price_approver:
            log_action(
                session=session,
                username=actor.username,
                role=actor.role,
                action="PURCHASE_PRICE_ANOMALY_APPROVED",
                details=f"Recepción con precio anormal autorizada, N°: {po.po_no}, autorizado por: {price_approver}",
            )

        log_action(
            session=session,
            username=actor.username,
            role=actor.role,
            action="RECEIVE_PURCHASE_ORDER",
            details=(
                f"Recepción {status_label} de compra: {po.po_no}, "
                f"proveedor: {supplier.name if supplier else 'Desconocido'}, "
                f"recibido ahora: ${float(received_amount):.2f}, "
                f"acumulado: ${po.received_amount_usd:.2f}, estado: {po.status}"
            ),
        )

        return result

    except HTTPException:
        session.rollback()
        raise
    except IntegrityError:
        session.rollback()
        raise HTTPException(status_code=409, detail=t("PO_PART_CONFLICT"))
    except Exception as e:
        session.rollback()
        logger.exception(f"❌ Error grave en recepción de compra, rollback ejecutado. Detalle: {e}")
        raise HTTPException(status_code=500, detail=t("INTERNAL_ERROR"))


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
    session: Session = Depends(get_session),
    actor: Actor = Depends(RequirePermission("procurement:view")),
):
    """采购订单 A4 PDF：full 需成本权限；receipt 收货联只显示数量。"""
    from app.services.doc_pdf import build_purchase_order_pdf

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


@router.get("/api/suppliers/{supplier_id}/statement")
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
    payments = session.exec(select(SupplierPaymentRecord).where(SupplierPaymentRecord.supplier_id == supplier_id)).all()
    
    pdf_bytes = generate_supplier_statement(sup, orders, payments, lang=lang, db_session=session)
    
    return StreamingResponse(
        io.BytesIO(pdf_bytes),
        media_type="application/pdf",
        headers={"Content-Disposition": f"attachment; filename=statement_{supplier_id}.pdf"}
    )


@router.get("/api/suppliers/aging-report")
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
