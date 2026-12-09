"""配件主数据：列表 / 新增 / 删除 / 模糊搜索 / 补货建议。"""

from zoneinfo import ZoneInfo

import logging
logger = logging.getLogger(__name__)

import json
import math
import os
import re
import shutil
import io
from typing import List, Optional
from uuid import uuid4
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile
from app.i18n import t
from sqlalchemy import and_, or_, func
from sqlalchemy.exc import IntegrityError
from sqlmodel import Session, select, update

from app.config import UPLOAD_DIR
from app.database import get_session
from app.services.search import search_clauses
from app.deps import Actor, get_current_actor, RequirePermission
from app.models import Product, InventoryTransaction, OrderItem, PriceAdjustmentLog
from app.services.audit import log_action
from app.services.code_normalize import normalize_brand, normalize_product_code
from app.services.idempotency import (
    commit_idempotent,
    operation_key,
    replay_or_conflict,
)
from app.services.initial_stock import correct_initial_stock, get_initial_stock_info
from app.services.data_visibility import (
    can_read_cost,
    serialize_product,
    serialize_products,
    serialize_procurement_suggestions,
)
from app.services.search import search_products
from app.schemas import PartCreate, PartUpdate

from pydantic import BaseModel, Field, ValidationError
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


def _log_low_margin(
    session: Session,
    actor: Actor,
    *,
    oem: str,
    name: str,
    price: float,
    cost: float,
) -> None:
    """零售价低于成本时留专项审计；不阻止保存，前端负责二次确认。"""
    if cost <= 0 or price >= cost:
        return
    margin_pct = (price - cost) / cost * 100
    if can_read_cost(actor):
        details = (
            f"Precio regular bajo costo: {name} ({oem}) "
            f"precio: ${price:.2f}, costo: ${cost:.2f}, margen: {margin_pct:.2f}%"
        )
    else:
        details = f"Precio regular bajo costo: {name} ({oem})"
    log_action(
        session=session,
        username=actor.username,
        role=actor.role,
        action="LOW_MARGIN_PRICE",
        details=details,
    )


def _normalize_tax_rate(value: Decimal, source_label: str = "tax_rate") -> Decimal:
    """税率入口硬边界（审计批次1 F4 + 4.12 #17 用户拍板）：
    严格只收 0–1 小数；>1（含百分号记法 16）直接 400，不做静默换算。

    服务端结账按小数税率做除法（line/(1+rate)），一旦落库成 16 而不是 0.16，
    IVA 会被放大 16 倍。
    """
    if not value.is_finite() or value < 0 or value > 1:
        raise HTTPException(
            status_code=400,
            detail=t("PART_FIELD_INVALID", field=source_label, value=repr(str(value))),
        )
    return value.quantize(Decimal("0.0001"), rounding=ROUND_HALF_UP)


def _ensure_unique_oem_brand(
    session: Session, oem: str, brand: str, exclude_id: Optional[int] = None
) -> None:
    """(oem, brand) 是库存唯一键；比较大小写不敏感，避免 abc/ABC 双档。"""
    stmt = select(Product).where(
        func.upper(func.trim(Product.oem)) == oem,
        func.upper(func.trim(Product.brand)) == brand,
    )
    if exclude_id is not None:
        stmt = stmt.where(Product.id != exclude_id)
    if session.exec(stmt).first():
        raise HTTPException(
            status_code=409,
            detail=t("PART_OEM_BRAND_EXISTS", oem=oem, brand=brand),
        )


def _normalize_internal_code(value: Optional[str]) -> Optional[str]:
    """内部编码可空；非空时统一大写并去掉首尾空格。"""
    normalized = normalize_product_code(value)
    return normalized or None


def _ensure_unique_internal_code(
    session: Session, code: Optional[str], exclude_id: Optional[int] = None
) -> None:
    """内部编码全公司唯一；空值允许多条（NULL 不参与唯一）。"""
    if not code:
        return
    stmt = select(Product).where(
        func.upper(func.trim(Product.internal_code)) == code
    )
    if exclude_id is not None:
        stmt = stmt.where(Product.id != exclude_id)
    if session.exec(stmt).first():
        raise HTTPException(
            status_code=409,
            detail=t("PART_INTERNAL_CODE_EXISTS", code=code),
        )


MAX_IMAGE_BYTES = 8 * 1024 * 1024  # 单张上限 8MB（前端已压缩，这里兜底）
MAX_IMAGES_PER_PART = 5


