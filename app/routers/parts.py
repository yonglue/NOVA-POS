"""配件主数据：列表 / 新增 / 删除 / 模糊搜索 / 补货建议。"""

import logging
logger = logging.getLogger(__name__)

import json
import math
import os
import re
import shutil
import io
import pandas as pd
from typing import List, Optional
from uuid import uuid4
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile
from app.i18n import t
from sqlalchemy import or_
from sqlalchemy.exc import IntegrityError
from sqlmodel import Session, select, update

from app.config import UPLOAD_DIR
from app.database import get_session
from app.deps import Actor, get_current_actor, RequirePermission
from app.models import AutoPart, InventoryTransaction
from app.services.audit import log_action
from app.schemas import PartCreate, PartUpdate

from pydantic import BaseModel
from datetime import datetime, timezone

router = APIRouter(tags=["配件"])

# 🌟 防护：限制允许上传的图片后缀
ALLOWED_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp", ".gif"}


def _to_decimal(value, field: str, default: str = "0") -> Decimal:
    """表单字符串 → Decimal。非法输入返回 400，而不是未捕获异常变成 500。"""
    raw = ("" if value is None else str(value)).strip() or default
    try:
        return Decimal(raw)
    except (InvalidOperation, ValueError):
        raise HTTPException(
            status_code=400,
            detail=t("PART_FIELD_INVALID", field=field, value=repr(value)),
        )

def _ensure_unique_oem_brand(
    session: Session, oem: str, brand: str, exclude_id: Optional[int] = None
) -> None:
    """(oem, brand) 是库存唯一键，重复建档会让按 OEM 的批量操作再次出现歧义。"""
    stmt = select(AutoPart).where(AutoPart.oem == oem, AutoPart.brand == brand)
    if exclude_id is not None:
        stmt = stmt.where(AutoPart.id != exclude_id)
    if session.exec(stmt).first():
        raise HTTPException(
            status_code=409,
            detail=t("PART_OEM_BRAND_EXISTS", oem=oem, brand=brand),
        )


def _ensure_unique_barcode(
    session: Session, barcode: Optional[str], exclude_id: Optional[int] = None
) -> None:
    """barcode 全局唯一（空值跳过）。空字符串统一按 None 处理。"""
    if not barcode:
        return
    stmt = select(AutoPart).where(AutoPart.barcode == barcode)
    if exclude_id is not None:
        stmt = stmt.where(AutoPart.id != exclude_id)
    if session.exec(stmt).first():
        raise HTTPException(
            status_code=409,
            detail=t("BARCODE_ALREADY_EXISTS", barcode=barcode),
        )


def _save_uploaded_files(files: List[UploadFile]) -> List[str]:
    """安全地保存上传文件，返回访问路径"""
    image_paths = []
    for file in files:
        if not file.filename:
            continue
        ext = os.path.splitext(file.filename)[1].lower()
        if ext not in ALLOWED_EXTENSIONS:
            raise HTTPException(status_code=400, detail=t("PART_FILE_UNSUPPORTED", filename=file.filename))
        
        file_path = os.path.join(UPLOAD_DIR, file.filename)
        with open(file_path, "wb") as buffer:
            shutil.copyfileobj(file.file, buffer)
        image_paths.append(f"/uploads/{file.filename}")
    return image_paths

@router.get("/api/parts", response_model=List[AutoPart])
def get_parts(
    session: Session = Depends(get_session),
    actor: Actor = Depends(RequirePermission("parts:view")) 
):
    return session.exec(select(AutoPart)).all()


