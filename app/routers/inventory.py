from uuid import uuid4
"""库存管理：批量出入库 / 盘点 / 移动端极速入库。"""
import json
import math
from datetime import datetime, timezone
from decimal import Decimal
from typing import List, Optional
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, HTTPException, Query, Form, File, UploadFile
from pydantic import BaseModel
from sqlalchemy import func
from sqlmodel import Session, select, update

from app.database import get_session
from app.services.search import search_clauses
from app.deps import Actor, RequirePermission
from app.models import Product, InventoryTransaction
from app.services.data_visibility import can_read_cost, serialize_products
from app.i18n import t
from app.services.audit import log_action

router = APIRouter(tags=["库存"])

class BatchMovementItem(BaseModel):
    part_id: int
    quantity: int
    unit_price: float
    unit: str = "base"


class BatchMovementPayload(BaseModel):
    direction: str
    reason: str
    reference: Optional[str] = ""
    authorized_by: Optional[str] = ""
    items: List[BatchMovementItem]


@router.get("/api/parts/paginated")
def get_parts_paginated(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    q: Optional[str] = None,
    low_stock: bool = False,
    out_of_stock: bool = False,
    session: Session = Depends(get_session),
    actor: Actor = Depends(RequirePermission("parts:view")),
):
    """移动端商品列表分页：服务端过滤 + 全局库存聚合，消灭全量拉取。"""
    from sqlalchemy import and_, case as sa_case, func, or_

    base = select(Product)

    if q:
        # 统一搜索：数字字母分离 + 词序无关（「co la 35ml」可命中）
        clauses = search_clauses(Product, q)
        if clauses:
            base = base.where(and_(*clauses))

    if low_stock:
        base = base.where(Product.stock <= sa_case((Product.min_stock > 5, Product.min_stock), else_=5))
    if out_of_stock:
        base = base.where(Product.stock <= 0)

    total = session.exec(select(func.count()).select_from(base.subquery())).one()

    # 全局 stats（不受分页/搜索影响；cost_price 为 0 时回退 price*0.7）
    cost_expr = sa_case(
        (Product.cost_price > 0, Product.cost_price),
        else_=Product.price * 0.7,
    )
    total_skus, total_value, low_stock_count, out_of_stock_count = session.exec(select(
        func.count(Product.id),
        func.coalesce(func.sum(Product.stock * cost_expr), 0.0),
        func.coalesce(func.sum(sa_case(
            (Product.stock <= sa_case((Product.min_stock > 5, Product.min_stock), else_=5), 1),
            else_=0,
        )), 0),
        func.coalesce(func.sum(sa_case(
            (Product.stock <= 0, 1),
            else_=0,
        )), 0),
    )).one()

    items = session.exec(
        base.order_by(Product.id.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()

    stats = {
        "total_skus": int(total_skus),
        "total_value": float(total_value),
        "low_stock_count": int(low_stock_count),
        "out_of_stock_count": int(out_of_stock_count),
    }
    if not can_read_cost(actor):
        stats.pop("total_value", None)

    return {
        "items": serialize_products(items, actor),
        "total": int(total),
        "stats": stats,
    }

_VENEZUELA_TZ = ZoneInfo("America/Caracas")

@router.post("/api/inventory/batch-movements")
def create_batch_inventory_movement(
    payload: BatchMovementPayload,
    session: Session = Depends(get_session),
    actor: Actor = Depends(RequirePermission("parts:stock_adjust")),
):
    if payload.direction not in ("IN", "OUT"):
        raise HTTPException(status_code=400, detail="direction must be IN or OUT")
    if not payload.reason.strip():
        raise HTTPException(status_code=400, detail="reason is required")
    if not payload.items:
        raise HTTPException(status_code=400, detail="items must not be empty")

    for item in payload.items:
        if item.quantity <= 0:
            raise HTTPException(status_code=400, detail="quantity must be positive")
        if not math.isfinite(item.unit_price) or item.unit_price < 0:
            raise HTTPException(status_code=400, detail="unit_price must be non-negative")
        if item.unit not in ("base", "packaging"):
            raise HTTPException(status_code=400, detail="unit must be base or packaging")

    part_ids = {item.part_id for item in payload.items}
    parts = session.exec(
        select(Product)
        .where(Product.id.in_(part_ids))
        .with_for_update()
    ).all()
    parts_by_id = {part.id: part for part in parts}

    missing_ids = part_ids - set(parts_by_id)
    if missing_ids:
        raise HTTPException(
            status_code=400,
            detail=f"unknown part_id(s): {', '.join(map(str, sorted(missing_ids)))}",
        )

    quantities_by_part: dict[int, int] = {}
    for item in payload.items:
        part = parts_by_id[item.part_id]
        base_qty = item.quantity
        if item.unit == "packaging":
            if part.packaging_qty <= 0:
                raise HTTPException(
                    status_code=400,
                    detail=f"invalid packaging quantity for part_id {item.part_id}",
                )
            base_qty *= part.packaging_qty
        quantities_by_part[item.part_id] = (
            quantities_by_part.get(item.part_id, 0) + base_qty
        )

    if payload.direction == "OUT":
        insufficient = [
            f"{part_id} (available {parts_by_id[part_id].stock}, requested {quantity})"
            for part_id, quantity in quantities_by_part.items()
            if parts_by_id[part_id].stock < quantity
        ]
        if insufficient:
            raise HTTPException(
                status_code=400,
                detail=f"insufficient stock: {', '.join(insufficient)}",
            )

    batch_no = f"INV-{uuid4().hex[:12].upper()}"
    reference = (payload.reference or "").strip()

    try:
        for item in payload.items:
            part = parts_by_id[item.part_id]
            base_qty = item.quantity
            if item.unit == "packaging":
                base_qty *= part.packaging_qty
            delta = base_qty if payload.direction == "IN" else -base_qty
            part.stock += delta
            session.add(part)
            session.add(
                InventoryTransaction(
                    part_id=part.id,
                    part_oem=part.oem,
                    part_name=part.name,
                    type=payload.direction,
                    quantity=base_qty,
                    balance_after=part.stock,
                    unit_price=item.unit_price,
                    total_amount=base_qty * item.unit_price,
                    customer_or_supplier=reference or payload.reason.strip(),
                    operator=actor.username,
                    authorized_by=payload.authorized_by,
                    batch_no=batch_no,
                    reason=payload.reason.strip(),
                    timestamp=datetime.now(timezone.utc).replace(tzinfo=None),
                )
            )

        session.commit()
    except Exception:
        session.rollback()
        logger.exception("Batch inventory movement failed; transaction rolled back")
        raise

    return {
        "status": "success",
        "batch_no": batch_no,
        "direction": payload.direction,
        "processed_count": len(payload.items),
    }


# ==================== 🌟 库存盘点接口 ====================
class AuditItemPayload(BaseModel):
    part_id: int
    actual_stock: int
    reason: Optional[str] = ""

class AuditPayload(BaseModel):
    items: List[AuditItemPayload]
    reason: Optional[str] = ""
    note: Optional[str] = ""

@router.post("/api/inventory/audit")
def audit_inventory(
    payload: AuditPayload,
    session: Session = Depends(get_session),
    actor: Actor = Depends(RequirePermission("parts:stock_adjust")),
):
    """批次盘点：先全量校验，再一次性调整库存并写汇总/逐项审计日志。"""
    if not payload.items:
        raise HTTPException(status_code=400, detail="El conteo no contiene productos.")

    batch_no = (
        f"AUDIT-{datetime.now(ZoneInfo('America/Caracas')).strftime('%Y%m%d%H%M%S')}"
        f"-{uuid4().hex[:4].upper()}"
    )
    operator = actor.username
    batch_reason = (payload.reason or "").strip() or "No especificado"
    notes = (payload.note or "").strip()

    # 先校验全部行，避免执行到一半才发现重复 ID / 负库存 / 商品不存在。
    seen_ids: set[int] = set()
    parts_by_id: dict[int, Product] = {}
    for item in payload.items:
        if item.actual_stock < 0:
            raise HTTPException(
                status_code=400,
                detail=t("PART_AUDIT_QTY_NEGATIVE", part_id=item.part_id),
            )
        if item.part_id in seen_ids:
            raise HTTPException(
                status_code=400,
                detail=f"Producto duplicado en el conteo: {item.part_id}",
            )
        seen_ids.add(item.part_id)

        part = session.get(Product, item.part_id)
        if not part or not part.is_active:
            raise HTTPException(
                status_code=404,
                detail=f"Producto no encontrado: {item.part_id}",
            )
        parts_by_id[item.part_id] = part

    changed_count = 0
    unchanged_count = 0
    audit_logs = []

    for item in payload.items:
        part = parts_by_id[item.part_id]
        old_stock = part.stock
        diff = item.actual_stock - old_stock
        if diff == 0:
            unchanged_count += 1
            continue

        part.stock = item.actual_stock
        session.add(part)

        tx_type = "IN" if diff > 0 else "OUT"
        tx = InventoryTransaction(
            part_id=part.id,
            part_oem=part.oem,
            part_name=part.name,
            type=tx_type,
            quantity=abs(diff),
            balance_after=part.stock,
            unit_price=part.cost_price or 0.0,
            total_amount=abs(diff) * (part.cost_price or 0.0),
            customer_or_supplier=f"Ajuste de inventario|{batch_no}|{operator}",
            operator=operator,
            timestamp=datetime.now(timezone.utc).replace(tzinfo=None),
        )
        session.add(tx)
        changed_count += 1

        item_reason = (item.reason or "").strip() or batch_reason
        audit_logs.append(
            f"Ajuste de inventario (lote:{batch_no}): {part.name}(OEM:{part.oem}) "
            f"stock anterior:{old_stock} -> real:{item.actual_stock}, motivo:{item_reason}"
        )

    session.commit()

    summary = (
        f"Auditoría de inventario (lote:{batch_no}): "
        f"{len(payload.items)} contados, {changed_count} ajustados, "
        f"{unchanged_count} sin diferencia, motivo:{batch_reason}"
    )
    if notes:
        summary += f", nota:{notes}"
    log_action(
        session=session,
        username=actor.username,
        role=actor.role,
        action="STOCK_AUDIT",
        details=summary,
    )

    for log_detail in audit_logs:
        log_action(
            session=session,
            username=actor.username,
            role=actor.role,
            action="UPDATE_STOCK",
            details=log_detail,
        )

    return {
        "status": "success",
        "batch_no": batch_no,
        "counted_count": len(payload.items),
        "changed_count": changed_count,
        "unchanged_count": unchanged_count,
        "message": f"Conteo completado: {changed_count} productos ajustados, {unchanged_count} sin diferencia",
    }



# ==================== 🌟 移动端极速入库接口 ====================
class StockInItem(BaseModel):
    part_id: int
    quantity: int

class StockInPayload(BaseModel):
    items: List[StockInItem]

@router.post("/api/inventory/stock-in")
def mobile_stock_in(
    payload: StockInPayload,
    session: Session = Depends(get_session),
    actor: Actor = Depends(RequirePermission("parts:stock_adjust")),
):
    """移动端连续扫码极速入库（不挂供应商应付，按档案成本记账）"""
    if not payload.items:
        raise HTTPException(status_code=400, detail=t("PART_STOCKIN_EMPTY"))

    batch_no = f"MOBILE-IN-{datetime.now(ZoneInfo('America/Caracas')).strftime('%Y%m%d%H%M%S')}"
    operator = actor.username
    audit_logs = []
    processed_count = 0

    try:
        for item in payload.items:
            if item.quantity <= 0:
                continue

            part = session.get(Product, item.part_id)
            if not part:
                raise HTTPException(status_code=404, detail=t("PART_STOCKIN_NOT_FOUND", part_id=item.part_id))

            old_stock = part.stock
            
            changed = session.exec(
                update(Product)
                .where(Product.id == part.id)
                .values(stock=Product.stock + item.quantity)
                .execution_options(synchronize_session=False)
            )
            if changed.rowcount != 1:
                raise HTTPException(status_code=409, detail=t("PART_UPDATE_CONFLICT", name=part.name))

            unit_cost = part.cost_price or 0.0
            total_amount = item.quantity * unit_cost
            
            tx = InventoryTransaction(
                part_id=part.id,
                part_oem=part.oem,
                part_name=part.name,
                type="PURCHASE_RECEIVE",
                quantity=item.quantity,
                balance_after=part.stock + item.quantity,
                unit_price=unit_cost,
                total_amount=total_amount,
                customer_or_supplier=f"Ingreso rápido móvil|{batch_no}|{operator}",
                operator=operator,
                timestamp=datetime.now(timezone.utc).replace(tzinfo=None)
            )
            session.add(tx)
            processed_count += 1
            
            audit_logs.append(
                f"Ingreso rápido móvil (lote:{batch_no}): {part.name}(OEM:{part.oem}) stock anterior:{old_stock} -> +{item.quantity}"
            )

        session.commit()

        for log_detail in audit_logs:
            log_action(
                session=session,
                username=actor.username,
                role=actor.role,
                action="STOCK_IN",
                details=log_detail
            )

        return {"status": "success", "message": f"{processed_count} productos ingresados exitosamente"}

    except HTTPException:
        session.rollback()
        raise
    except Exception as e:
        session.rollback()
        logger.exception(f"❌ Error en ingreso rápido, rollback ejecutado: {e}")
        raise HTTPException(status_code=500, detail=t("PART_STOCKIN_FAILED"))

# ══════════════════════════ 移动端分页接口 ══════════════════════════