def _parse_keep_paths(raw: Optional[str]) -> List[str]:
    """解析编辑商品时保留的旧图路径；只接受 /uploads/ 下的文件。"""
    if not raw:
        return []
    try:
        parsed = json.loads(raw)
    except (TypeError, json.JSONDecodeError):
        raise HTTPException(status_code=400, detail="keep_paths inválido")
    if not isinstance(parsed, list):
        raise HTTPException(status_code=400, detail="keep_paths inválido")
    return [str(p) for p in parsed if str(p).startswith("/uploads/")]


def _parse_stored_images(raw: Optional[str]) -> List[str]:
    """读取商品当前的 image_url，兼容旧版单路径字符串。"""
    if not raw:
        return []
    try:
        parsed = json.loads(raw)
        if isinstance(parsed, list):
            return [str(p) for p in parsed if str(p).startswith("/uploads/")]
    except (TypeError, json.JSONDecodeError):
        pass
    return [raw] if str(raw).startswith("/uploads/") else []



def _remove_uploaded_files(paths: List[str]) -> None:
    """删除本次上传落盘的文件；只接受 /uploads/ 下的 basename。"""
    for path in paths:
        if not path.startswith("/uploads/"):
            continue
        file_path = os.path.join(UPLOAD_DIR, os.path.basename(path))
        try:
            if os.path.isfile(file_path):
                os.remove(file_path)
        except OSError:
            logger.warning("No se pudo borrar la imagen temporal: %s", file_path)


def _save_uploaded_files(files: List[UploadFile]) -> List[str]:
    """安全地保存上传文件，返回访问路径。

    - 扩展名白名单
    - 单张大小上限
    - 落盘文件名用 uuid（不使用客户端文件名，避免路径穿越/覆盖）
    - 任意一张失败时，清理本次已经落盘的文件，避免留下孤儿图片
    """
    image_paths = []
    try:
        for file in files:
            if not file.filename:
                continue
            ext = os.path.splitext(file.filename)[1].lower()
            if ext not in ALLOWED_EXTENSIONS:
                raise HTTPException(status_code=400, detail=t("PART_FILE_UNSUPPORTED", filename=file.filename))

            stored_name = f"{uuid4().hex}{ext}"
            file_path = os.path.join(UPLOAD_DIR, stored_name)
            size = 0
            try:
                with open(file_path, "wb") as buffer:
                    while chunk := file.file.read(1024 * 1024):
                        size += len(chunk)
                        if size > MAX_IMAGE_BYTES:
                            raise HTTPException(status_code=400, detail="La imagen supera 8MB")
                        buffer.write(chunk)
            except Exception:
                if os.path.isfile(file_path):
                    os.remove(file_path)
                raise
            image_paths.append(f"/uploads/{stored_name}")
    except Exception:
        _remove_uploaded_files(image_paths)
        raise
    return image_paths

@router.get("/api/parts", response_model=None)
def get_parts(
    session: Session = Depends(get_session),
    actor: Actor = Depends(RequirePermission("parts:view")) 
):
    # POS 与商品管理列表只展示未归档商品
    products = session.exec(select(Product).where(Product.is_active == True)).all()
    return serialize_products(products, actor)


@router.get("/api/parts/units")
def get_product_units(
    session: Session = Depends(get_session),
    actor: Actor = Depends(RequirePermission("parts:view")),
):
    """返回 FMCG 多包装单位（按商品分组的前端合并用）。

    没有安装/启用 FMCG 表时返回空数组，POS 仍可回退到
    Product.base_unit / packaging_unit。
    """
    try:
        from app.plugins.fmcg.models import ProductUnit

        units = session.exec(
            select(ProductUnit).order_by(
                ProductUnit.product_id,
                ProductUnit.is_base.desc(),
                ProductUnit.qty_per_base,
            )
        ).all()
        return [
            {
                "product_id": unit.product_id,
                "code": unit.code,
                "name": unit.name,
                "is_base": unit.is_base,
                "qty_per_base": float(unit.qty_per_base),
            }
            for unit in units
        ]
    except Exception as exc:
        logger.warning("No se pudieron leer las unidades FMCG: %s", exc)
        return []