def _create_part_impl(payload: PartCreate, image_paths: List[str], actor: Actor, session: Session):
    """create_part 的核心逻辑（multipart 与 JSON 两个端点共享）。"""
    oem = payload.oem
    name = payload.name
    brand = payload.brand
    category = payload.category
    stock = payload.stock
    price = payload.price
    cost_price = payload.cost_price
    taller_price = payload.taller_price
    mayorista_price = payload.mayorista_price
    tax_rate = payload.tax_rate
    cross_references = payload.cross_references
    bin_location = payload.bin_location
    barcode = payload.barcode

    _ensure_unique_oem_brand(session, oem, brand)
    _ensure_unique_barcode(session, barcode.strip() or None)
    
    # 精度处理（非法输入 → 400，而不是未捕获的 InvalidOperation → 500）
    d_price = _to_decimal(price, "price").quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    d_cost_price = _to_decimal(cost_price, "cost_price").quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    d_tax_rate = _to_decimal(tax_rate, "tax_rate")

    new_part = AutoPart(
        oem=oem,
        name=name,
        brand=brand,
        category=category,
        stock=stock,
        price=float(d_price),
        cost_price=float(d_cost_price),
        tax_rate=float(d_tax_rate),
        cross_references=cross_references,
        bin_location=bin_location,
        image_url=json.dumps(image_paths) if image_paths else "",
        # 🌟 补全必填字段的默认值
        min_stock=0,
        max_stock=9999,
        taller_price=float(_to_decimal(taller_price, "taller_price").quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)),
        mayorista_price=float(_to_decimal(mayorista_price, "mayorista_price").quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)),
        barcode=barcode.strip() or None,
        base_unit=payload.base_unit.strip() or "Unidad",
        packaging_unit=payload.packaging_unit.strip() or "Caja",
        packaging_qty=payload.packaging_qty,
    )
    session.add(new_part)
    try:
        session.commit()
    except IntegrityError as e:
        session.rollback()
        error_msg = str(e)
        logger.exception(f"❌ Error al guardar en base de datos: {error_msg}")
        
        if "UNIQUE constraint failed" in error_msg or "uq_autopart_oem_brand" in error_msg:
            raise HTTPException(
                status_code=409,
                detail=t("PART_OEM_BRAND_EXISTS", oem=oem, brand=brand),
            )
        else:
            raise HTTPException(
                status_code=400,
                detail=t("PART_SAVE_FAILED"),
            )

    log_action(
        session=session,
        username=actor.username,
        role=actor.role,
        action="CREATE_PART",
        details=f"Producto agregado: {name} (OEM: {oem}, IVA: {tax_rate}, stock: {stock}, precio: ${price}, costo: ${cost_price})",
    )

    session.refresh(new_part)
    return {"status": "success", "message": "Part created successfully", "id": new_part.id}


@router.post("/api/parts/json")
def create_part_json(
    payload: PartCreate,
    actor: Actor = Depends(RequirePermission("parts:manage")),
    session: Session = Depends(get_session),
):
    """JSON 版。图片走 POST /api/parts/{id}/images 单独上传。"""
    return _create_part_impl(payload, [], actor, session)