def _create_part_impl(
    payload: PartCreate,
    image_paths: List[str],
    actor: Actor,
    session: Session,
    *,
    commit: bool = True,
):
    """create_part 的核心逻辑（multipart 与 JSON 两个端点共享）。

    commit=False 时只 flush，不提交；供“商品 + 图片同一事务”端点使用。
    """
    oem = normalize_product_code(payload.oem)
    internal_code = _normalize_internal_code(payload.internal_code)
    name = payload.name
    brand = normalize_brand(payload.brand)
    category = payload.category
    stock = payload.stock
    price = payload.price
    cost_price = payload.cost_price
    taller_price = payload.taller_price
    mayorista_price = payload.mayorista_price
    mayor3_price = payload.mayor3_price
    tax_rate = payload.tax_rate
    cross_references = payload.cross_references
    bin_location = payload.bin_location
    min_stock = payload.min_stock
    max_stock = payload.max_stock

    if max_stock < min_stock:
        raise HTTPException(status_code=400, detail=t("PART_STOCK_RANGE_INVALID"))

    _ensure_unique_oem_brand(session, oem, brand)
    _ensure_unique_internal_code(session, internal_code)

    if stock is not None and stock < 0:
        raise HTTPException(status_code=400, detail="stock no puede ser negativo")
    
    # 精度处理（非法输入 → 400，而不是未捕获的 InvalidOperation → 500）
    d_price = _to_decimal(price, "price").quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    # 商品主数据纪律：零售价是必填价，0 元商品不能进主档。
    # POS 结账也有 0 价拦截，但只在开单时才发现会把脏数据留在商品库。
    if d_price <= 0:
        raise HTTPException(status_code=400, detail=t("ITEM_PRICE_POSITIVE", oem=oem))
    d_cost_price = _to_decimal(cost_price, "cost_price").quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    d_tax_rate = _normalize_tax_rate(_to_decimal(tax_rate, "tax_rate"))

    new_part = Product(
        oem=oem,
        internal_code=internal_code,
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
        min_stock=min_stock,
        max_stock=max_stock,
        taller_price=float(_to_decimal(taller_price, "taller_price").quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)),
        mayorista_price=float(_to_decimal(mayorista_price, "mayorista_price").quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)),
        mayor3_price=float(_to_decimal(mayor3_price, "mayor3_price").quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)),
        base_unit=payload.base_unit.strip() or "Unidad",
        packaging_unit=payload.packaging_unit.strip() or "Unidad",
        packaging_qty=payload.packaging_qty,
    )
    session.add(new_part)
    try:
        session.flush()  # 先拿到 part.id，供库存流水关联

        # 建档时填写的初始数量 = 一次「入库」流水，保证数量与 kardex 同源
        if stock and stock > 0:
            session.add(
                InventoryTransaction(
                    part_id=new_part.id,
                    part_oem=new_part.oem,
                    part_name=new_part.name,
                    type="IN",
                    quantity=stock,
                    balance_after=stock,
                    unit_price=float(d_cost_price),
                    total_amount=float(d_cost_price) * stock,
                    customer_or_supplier="Carga inicial",
                    operator=actor.username,
                    batch_no=f"INIT-{new_part.id:06d}",
                    reason="Carga inicial",
                )
            )
        log_action(
            session=session,
            username=actor.username,
            role=actor.role,
            action="CREATE_PART",
            details=f"Producto agregado: {name} (Código: {oem}, Código interno: {internal_code or '—'}, IVA: {tax_rate}, stock: {stock}, precio: ${price}, costo: ${cost_price})",
        )
        _log_low_margin(
            session,
            actor,
            oem=oem,
            name=name,
            price=float(d_price),
            cost=float(d_cost_price),
        )
        if commit:
            session.commit()
        else:
            session.flush()
    except IntegrityError as e:
        session.rollback()
        error_msg = str(e)
        logger.exception(f"❌ Error al guardar en base de datos: {error_msg}")
        
        if "ix_products_internal_code" in error_msg or "internal_code" in error_msg:
            raise HTTPException(
                status_code=409,
                detail=t("PART_INTERNAL_CODE_EXISTS", code=internal_code or ""),
            )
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

    session.refresh(new_part)
    return {
        "status": "success",
        "message": "Part created successfully",
        "id": new_part.id,
        "image_url": json.dumps(image_paths) if image_paths else "",
    }


@router.post("/api/parts/json")
def create_part_json(
    payload: PartCreate,
    actor: Actor = Depends(RequirePermission("parts:manage")),
    session: Session = Depends(get_session),
):
    """JSON 版。图片走 POST /api/parts/{id}/images 单独上传。"""
    return _create_part_impl(payload, [], actor, session)


@router.post("/api/parts/with-images")
def create_part_with_images(
    payload: str = Form(...),
    files: List[UploadFile] = File(default=[]),
    actor: Actor = Depends(RequirePermission("parts:manage")),
    session: Session = Depends(get_session),
):
    """商品字段 + 图片一次提交；任意一步失败都不留下商品或图片。"""
    try:
        data = PartCreate.model_validate_json(payload)
    except ValidationError as exc:
        raise HTTPException(status_code=422, detail=exc.errors())

    active_files = [file for file in files if file.filename]
    if len(active_files) > MAX_IMAGES_PER_PART:
        raise HTTPException(
            status_code=400,
            detail=f"Un producto admite como máximo {MAX_IMAGES_PER_PART} imágenes",
        )

    image_paths: List[str] = []
    try:
        image_paths = _save_uploaded_files(active_files)
        result = _create_part_impl(data, image_paths, actor, session, commit=False)
        session.commit()
        return result
    except Exception:
        session.rollback()
        _remove_uploaded_files(image_paths)
        raise



def _update_part_impl(
    part_id: int,
    payload: PartUpdate,
    new_image_paths,
    actor: Actor,
    session: Session,
    *,
    commit: bool = True,
):
    """update_part 的核心逻辑（multipart 与 JSON 两个端点共享）。

    new_image_paths = None  → 不动图片
    new_image_paths = [...]  → 替换为新列表（空列表=清空）
    commit=False 时只 flush，不提交；供“商品 + 图片同一事务”端点使用。
    """
    oem = normalize_product_code(payload.oem)
    internal_code = _normalize_internal_code(payload.internal_code)
    name = payload.name
    brand = normalize_brand(payload.brand)
    category = payload.category
    stock = payload.stock
    price = payload.price
    cost_price = payload.cost_price
    taller_price = payload.taller_price
    mayorista_price = payload.mayorista_price
    mayor3_price = payload.mayor3_price
    tax_rate = payload.tax_rate
    cross_references = payload.cross_references
    bin_location = payload.bin_location

    part = session.get(Product, part_id)
    if not part:
        raise HTTPException(status_code=404, detail=t("PART_NOT_FOUND"))
    if not part.is_active:
        raise HTTPException(
            status_code=409,
            detail={"code": "PART_ARCHIVED", "message": t("PART_ARCHIVED", oem=part.oem)},
        )
    old_stock = part.stock

    new_min = payload.min_stock if payload.min_stock is not None else part.min_stock
    new_max = payload.max_stock if payload.max_stock is not None else part.max_stock
    if new_max < new_min:
        raise HTTPException(status_code=400, detail=t("PART_STOCK_RANGE_INVALID"))
    if payload.min_stock is not None:
        part.min_stock = payload.min_stock
    if payload.max_stock is not None:
        part.max_stock = payload.max_stock

    if new_image_paths is not None:
        part.image_url = json.dumps(new_image_paths) if new_image_paths else ""

    _ensure_unique_oem_brand(session, oem, brand, exclude_id=part_id)
    _ensure_unique_internal_code(session, internal_code, exclude_id=part_id)

    d_price = _to_decimal(price, "price").quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    if d_price <= 0:
        raise HTTPException(status_code=400, detail=t("ITEM_PRICE_POSITIVE", oem=oem))
    d_tax_rate = _normalize_tax_rate(_to_decimal(tax_rate, "tax_rate"))

    part.oem = oem
    if payload.internal_code is not None:
        part.internal_code = internal_code
    part.name = name
    part.brand = brand
    part.category = category
    part.price = float(d_price)
    # 语义修正：不传 cost_price = 保持原值（之前会覆盖成 0）
    # 字段级权限：没有 data:cost_view 时忽略入参，绝不能写 0。
    if cost_price not in (None, "") and can_read_cost(actor):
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
    if mayor3_price not in (None, ""):
        part.mayor3_price = float(_to_decimal(mayor3_price, "mayor3_price").quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))
    part.tax_rate = float(d_tax_rate)
    if payload.base_unit is not None:
        part.base_unit = payload.base_unit.strip() or "Unidad"
    if payload.packaging_unit is not None:
        part.packaging_unit = payload.packaging_unit.strip() or "Unidad"
    if payload.packaging_qty is not None:
        part.packaging_qty = payload.packaging_qty
    part.bin_location = bin_location
    part.cross_references = cross_references

    expected_stock = payload.expected_stock
    if expected_stock is not None:
        # CAS 语义（审计批次2 G1）：表单加载时看到的库存必须与库内一致，
        # 否则说明保存期间发生了销售/收货/盘点，绝对覆盖会冲掉这些变动。
        # 审计批次4.12 #5：目标库存非负硬校验（schema 已拦，这里再兜底）。
        if stock < 0:
            session.rollback()
            raise HTTPException(status_code=400, detail="stock no puede ser negativo")
        stock_updated = session.exec(
            update(Product)
            .where(Product.id == part_id, Product.stock == expected_stock)
            .values(stock=stock)
        )
        if stock_updated.rowcount != 1:
            session.rollback()
            raise HTTPException(
                status_code=409,
                detail=(
                    "El stock cambió mientras editaba el producto. "
                    "Recargue el formulario e intente de nuevo."
                ),
            )
    else:
        # 兼容旧客户端：保持差值语义（expected_stock 未提供时）。
        stock_delta = stock - old_stock
        stock_updated = session.exec(
            update(Product)
            .where(
                Product.id == part_id,
                Product.stock + stock_delta >= 0,
            )
            .values(stock=Product.stock + stock_delta)
        )
        if stock_updated.rowcount != 1:
            session.rollback()
            raise HTTPException(status_code=400, detail=t("TX_STOCK_INSUFFICIENT"))
    session.refresh(part)
    updated_stock = part.stock
    stock_change = updated_stock - old_stock
    if stock_change != 0:
        # 硬不变量 3：任何库存变动都必须留下 InventoryTransaction，
        # 否则 kardex 与库存脱钩（审计批次2 G1 的另一半）。
        session.add(
            InventoryTransaction(
                part_id=part.id,
                part_oem=part.oem,
                part_name=part.name,
                type="IN" if stock_change > 0 else "OUT",
                quantity=abs(stock_change),
                balance_after=updated_stock,
                unit_price=part.cost_price or 0.0,
                total_amount=abs(stock_change) * (part.cost_price or 0.0),
                customer_or_supplier=f"Edición de producto|{actor.username}",
                operator=actor.username,
                reason="Ajuste por edición de producto",
            )
        )

    session.add(part)
    try:
        log_action(
            session=session,
            username=actor.username,
            role=actor.role,
            action="UPDATE_PART",
            details=f"Producto actualizado: {name} (Código: {oem}, Código interno: {part.internal_code or '—'}, IVA: {tax_rate}, stock: {updated_stock}, precio: ${price}, costo: {cost_price if can_read_cost(actor) else 'oculto'})",
        )
        _log_low_margin(
            session,
            actor,
            oem=oem,
            name=name,
            price=float(d_price),
            cost=float(part.cost_price or 0),
        )
        if commit:
            session.commit()
        else:
            session.flush()
    except IntegrityError as e:
        session.rollback()
        error_msg = str(e)
        logger.exception(f"❌ Error al actualizar en base de datos: {error_msg}")
        
        if "ix_products_internal_code" in error_msg or "internal_code" in error_msg:
            raise HTTPException(
                status_code=409,
                detail=t("PART_INTERNAL_CODE_EXISTS", code=internal_code or ""),
            )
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