def _update_part_impl(part_id: int, payload: PartUpdate, new_image_paths, actor: Actor, session: Session):
    """update_part 的核心逻辑（multipart 与 JSON 两个端点共享）。

    new_image_paths = None  → 不动图片
    new_image_paths = [...]  → 替换为新列表（空列表=清空）
    """
    oem = payload.oem
    name = payload.name
    brand = payload.brand
    category = payload.category
    stock = payload.stock
    price = payload.price
    cost_price = payload.cost_price
    taller_price = payload.taller_price
    mayorista_price = payload.mayorista_price
    tax_rate = payload.tax_rate
    cross_references = payload.cross_references
    bin_location = payload.bin_location
    barcode = payload.barcode

    part = session.get(AutoPart, part_id)
    if not part:
        raise HTTPException(status_code=404, detail=t("PART_NOT_FOUND"))

    if new_image_paths is not None:
        part.image_url = json.dumps(new_image_paths) if new_image_paths else ""

    _ensure_unique_oem_brand(session, oem, brand, exclude_id=part_id)

    d_price = _to_decimal(price, "price").quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    d_tax_rate = _to_decimal(tax_rate, "tax_rate")

    part.oem = oem
    part.name = name
    part.brand = brand
    part.category = category
    part.stock = stock
    part.price = float(d_price)
    # 语义修正：不传 cost_price = 保持原值（之前会覆盖成 0）
    if cost_price not in (None, ""):
        part.cost_price = float(
            _to_decimal(cost_price, "cost_price").quantize(
                Decimal("0.01"), rounding=ROUND_HALF_UP
            )
        )
    # 多级价：Optional 语义 —— 未传/空字符串 = 保持原值；显式传值才更新
    if taller_price not in (None, ""):
        part.taller_price = float(_to_decimal(taller_price, "taller_price").quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))
    if mayorista_price not in (None, ""):
        part.mayorista_price = float(_to_decimal(mayorista_price, "mayorista_price").quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))
    part.tax_rate = float(d_tax_rate)
    if payload.base_unit is not None:
        part.base_unit = payload.base_unit.strip() or "个"
    if payload.packaging_unit is not None:
        part.packaging_unit = payload.packaging_unit.strip() or "箱"
    if payload.packaging_qty is not None:
        part.packaging_qty = payload.packaging_qty
    part.bin_location = bin_location
    part.cross_references = cross_references
    # barcode：None=不改；空串=清空；有值=校验唯一性后更新
    if barcode is not None:
        stripped_barcode = barcode.strip() or None
        _ensure_unique_barcode(session, stripped_barcode, exclude_id=part_id)
        part.barcode = stripped_barcode

    session.add(part)
    try:
        session.commit()
    except IntegrityError as e:
        session.rollback()
        error_msg = str(e)
        logger.exception(f"❌ Error al actualizar en base de datos: {error_msg}")
        
        if "UNIQUE constraint failed" in error_msg or "uq_autopart_oem_brand" in error_msg:
            raise HTTPException(
                status_code=409,
                detail=t("PART_OEM_BRAND_EXISTS", oem=oem, brand=brand),
            )
        else:
            raise HTTPException(
                status_code=400,
                detail=t("PART_UPDATE_FAILED"),
            )

    log_action(
        session=session,
        username=actor.username,
        role=actor.role,
        action="UPDATE_PART",
        details=f"Producto actualizado: {name} (OEM: {oem}, IVA: {tax_rate}, stock: {stock}, precio: ${price}, costo: ${cost_price})",
    )

    return {"status": "success", "message": "Part updated successfully"}


@router.put("/api/parts/{part_id}/json")
def update_part_json(
    part_id: int,
    payload: PartUpdate,
    actor: Actor = Depends(RequirePermission("parts:manage")),
    session: Session = Depends(get_session),
):
    """JSON 版。图片走 POST /api/parts/{id}/images 单独上传。"""
    return _update_part_impl(part_id, payload, None, actor, session)


@router.post("/api/parts/{part_id}/images")
def upload_part_images(
    part_id: int,
    files: List[UploadFile] = File(...),
    actor: Actor = Depends(RequirePermission("parts:manage")),
    session: Session = Depends(get_session),
):
    """给已有商品上传图片（替换旧的图片列表）。"""
    part = session.get(AutoPart, part_id)
    if not part:
        raise HTTPException(status_code=404, detail=t("PART_NOT_FOUND"))
    image_paths = _save_uploaded_files(files)
    if not image_paths:
        raise HTTPException(status_code=400, detail=t("IMAGE_FILES_REQUIRED"))
    part.image_url = json.dumps(image_paths)
    session.add(part)
    session.commit()
    return {"status": "success", "image_url": part.image_url, "count": len(image_paths)}


@router.delete("/api/parts/{part_id}")
def delete_part(
    part_id: int,
    actor: Actor = Depends(RequirePermission("parts:manage")),
    session: Session = Depends(get_session),
):
    part = session.get(AutoPart, part_id)
    if not part:
        raise HTTPException(status_code=404, detail=t("PART_NOT_FOUND"))

    part_name = part.name
    session.delete(part)
    session.commit()

    log_action(
        session=session,
        username=actor.username,
        role=actor.role,
        action="DELETE_PART",
        details=f"Producto eliminado: {part_name} (ID: {part_id})",
    )

    return {"status": "success", "message": "Part deleted"}


@router.get("/api/parts/search")
def search_parts(
    q: str = Query(...), 
    session: Session = Depends(get_session),
    actor: Actor = Depends(RequirePermission("parts:view"))
):
    if not q or not q.strip():
        return []

    pattern = f"%{q.strip()}%"
    stmt = select(AutoPart).where(
        or_(
            AutoPart.name.ilike(pattern),
            AutoPart.oem.ilike(pattern),
            AutoPart.brand.ilike(pattern),
            AutoPart.cross_references.ilike(pattern),
            AutoPart.barcode.ilike(pattern),
        )
    ).limit(50)
    
    return session.exec(stmt).all()