@router.put("/api/parts/{part_id}/with-images")
def update_part_with_images(
    part_id: int,
    payload: str = Form(...),
    files: List[UploadFile] = File(default=[]),
    keep_paths: Optional[str] = Form(default=None),
    actor: Actor = Depends(RequirePermission("parts:manage")),
    session: Session = Depends(get_session),
):
    """商品字段 + 图片（保留/新增）一次提交；失败则整单回滚。"""
    try:
        data = PartUpdate.model_validate_json(payload)
    except ValidationError as exc:
        raise HTTPException(status_code=422, detail=exc.errors())

    part = session.get(Product, part_id)
    if not part:
        raise HTTPException(status_code=404, detail=t("PART_NOT_FOUND"))

    active_files = [file for file in files if file.filename]
    if keep_paths is None:
        kept = _parse_stored_images(part.image_url)
    else:
        kept = _parse_keep_paths(keep_paths)
    if len(kept) + len(active_files) > MAX_IMAGES_PER_PART:
        raise HTTPException(
            status_code=400,
            detail=f"Un producto admite como máximo {MAX_IMAGES_PER_PART} imágenes",
        )

    new_paths: List[str] = []
    try:
        new_paths = _save_uploaded_files(active_files)
        final_paths = kept + new_paths
        result = _update_part_impl(
            part_id, data, final_paths, actor, session, commit=False
        )
        session.commit()
        return {**result, "image_url": json.dumps(final_paths) if final_paths else ""}
    except Exception:
        session.rollback()
        _remove_uploaded_files(new_paths)
        raise



@router.post("/api/parts/{part_id}/images")
def upload_part_images(
    part_id: int,
    files: List[UploadFile] = File(default=[]),
    keep_paths: Optional[str] = Form(default=None),
    actor: Actor = Depends(RequirePermission("parts:manage")),
    session: Session = Depends(get_session),
):
    """更新商品图片列表。

    语义：最终图片 = keep_paths（保留下来的旧图） + 本次上传的新图。
    - 只加图：keep_paths 传全部旧图
    - 删图：keep_paths 传剩下的旧图，files 可空
    - 全删：keep_paths 传 "[]"，files 空
    """
    part = session.get(Product, part_id)
    if not part:
        raise HTTPException(status_code=404, detail=t("PART_NOT_FOUND"))

    kept: List[str] = []
    if keep_paths:
        try:
            parsed = json.loads(keep_paths)
            if isinstance(parsed, list):
                kept = [str(p) for p in parsed if str(p).startswith("/uploads/")]
        except json.JSONDecodeError:
            raise HTTPException(status_code=400, detail="keep_paths inválido")

    new_paths = _save_uploaded_files(files) if files else []
    final_paths = kept + new_paths
    if len(final_paths) > MAX_IMAGES_PER_PART:
        raise HTTPException(
            status_code=400,
            detail=f"Un producto admite como máximo {MAX_IMAGES_PER_PART} imágenes",
        )
    part.image_url = json.dumps(final_paths) if final_paths else ""
    session.add(part)
    session.commit()
    return {"status": "success", "image_url": part.image_url, "count": len(final_paths)}


@router.delete("/api/parts/{part_id}")
def delete_part(
    part_id: int,
    actor: Actor = Depends(RequirePermission("parts:manage")),
    session: Session = Depends(get_session),
):
    part = session.get(Product, part_id)
    if not part:
        raise HTTPException(status_code=404, detail=t("PART_NOT_FOUND"))

    # 账目纪律：有库存的商品不能直接删/归档，库存必须先通过出库/盘点调整归零，
    # 否则货还在仓库、账上却凭空消失，事后无法对账。
    stock_on_hand = float(part.stock or 0)
    if stock_on_hand > 0:
        raise HTTPException(
            status_code=400,
            detail=(
                f"No se puede eliminar «{part.name}»: tiene stock ({stock_on_hand:g}). "
                "Ajuste el inventario a 0 (salida o conteo) antes de eliminarlo."
            ),
        )

    part_name = part.name
    # 有库存流水或销售明细的商品不能物理删除，否则破坏历史账/外键
    has_inventory_history = session.exec(
        select(InventoryTransaction.id)
        .where(InventoryTransaction.part_id == part_id)
        .limit(1)
    ).first()
    has_order_history = session.exec(
        select(OrderItem.id).where(OrderItem.part_id == part_id).limit(1)
    ).first()

    if has_inventory_history or has_order_history:
        part.is_active = False
        session.add(part)
        log_action(
            session=session,
            username=actor.username,
            role=actor.role,
            action="ARCHIVE_PART",
            details=f"Producto archivado por historial: {part_name} (ID: {part_id})",
        )
        session.commit()
        return {
            "status": "archived",
            "message": "商品已有历史记录，已归档隐藏",
        }

    try:
        session.delete(part)
        log_action(
            session=session,
            username=actor.username,
            role=actor.role,
            action="DELETE_PART",
            details=f"Producto eliminado: {part_name} (ID: {part_id})",
        )
        session.commit()
    except IntegrityError:
        # 兜底：仍有未列出的外键引用时，退回归档，避免 500
        session.rollback()
        part = session.get(Product, part_id)
        if not part:
            raise HTTPException(status_code=404, detail=t("PART_NOT_FOUND"))
        part.is_active = False
        session.add(part)
        log_action(
            session=session,
            username=actor.username,
            role=actor.role,
            action="ARCHIVE_PART",
            details=f"Producto archivado por FK: {part_name} (ID: {part_id})",
        )
        session.commit()
        return {
            "status": "archived",
            "message": "商品已有历史记录，已归档隐藏",
        }

    return {"status": "deleted", "message": "商品已彻底删除"}


class InitialStockCorrectionPayload(BaseModel):
    new_quantity: int = Field(ge=0, le=10_000_000)
    reason: str = Field(min_length=1, max_length=200)
    request_id: Optional[str] = Field(default=None, max_length=64)


@router.get("/api/parts/{part_id}/initial-stock")
def get_part_initial_stock(
    part_id: int,
    session: Session = Depends(get_session),
    actor: Actor = Depends(RequirePermission("parts:view")),
):
    """商品详情用：返回建档期初和当前库存，不暴露修改入口权限。"""
    part = session.get(Product, part_id)
    if part is None:
        raise HTTPException(status_code=404, detail=t("PART_NOT_FOUND"))
    return get_initial_stock_info(session, part)