@router.get("/api/procurement/suggestions")
def get_procurement_suggestions(
    brand: Optional[str] = None,
    category: Optional[str] = None,
    threshold: int = 5,
    session: Session = Depends(get_session),
    actor: Actor = Depends(RequirePermission("procurement:view"))
):
    query = select(AutoPart).where(AutoPart.stock <= threshold)
    if brand and brand != "ALL":
        query = query.where(AutoPart.brand == brand)
    if category and category != "ALL":
        query = query.where(AutoPart.category == category)

    parts = session.exec(query).all()
    suggestions = []
    for p in parts:
        suggested_qty = max(10 - p.stock, 5)
        
        # 精度保护
        d_price = Decimal(str(p.price))
        d_cost = d_price * suggested_qty
        
        suggestions.append({
            "id": p.id,
            "oem": p.oem,
            "name": p.name,
            "brand": p.brand,
            "category": p.category,
            "current_stock": p.stock,
            "suggested_qty": suggested_qty,
            "unit_price": float(d_price),
            "cost_price": float(Decimal(str(p.cost_price or 0.0))),
            "estimated_cost": float(d_cost),
        })

    return suggestions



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


@router.post("/api/inventory/batch-movements")
def create_batch_inventory_movement(
    payload: BatchMovementPayload,
    session: Session = Depends(get_session),
    actor: Actor = Depends(RequirePermission("parts:manage")),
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
        select(AutoPart)
        .where(AutoPart.id.in_(part_ids))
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

@router.post("/api/inventory/audit")
def audit_inventory(
    payload: AuditPayload,
    session: Session = Depends(get_session),
    actor: Actor = Depends(RequirePermission("parts:manage")),
):
    """接收前端提交的盘点单，比对系统库存并生成损益流水"""
    changed_count = 0
    batch_no = f"AUDIT-{datetime.now().strftime('%Y%m%d%H%M%S')}"
    operator = actor.username
    audit_logs = []

    for item in payload.items:
        if item.actual_stock < 0:
            raise HTTPException(status_code=400, detail=t("PART_AUDIT_QTY_NEGATIVE", part_id=item.part_id))

        part = session.get(AutoPart, item.part_id)
        if not part:
            continue
            
        diff = item.actual_stock - part.stock
        if diff == 0:
            continue
            
        old_stock = part.stock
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
            timestamp=datetime.now(timezone.utc).replace(tzinfo=None)
        )
        session.add(tx)
        changed_count += 1
        
        audit_logs.append(
            f"Ajuste de inventario (lote:{batch_no}): {part.name}(OEM:{part.oem}) stock anterior:{old_stock} -> real:{item.actual_stock}, motivo:{item.reason or 'No especificado'}"
        )
        
    session.commit()
    
    for log_detail in audit_logs:
        log_action(
            session=session,
            username=actor.username,
            role=actor.role,
            action="UPDATE_STOCK",
            details=log_detail
        )

    return {"status": "success", "message": f"Conteo completado, {changed_count} productos ajustados"}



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
    actor: Actor = Depends(RequirePermission("parts:manage")),
):
    """移动端连续扫码极速入库（不挂供应商应付，按档案成本记账）"""
    if not payload.items:
        raise HTTPException(status_code=400, detail=t("PART_STOCKIN_EMPTY"))

    batch_no = f"MOBILE-IN-{datetime.now().strftime('%Y%m%d%H%M%S')}"
    operator = actor.username
    audit_logs = []
    processed_count = 0

    try:
        for item in payload.items:
            if item.quantity <= 0:
                continue

            part = session.get(AutoPart, item.part_id)
            if not part:
                raise HTTPException(status_code=404, detail=t("PART_STOCKIN_NOT_FOUND", part_id=item.part_id))

            old_stock = part.stock
            
            changed = session.exec(
                update(AutoPart)
                .where(AutoPart.id == part.id)
                .values(stock=AutoPart.stock + item.quantity)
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
@router.get("/api/parts/paginated")
def get_parts_paginated(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    q: Optional[str] = None,
    low_stock: bool = False,
    session: Session = Depends(get_session),
    actor: Actor = Depends(RequirePermission("parts:view")),
):
    """移动端商品列表分页：服务端过滤 + 全局库存聚合，消灭全量拉取。"""
    from sqlalchemy import case as sa_case, func, or_

    base = select(AutoPart)

    if q:
        pattern = f"%{q.strip()}%"
        base = base.where(or_(
            AutoPart.name.ilike(pattern),
            AutoPart.oem.ilike(pattern),
            AutoPart.brand.ilike(pattern),
        ))

    if low_stock:
        base = base.where(AutoPart.stock <= func.greatest(AutoPart.min_stock, 5))

    total = session.exec(select(func.count()).select_from(base.subquery())).one()

    # 全局 stats（不受分页/搜索影响；cost_price 为 0 时回退 price*0.7）
    cost_expr = sa_case(
        (AutoPart.cost_price > 0, AutoPart.cost_price),
        else_=AutoPart.price * 0.7,
    )
    total_skus, total_value, low_stock_count = session.exec(select(
        func.count(AutoPart.id),
        func.coalesce(func.sum(AutoPart.stock * cost_expr), 0.0),
        func.coalesce(func.sum(sa_case(
            (AutoPart.stock <= func.greatest(AutoPart.min_stock, 5), 1),
            else_=0,
        )), 0),
    )).one()

    items = session.exec(
        base.order_by(AutoPart.id.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()

    return {
        "items": items,
        "total": int(total),
        "stats": {
            "total_skus": int(total_skus),
            "total_value": float(total_value),
            "low_stock_count": int(low_stock_count),
        },
    }


class BatchPricePayload(BaseModel):
    category: Optional[str] = None
    brand: Optional[str] = None
    type: str # "percent" or "fixed"
    value: float

@router.post("/api/parts/batch-price")
def update_batch_price(
    payload: BatchPricePayload,
    session: Session = Depends(get_session),
    actor: Actor = Depends(RequirePermission("parts:manage")),
):
    if payload.type not in ("percent", "fixed"):
        raise HTTPException(status_code=400, detail="type must be percent or fixed")
    
    query = select(AutoPart)
    if payload.category and payload.category != "ALL":
        query = query.where(AutoPart.category == payload.category)
    if payload.brand and payload.brand != "ALL":
        query = query.where(AutoPart.brand == payload.brand)
    
    parts = session.exec(query).all()
    if not parts:
        return {"status": "success", "updated": 0}

    for part in parts:
        if payload.type == "percent":
            part.price = max(0, part.price * (1 + payload.value / 100))
        else:
            part.price = max(0, part.price + payload.value)
        session.add(part)
    
    session.commit()
    return {"status": "success", "updated": len(parts)}

# ==========================================
# 新增：分类管理 (Category / Departamento)
# ==========================================
from app.models import Category
from sqlalchemy import func

class CategoryPayload(BaseModel):
    name: str

@router.get("/api/categories")
def get_categories(
    session: Session = Depends(get_session),
    actor: Actor = Depends(RequirePermission("parts:view"))
):
    # 统计每个分类的商品数量
    category_counts = session.exec(
        select(AutoPart.category, func.count(AutoPart.id))
        .group_by(AutoPart.category)
    ).all()
    
    counts_dict = {c[0]: c[1] for c in category_counts if c[0]}
    
    categories = session.exec(select(Category).order_by(Category.name)).all()
    result = []
    
    # 确保 General 始终存在
    has_general = any(c.name == "General" for c in categories)
    if not has_general:
        general = Category(name="General")
        session.add(general)
        session.commit()
        session.refresh(general)
        categories.append(general)
        
    for cat in categories:
        result.append({
            "id": cat.id,
            "name": cat.name,
            "product_count": counts_dict.get(cat.name, 0)
        })
        
    return result

@router.post("/api/categories")
def create_category(
    payload: CategoryPayload,
    session: Session = Depends(get_session),
    actor: Actor = Depends(RequirePermission("parts:manage"))
):
    name = payload.name.strip()
    if not name:
        raise HTTPException(status_code=400, detail="Category name is required")
    existing = session.exec(select(Category).where(Category.name == name)).first()
    if existing:
        raise HTTPException(status_code=400, detail="Category already exists")
    cat = Category(name=name)
    session.add(cat)
    session.commit()
    return {"status": "success", "id": cat.id}

@router.put("/api/categories/{category_id}")
def update_category(
    category_id: int,
    payload: CategoryPayload,
    session: Session = Depends(get_session),
    actor: Actor = Depends(RequirePermission("parts:manage"))
):
    cat = session.get(Category, category_id)
    if not cat:
        raise HTTPException(status_code=404, detail="Category not found")
    new_name = payload.name.strip()
    if not new_name:
        raise HTTPException(status_code=400, detail="Category name is required")
    if new_name == "General":
        raise HTTPException(status_code=400, detail="Cannot rename General category")
        
    old_name = cat.name
    cat.name = new_name
    session.add(cat)
    
    # 级联更新商品表
    if old_name != new_name:
        session.exec(update(AutoPart).where(AutoPart.category == old_name).values(category=new_name))
        
    session.commit()
    return {"status": "success"}

@router.delete("/api/categories/{category_id}")
def delete_category(
    category_id: int,
    session: Session = Depends(get_session),
    actor: Actor = Depends(RequirePermission("parts:manage"))
):
    cat = session.get(Category, category_id)
    if not cat:
        raise HTTPException(status_code=404, detail="Category not found")
    if cat.name == "General":
        raise HTTPException(status_code=400, detail="Cannot delete General category")
        
    # 检查是否有商品
    count = session.exec(select(func.count(AutoPart.id)).where(AutoPart.category == cat.name)).one()
    if count > 0:
        raise HTTPException(status_code=400, detail=f"Cannot delete: {count} products are using this category")
        
    session.delete(cat)
    session.commit()
    return {"status": "success"}

# ==========================================
# 新增：单位管理 (Unit / Unidad)
# ==========================================
from app.models import Unit

class UnitPayload(BaseModel):
    name: str

@router.get("/api/units")
def get_units(
    session: Session = Depends(get_session),
    actor: Actor = Depends(RequirePermission("parts:view"))
):
    units = session.exec(select(Unit).order_by(Unit.name)).all()
    return units

@router.post("/api/units")
def create_unit(
    payload: UnitPayload,
    session: Session = Depends(get_session),
    actor: Actor = Depends(RequirePermission("parts:manage"))
):
    name = payload.name.strip()
    if not name:
        raise HTTPException(status_code=400, detail="Unit name is required")
    existing = session.exec(select(Unit).where(Unit.name == name)).first()
    if existing:
        raise HTTPException(status_code=400, detail="Unit already exists")
    unit = Unit(name=name)
    session.add(unit)
    session.commit()
    return {"status": "success", "id": unit.id}

@router.put("/api/units/{unit_id}")
def update_unit(
    unit_id: int,
    payload: UnitPayload,
    session: Session = Depends(get_session),
    actor: Actor = Depends(RequirePermission("parts:manage"))
):
    unit = session.get(Unit, unit_id)
    if not unit:
        raise HTTPException(status_code=404, detail="Unit not found")
    new_name = payload.name.strip()
    if not new_name:
        raise HTTPException(status_code=400, detail="Unit name is required")
        
    old_name = unit.name
    unit.name = new_name
    session.add(unit)
    
    # 级联更新商品表
    if old_name != new_name:
        session.exec(update(AutoPart).where(AutoPart.base_unit == old_name).values(base_unit=new_name))
        session.exec(update(AutoPart).where(AutoPart.packaging_unit == old_name).values(packaging_unit=new_name))
        
    session.commit()
    return {"status": "success"}

@router.delete("/api/units/{unit_id}")
def delete_unit(
    unit_id: int,
    session: Session = Depends(get_session),
    actor: Actor = Depends(RequirePermission("parts:manage"))
):
    unit = session.get(Unit, unit_id)
    if not unit:
        raise HTTPException(status_code=404, detail="Unit not found")
        
    # 检查是否有商品使用
    count_base = session.exec(select(func.count(AutoPart.id)).where(AutoPart.base_unit == unit.name)).one()
    count_pack = session.exec(select(func.count(AutoPart.id)).where(AutoPart.packaging_unit == unit.name)).one()
    if count_base > 0 or count_pack > 0:
        raise HTTPException(status_code=400, detail="Cannot delete: Units are in use by products")
        
    session.delete(unit)
    session.commit()
    return {"status": "success"}