@router.post("/api/parts/{part_id}/initial-stock/correction")
def correct_part_initial_stock(
    part_id: int,
    payload: InitialStockCorrectionPayload,
    session: Session = Depends(get_session),
    actor: Actor = Depends(RequirePermission("parts:stock_adjust")),
):
    """独立期初修正单：原始 INIT 流水不动，账本只记净差额。"""
    idem_key = operation_key("initial_stock_correction", payload.request_id)
    replayed = replay_or_conflict(
        session, idem_key, "initial_stock_correction", payload
    )
    if replayed is not None:
        return replayed

    part = session.get(Product, part_id)
    if part is None:
        raise HTTPException(status_code=404, detail=t("PART_NOT_FOUND"))

    try:
        result = correct_initial_stock(
            session,
            part=part,
            new_quantity=payload.new_quantity,
            reason=payload.reason,
            actor=actor,
        )
        result, replayed = commit_idempotent(
            session, idem_key, "initial_stock_correction", payload, result
        )
        if replayed:
            return result
        return result
    except HTTPException:
        session.rollback()
        raise
    except Exception:
        session.rollback()
        logger.exception("Initial stock correction failed; transaction rolled back")
        raise


@router.get("/api/parts/archived")
def get_archived_parts(
    session: Session = Depends(get_session),
    actor: Actor = Depends(RequirePermission("parts:view")),
):
    """主数据「已归档」视图：默认列表不混入归档商品，管理员可单独查看。"""
    products = session.exec(
        select(Product)
        .where(Product.is_active == False)  # noqa: E712
        .order_by(Product.id.desc())
    ).all()
    return serialize_products(products, actor)


@router.post("/api/parts/{part_id}/restore")
def restore_part(
    part_id: int,
    session: Session = Depends(get_session),
    actor: Actor = Depends(RequirePermission("parts:manage")),
):
    """把归档商品恢复到有效列表；历史流水和库存原样保留。"""
    part = session.get(Product, part_id)
    if part is None:
        raise HTTPException(status_code=404, detail="Producto no encontrado")
    if part.is_active:
        return {"status": "active", "message": "El producto ya está activo"}

    part.is_active = True
    session.add(part)
    log_action(
        session,
        actor.username,
        actor.role,
        "PART_RESTORED",
        f"Producto restaurado: {part.name} (ID: {part_id})",
        before={"is_active": False},
        after={"is_active": True},
    )
    session.commit()
    return {"status": "restored", "message": "Producto restaurado"}


@router.get("/api/parts/search")
def search_parts(
    q: str = Query(...), 
    session: Session = Depends(get_session),
    actor: Actor = Depends(RequirePermission("parts:view"))
):
    if not q or not q.strip():
        return []

    return serialize_products(search_products(session, q, limit=50), actor)


@router.get("/api/procurement/suggestions")
def get_procurement_suggestions(
    brand: Optional[str] = None,
    category: Optional[str] = None,
    threshold: int = 5,
    session: Session = Depends(get_session),
    actor: Actor = Depends(RequirePermission("procurement:view"))
):
    # 如果显式传入了 threshold，则使用；否则默认使用商品自身的安全库存 min_stock
    # 这里为了兼容性，依然保留 query 级过滤，但真正的判断在下面
    query = select(Product).where(Product.is_active == True)
    if brand and brand != "ALL":
        query = query.where(Product.brand == brand)
    if category and category != "ALL":
        query = query.where(Product.category == category)

    parts = session.exec(query).all()
    suggestions = []
    
    for p in parts:
        # 1. 判断是否需要补货：优先读取 min_stock，如果没有设置则用 threshold 兜底
        safe_stock = p.min_stock if p.min_stock > 0 else threshold
        if p.stock > safe_stock:
            continue

        # 2. 计算建议补货量
        # 如果 max_stock >= 9999（系统默认值），或者小于当前库存，视为未设置
        if p.max_stock and 0 < p.max_stock < 9999 and p.max_stock > p.stock:
            target_stock = p.max_stock
        else:
            # 保底逻辑：补到安全库存的2倍，或者至少补20个
            target_stock = max(safe_stock * 2, p.stock + 20)
            
        suggested_qty = target_stock - p.stock
        if suggested_qty <= 0:
            suggested_qty = 20

        # 3. 精度保护：必须用成本价 (cost_price) 计算预估金额，绝不能用售价 (price)
        d_cost_price = Decimal(str(p.cost_price or 0.0))
        d_est_cost = d_cost_price * suggested_qty

        suggestions.append({
            "id": p.id,
            "oem": p.oem,
            "name": p.name,
            "brand": p.brand,
            "category": p.category,
            "current_stock": p.stock,
            "suggested_qty": suggested_qty,
            "unit_price": float(Decimal(str(p.price))),
            "cost_price": float(d_cost_price),
            "estimated_cost": float(d_est_cost),
        })

    # 按当前库存从低到高排序，最缺的排最前面
    suggestions.sort(key=lambda x: x["current_stock"])

    return serialize_procurement_suggestions(suggestions, actor)



class BatchPricePayload(BaseModel):
    custom_prices: Optional[dict[str, float]] = None
    part_ids: Optional[List[int]] = None
    category: Optional[str] = None
    brand: Optional[str] = None
    search: Optional[str] = None
    type: Optional[str] = None # 已改为可选
    value: Optional[float] = 0.0 # 已改为可选

@router.post("/api/parts/batch-price")
def update_batch_price(
    payload: BatchPricePayload,
    session: Session = Depends(get_session),
    actor: Actor = Depends(RequirePermission("parts:manage")),
):

    # 防呆校验：如果没有传 custom_prices，且没有传调价类型/数值，直接拦截
    if not payload.custom_prices and (not payload.type or payload.value == 0):
        raise HTTPException(status_code=400, detail="Faltan parámetros: debe enviar custom_prices o un ajuste de type/value")
    if not payload.custom_prices and payload.type not in ("percent", "fixed"):
        raise HTTPException(status_code=400, detail="type must be percent or fixed")
    
    query = select(Product)
    if payload.part_ids:
        query = query.where(Product.id.in_(payload.part_ids))
    elif payload.category and payload.category != "ALL":
        query = query.where(Product.category == payload.category)
    if payload.brand and payload.brand != "ALL":
        query = query.where(Product.brand == payload.brand)
    if payload.search:
        clauses = search_clauses(Product, payload.search)
        if clauses:
            query = query.where(and_(*clauses))
    
    parts = session.exec(query).all()
    if not parts:
        return {"status": "success", "updated": 0}

    details_arr = []
    custom_prices = payload.custom_prices or {}
    for part in parts:
        old_price = part.price  # 必须在修改前保存老价格

        if custom_prices:
            # 选择调价：JSON key 是字符串，按商品 id 精确匹配，不能把所有商品都算进来。
            raw_price = custom_prices.get(str(part.id))
            if raw_price is None:
                continue
            new_price = round(max(0.0, float(raw_price)), 2)
        elif payload.type == "percent":
            new_price = round(max(0.0, part.price * (1 + (payload.value or 0) / 100)), 2)
        else:
            new_price = round(max(0.0, part.price + (payload.value or 0)), 2)

        if abs(new_price - old_price) < 0.000001:
            continue

        part.price = new_price
        session.add(part)
        details_arr.append({
            "oem": part.oem,
            "name": part.name,
            "old_price": old_price,
            "new_price": part.price
        })

    if not details_arr:
        return {"status": "success", "updated": 0}
    
    # 记录专门的价格调整日志
    log = PriceAdjustmentLog(
        operator=actor.username,
        adjustment_type=payload.type,
        adjustment_value=payload.value,
        affected_count=len(details_arr),
        filter_summary=f"Cat: {payload.category or 'ALL'} | Brand: {payload.brand or 'ALL'} | Search: {payload.search or 'None'}",
        details=json.dumps(details_arr)
    )
    session.add(log)
    log_action(
        session=session,
        username=actor.username,
        role=actor.role,
        action="BATCH_PRICE_UPDATE",
        details=f"Ajuste masivo de precios: {len(details_arr)} productos actualizados (Tipo: {payload.type}, Valor: {payload.value})"
    )
    session.commit()

    return {"status": "success", "updated": len(details_arr)}

# ==========================================
# 新增：分类管理 (Category / Departamento)
# ==========================================
from app.models import Category
class CategoryPayload(BaseModel):
    name: str

@router.get("/api/parts/price-history")
def get_price_history(
    limit: int = 50,
    session: Session = Depends(get_session),
    actor: Actor = Depends(RequirePermission("parts:view"))
):
    query = select(PriceAdjustmentLog).order_by(PriceAdjustmentLog.id.desc()).limit(limit)
    logs = session.exec(query).all()
    return logs
