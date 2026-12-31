"""商品 CRUD 与图片：新增/更新（JSON 与 multipart 双入口）、图片上传、删除。

价格红线、税率归一、编码+品牌唯一性都在这里；纯校验与落库共用同一实现，
两个入口只负责把请求体转成参数。
"""

from __future__ import annotations

import io
import json
import logging
import os
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from typing import List, Optional
from uuid import uuid4

from fastapi import APIRouter, Depends, File, Form, Header, HTTPException, UploadFile
from pydantic import ValidationError
from sqlalchemy import func
from sqlalchemy.exc import IntegrityError
from sqlmodel import Session, select, update

from app.config import UPLOAD_DIR
from app.database import get_session
from app.deps import Actor, RequirePermission
from app.i18n import t
from app.models import InventoryTransaction, OrderItem, Product
from app.schemas import BulkPartCreateRequest, PartCreate, PartUpdate
from app.services.audit import audit_detail, log_action
from app.services.code_normalize import normalize_brand, normalize_product_code
from app.services.data_visibility import can_read_cost
from app.services.internal_codes import allocate_internal_code
from app.services.inventory_balance import (
    apply_balance_delta,
    create_initial_balance,
    get_default_warehouse_id,
    get_or_create_balance,
)
from app.services.parts_import import PART_CODE_HEADERS, PART_NAME_HEADERS, norm_key, parse_parts_file
from app.services.quantity import assert_qty_for_unit, qty
from app.utils.formatting import format_money_ve


logger = logging.getLogger(__name__)

ALLOWED_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp", ".gif"}

router = APIRouter(tags=["商品"])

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
    code: str,
    name: str,
    price: float,
    cost: float,
) -> None:
    """零售价低于成本时留专项审计；不阻止保存，前端负责二次确认。"""
    if cost <= 0 or price >= cost:
        return
    margin_pct = (price - cost) / cost * 100
    if can_read_cost(actor):
        details = audit_detail(
            "Precio regular bajo costo: {name} ({code}) "
            "precio: ${price}, costo: ${cost}, margen: {margin}%",
            name=name,
            code=code,
            price=format_money_ve(price),
            cost=format_money_ve(cost),
            margin=format_money_ve(margin_pct),
        )
    else:
        details = audit_detail(
            "Precio regular bajo costo: {name} ({code})", name=name, code=code
        )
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


def _ensure_unique_code_brand(
    session: Session, code: str, brand: str, exclude_id: Optional[int] = None
) -> None:
    """(code, brand) 是库存唯一键；比较大小写不敏感，避免 abc/ABC 双档。"""
    stmt = select(Product).where(
        func.upper(func.trim(Product.code)) == code,
        func.upper(func.trim(Product.brand)) == brand,
    )
    if exclude_id is not None:
        stmt = stmt.where(Product.id != exclude_id)
    if session.exec(stmt).first():
        raise HTTPException(
            status_code=409,
            detail=t("PRODUCT_CODE_BRAND_EXISTS", code=code, brand=brand),
        )


MAX_IMAGE_BYTES = 8 * 1024 * 1024  # 单张上限 8MB（前端已压缩，这里兜底）
MAX_IMAGES_PER_PART = 5


def _is_safe_upload_path(raw: object) -> bool:
    """仅允许 /uploads/<单层文件名>，拒绝路径穿越与控制字符。"""
    if not isinstance(raw, str):
        return False
    if not raw.startswith("/uploads/"):
        return False
    name = raw[len("/uploads/"):]
    if not name or "/" in name or "\\" in name or ".." in name:
        return False
    return all(ch.isprintable() for ch in name)


def _parse_keep_paths(raw: Optional[str]) -> List[str]:
    """解析编辑商品时保留的旧图路径；只接受 /uploads/ 下的单层文件。"""
    if not raw:
        return []
    try:
        parsed = json.loads(raw)
    except (TypeError, json.JSONDecodeError):
        raise HTTPException(status_code=400, detail="keep_paths inválido")
    if not isinstance(parsed, list):
        raise HTTPException(status_code=400, detail="keep_paths inválido")
    return [str(p) for p in parsed if _is_safe_upload_path(str(p))]


def _parse_stored_images(raw: Optional[str]) -> List[str]:
    """读取商品当前的 image_url，兼容旧版单路径字符串。"""
    if not raw:
        return []
    try:
        parsed = json.loads(raw)
        if isinstance(parsed, list):
            return [str(p) for p in parsed if _is_safe_upload_path(str(p))]
    except (TypeError, json.JSONDecodeError):
        pass
    return [raw] if _is_safe_upload_path(raw) else []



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

            os.makedirs(UPLOAD_DIR, exist_ok=True)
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

def _create_part_impl(
    payload: PartCreate,
    image_paths: List[str],
    actor: Actor,
    session: Session,
    *,
    commit: bool = True,
    warehouse_id: Optional[int] = None,
):
    """create_part 的核心逻辑（multipart 与 JSON 两个端点共享）。

    commit=False 时只 flush，不提交；供“商品 + 图片同一事务”端点使用。
    """
    code = normalize_product_code(payload.code)
    name = payload.name
    brand = normalize_brand(payload.brand)
    category = payload.category
    stock = payload.stock
    price = payload.price
    cost_price = payload.cost_price
    mayor2_price = payload.mayor2_price
    mayorista_price = payload.mayorista_price
    mayor3_price = payload.mayor3_price
    tax_rate = payload.tax_rate
    cross_references = payload.cross_references
    bin_location = payload.bin_location
    min_stock = payload.min_stock
    max_stock = payload.max_stock
    base_unit = (payload.base_unit or "Unidad").strip() or "Unidad"

    # 9999 是历史“未设置”哨兵值，不参与补货线区间校验。
    if max_stock != 9999 and max_stock < min_stock:
        raise HTTPException(status_code=400, detail=t("PART_STOCK_RANGE_INVALID"))

    _ensure_unique_code_brand(session, code, brand)

    if stock is not None and stock < 0:
        raise HTTPException(status_code=400, detail="stock no puede ser negativo")
    stock = assert_qty_for_unit(
        session, stock, base_unit, field="stock", allow_zero=True
    )
    min_stock = assert_qty_for_unit(
        session, min_stock, base_unit, field="min_stock", allow_zero=True
    )
    max_stock = assert_qty_for_unit(
        session, max_stock, base_unit, field="max_stock", allow_zero=True
    )
    
    # 精度处理（非法输入 → 400，而不是未捕获的 InvalidOperation → 500）
    d_price = _to_decimal(price, "price").quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    # 商品主数据纪律：零售价是必填价，0 元商品不能进主档。
    # POS 结账也有 0 价拦截，但只在开单时才发现会把脏数据留在商品库。
    if d_price <= 0:
        raise HTTPException(status_code=400, detail=t("ITEM_PRICE_POSITIVE", code=code))
    if can_read_cost(actor):
        d_cost_price = _to_decimal(cost_price, "cost_price").quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        if d_cost_price < 0:
            raise HTTPException(status_code=400, detail="cost_price no puede ser negativo")
    else:
        d_cost_price = Decimal("0.00")
    d_mayor2_price = _to_decimal(mayor2_price, "mayor2_price").quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    d_mayorista_price = _to_decimal(mayorista_price, "mayorista_price").quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    d_mayor3_price = _to_decimal(mayor3_price, "mayor3_price").quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    if d_mayor2_price < 0 or d_mayorista_price < 0 or d_mayor3_price < 0:
        raise HTTPException(status_code=400, detail="Los precios no pueden ser negativos")
    d_tax_rate = _normalize_tax_rate(_to_decimal(tax_rate, "tax_rate"))

    new_part = Product(
        code=code,
        internal_code=allocate_internal_code(session),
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
        mayor2_price=float(d_mayor2_price),
        mayorista_price=float(d_mayorista_price),
        mayor3_price=float(d_mayor3_price),
        base_unit=base_unit,
        packaging_unit=payload.packaging_unit.strip() or "Unidad",
        packaging_qty=payload.packaging_qty,
    )
    session.add(new_part)
    try:
        session.flush()  # 先拿到 part.id，供库存流水关联

        # 建档时填写的初始数量 = 一次「入库」流水，保证数量与 kardex 同源
        if stock and stock > 0:
            warehouse_id = int(warehouse_id) if warehouse_id is not None else get_default_warehouse_id(session)
            create_initial_balance(
                session,
                new_part,
                stock,
                avg_cost=d_cost_price,
                warehouse_id=warehouse_id,
            )
            session.add(
                InventoryTransaction(
                    part_id=new_part.id,
                    part_code=new_part.code,
                    part_name=new_part.name,
                    type="IN",
                    quantity=stock,
                    balance_after=stock,
                    unit_price=float(d_cost_price),
                    total_amount=float(d_cost_price * stock),
                    customer_or_supplier="Carga inicial",
                    operator=actor.username,
                    warehouse_id=warehouse_id,
                    batch_no=f"INIT-{new_part.id:06d}",
                    reason="Carga inicial",
                )
            )
        cost_detail = (
            f"${format_money_ve(d_cost_price)}" if can_read_cost(actor) else "oculto"
        )
        log_action(
            session=session,
            username=actor.username,
            role=actor.role,
            action="CREATE_PART",
            details=audit_detail(
                "Producto agregado: {name} (Código: {code}, Código interno: {internal_code}, "
                "IVA: {tax_rate}, stock: {stock}, precio: ${price}, costo: {cost_detail_i18n})",
                name=name,
                code=code,
                internal_code=new_part.internal_code,
                tax_rate=tax_rate,
                stock=stock,
                price=format_money_ve(price),
                cost_detail_i18n=cost_detail,
            ),
        )
        _log_low_margin(
            session,
            actor,
            code=code,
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
        
        if "UNIQUE constraint failed" in error_msg or "uq_product_code_brand" in error_msg:
            raise HTTPException(
                status_code=409,
                detail=t("PRODUCT_CODE_BRAND_EXISTS", code=code, brand=brand),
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


# ──────────────────────────── 批量新建商品 ────────────────────────────
_BULK_FIELDS = {
    "brand": ("Marca", "Brand", "品牌", "brand"),
    "category": ("Categoría", "Categoria", "Category", "分类", "category"),
    "base_unit": ("Unidad", "Unidad de venta", "Unidad Base", "Unidad / Empaque", "base_unit", "销售单位"),
    "packaging_unit": ("Empaque", "Unidad de Empaque", "Packaging", "包装", "packaging_unit"),
    "packaging_qty": ("Uds. por empaque", "Uds./Emp.", "Uds por empaque", "Uds/Emp", "Unidades por empaque", "packaging_qty", "每包装数量"),
    "tax_rate": ("IVA (%)", "IVA %", "IVA", "tax_rate", "税率 (%)"),
    "cost_price": ("Costo", "Costo (USD)", "Costo USD", "Precio Compra (USD)", "cost_price", "成本价 (USD)"),
    "margin_pct": ("Margen", "Margen (%)", "Margen %", "margin", "毛利"),
    "price": ("Precio reg.", "Precio regular", "Precio Venta (USD)", "Precio Venta", "Precio", "price", "售价"),
}


def _bulk_pick(row, aliases):
    keys = {norm_key(a) for a in aliases}
    for key, value in row.items():
        if key is not None and norm_key(key) in keys and value is not None and str(value).strip() != "":
            return value
    return None


def _bulk_num(raw):
    if raw is None:
        return None
    if isinstance(raw, bool):
        return None
    if isinstance(raw, (int, float, Decimal)):
        value = float(raw)
        return value if value == value else None
    text = str(raw).strip()
    if not text:
        return None
    text = text.replace("US$", "").replace("$", "").replace("USD", "").replace("%", "").replace(" ", "")
    if "," in text and "." in text:
        if text.rfind(",") > text.rfind("."):
            text = text.replace(".", "").replace(",", ".")
        else:
            text = text.replace(",", "")
    elif "," in text:
        text = text.replace(",", ".")
    try:
        return float(text)
    except (TypeError, ValueError):
        return None


@router.get("/api/parts/bulk/template")
def download_bulk_parts_template(
    actor: Actor = Depends(RequirePermission("parts:manage")),
):
    """下载“批量创建商品”专用 Excel 模板（与新建商品字段对齐，通用零售示例）。"""
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Font, PatternFill
    from fastapi.responses import StreamingResponse

    wb = Workbook()
    ws = wb.active
    ws.title = "Productos"
    headers = [
        "Código", "Nombre", "Marca", "Categoría", "Unidad",
        "Empaque", "Uds. por empaque", "IVA (%)", "Costo (USD)", "Margen (%)",
        "Precio Venta (USD)", "Precio Mayor 1 (USD)", "Precio Mayor 2 (USD)",
        "Precio Mayor 3 (USD)", "Ubicación", "Referencia cruzada", "Punto de reposición",
    ]
    ws.append(headers)
    center = Alignment(horizontal="center", vertical="center")
    for cell in ws[1]:
        cell.font = Font(bold=True, color="FFFFFF")
        cell.fill = PatternFill("solid", fgColor="1E293B")
        cell.alignment = center
    widths = [18, 30, 14, 16, 12, 12, 16, 10, 13, 12, 16, 18, 18, 18, 14, 20, 18]
    for idx, width in enumerate(widths, start=1):
        ws.column_dimensions[ws.cell(row=1, column=idx).column_letter].width = width
    ws.append([
        "SKU-001", "Producto de ejemplo", "GENERAL", "General", "Unidad",
        "Caja", 12, 16, 10.00, 35,
        15.50, 14.00, 13.00, 12.50, "A-1-2", "ALT-001", 5,
    ])
    ws.freeze_panes = "A2"
    buf = io.BytesIO()
    wb.save(buf)
    buf.seek(0)
    return StreamingResponse(
        buf,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": "attachment; filename=plantilla_creacion_masiva_productos.xlsx"},
    )


@router.post("/api/parts/bulk/parse")
def parse_bulk_parts_file(
    file: UploadFile = File(...),
    actor: Actor = Depends(RequirePermission("parts:manage")),
):
    """解析批量建档 Excel/CSV，只返回归一化行，不写数据库。"""
    contents = file.file.read(5 * 1024 * 1024 + 1)
    if len(contents) > 5 * 1024 * 1024:
        raise HTTPException(status_code=400, detail="El archivo supera 5 MB")
    rows = parse_parts_file(contents, file.filename or "")
    if not rows:
        raise HTTPException(status_code=400, detail=t("EXPORT_NO_ROWS"))

    result = []
    for idx, row in enumerate(rows, start=1):
        code = normalize_product_code(str(_bulk_pick(row, PART_CODE_HEADERS) or ""))
        name = str(_bulk_pick(row, PART_NAME_HEADERS) or "").strip()
        brand = normalize_brand(str(_bulk_pick(row, _BULK_FIELDS["brand"]) or "GENERAL"))
        category = str(_bulk_pick(row, _BULK_FIELDS["category"]) or "Sin categoría").strip() or "Sin categoría"
        base_unit = str(_bulk_pick(row, _BULK_FIELDS["base_unit"]) or "Unidad").strip() or "Unidad"
        packaging_unit = str(_bulk_pick(row, _BULK_FIELDS["packaging_unit"]) or "").strip()
        if packaging_unit.lower() in {"sin empaque", "ninguno", "none", "-", "—"}:
            packaging_unit = ""
        qty_raw = _bulk_num(_bulk_pick(row, _BULK_FIELDS["packaging_qty"]))
        packaging_qty = int(qty_raw) if qty_raw is not None and qty_raw >= 1 else 1
        tax_raw = _bulk_num(_bulk_pick(row, _BULK_FIELDS["tax_rate"]))
        tax_rate = 0.16 if tax_raw is None else (tax_raw / 100 if tax_raw > 1 else tax_raw)
        cost = _bulk_num(_bulk_pick(row, _BULK_FIELDS["cost_price"]))
        cost = round(cost, 2) if cost is not None and cost >= 0 else 0.0
        price = _bulk_num(_bulk_pick(row, _BULK_FIELDS["price"]))
        margin = _bulk_num(_bulk_pick(row, _BULK_FIELDS["margin_pct"]))
        if price is None and cost > 0:
            price = round(cost * (1 + (margin if margin is not None else 35) / 100), 2)
        price = round(price, 2) if price is not None and price >= 0 else 0.0
        result.append({
            "row": idx,
            "code": code,
            "name": name,
            "brand": brand,
            "category": category,
            "base_unit": base_unit,
            "packaging_unit": packaging_unit,
            "packaging_qty": packaging_qty,
            "tax_rate": round(max(0.0, min(1.0, tax_rate)), 4),
            "cost_price": cost,
            "price": price,
            "margin_pct": round(margin, 2) if margin is not None else 0,
        })
    return {"file_name": file.filename or "", "rows": result}


def _bulk_decimal(raw, field: str) -> Decimal:
    try:
        value = Decimal(str(raw).strip() or "0")
    except (InvalidOperation, ValueError):
        raise ValueError(f"{field} inválido")
    if not value.is_finite():
        raise ValueError(f"{field} inválido")
    return value


def _part_bulk_payload(product: Product, *, include_cost: bool = True) -> dict:
    return {
        "id": product.id,
        "code": product.code,
        "internal_code": product.internal_code,
        "name": product.name,
        "brand": product.brand,
        "category": product.category,
        "base_unit": product.base_unit,
        "packaging_unit": product.packaging_unit,
        "packaging_qty": product.packaging_qty,
        "price": float(product.price or 0),
        "cost_price": float(product.cost_price or 0) if include_cost else None,
        "tax_rate": float(product.tax_rate or 0),
        "stock": float(product.stock or 0),
        "is_active": bool(product.is_active),
    }


@router.post("/api/parts/bulk")
def create_parts_bulk(
    payload: BulkPartCreateRequest,
    actor: Actor = Depends(RequirePermission("parts:manage")),
    session: Session = Depends(get_session),
):
    """批量新建商品：库存固定为 0、不写库存流水；已存在 Código+Marca 跳过且不覆盖。"""
    if not payload.items:
        raise HTTPException(status_code=400, detail="Agrega al menos un producto")

    incoming_codes = {
        normalize_product_code(str(item.code or ""))
        for item in payload.items
        if str(item.code or "").strip()
    }
    existing_keys: set[tuple[str, str]] = set()
    if incoming_codes:
        rows = session.exec(
            select(Product.code, Product.brand).where(
                func.upper(func.trim(Product.code)).in_(incoming_codes)
            )
        ).all()
        for code_value, brand_value in rows:
            existing_keys.add(
                (str(code_value or "").strip().upper(), normalize_brand(str(brand_value or "")))
            )

    skipped: list[dict] = []
    pending: list[tuple[int, dict, Product]] = []
    seen_pairs: set[tuple[str, str]] = set()

    for idx, item in enumerate(payload.items, start=1):
        code = normalize_product_code(str(item.code or ""))
        name = str(item.name or "").strip()
        brand = normalize_brand(str(item.brand or "GENERAL"))
        if not code or not name:
            skipped.append({"row": idx, "code": code, "name": name, "brand": brand, "reason": "missing_required"})
            continue
        pair = (code, brand)
        if pair in seen_pairs:
            skipped.append({"row": idx, "code": code, "name": name, "brand": brand, "reason": "duplicate"})
            continue
        seen_pairs.add(pair)
        if pair in existing_keys:
            skipped.append({"row": idx, "code": code, "name": name, "brand": brand, "reason": "existing"})
            continue

        try:
            price = _bulk_decimal(item.price, "Precio").quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
            if price <= 0:
                raise ValueError("El precio regular debe ser mayor a 0")
            if can_read_cost(actor):
                cost = _bulk_decimal(item.cost_price, "Costo").quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
                if cost < 0:
                    raise ValueError("El costo no puede ser negativo")
            else:
                cost = Decimal("0.00")
            tax = _bulk_decimal(item.tax_rate, "IVA")
            if tax < 0 or tax > 1:
                raise ValueError("IVA fuera de rango (0 a 1)")
            qty_dec = _bulk_decimal(item.packaging_qty, "Uds. por empaque")
            if qty_dec != int(qty_dec) or int(qty_dec) < 1:
                raise ValueError("Uds. por empaque debe ser un entero mayor a 0")
            packaging_qty = int(qty_dec)
            mayor = _bulk_decimal(item.mayorista_price, "Precio Mayor 1").quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
            mayor2 = _bulk_decimal(item.mayor2_price, "Precio Mayor 2").quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
            mayor3 = _bulk_decimal(item.mayor3_price, "Precio Mayor 3").quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
            if mayor < 0 or mayor2 < 0 or mayor3 < 0:
                raise ValueError("Los precios no pueden ser negativos")
            min_stock = _bulk_decimal(item.min_stock, "Stock mínimo")
            max_stock = _bulk_decimal(item.max_stock, "Stock máximo")
            if min_stock < 0 or max_stock < 0:
                raise ValueError("Límites de stock inválidos")
        except ValueError as exc:
            skipped.append({"row": idx, "code": code, "name": name, "brand": brand, "reason": "invalid", "message": str(exc)})
            continue

        base_unit = str(item.base_unit or "Unidad").strip() or "Unidad"
        packaging_unit = str(item.packaging_unit or "").strip() or "Unidad"
        category = str(item.category or "Sin categoría").strip() or "Sin categoría"
        product = Product(
            code=code,
            brand=brand,
            internal_code=allocate_internal_code(session),
            name=name,
            category=category,
            stock=Decimal("0"),
            base_unit=base_unit,
            packaging_unit=packaging_unit,
            packaging_qty=packaging_qty,
            price=float(price),
            cost_price=float(cost),
            tax_rate=float(tax.quantize(Decimal("0.0001"), rounding=ROUND_HALF_UP)),
            mayorista_price=float(mayor),
            mayor2_price=float(mayor2),
            mayor3_price=float(mayor3),
            min_stock=min_stock,
            max_stock=max_stock if max_stock > 0 else Decimal("9999"),
            is_active=True,
        )
        session.add(product)
        pending.append((idx, {"code": code, "name": name, "brand": brand, "category": category}, product))

    if pending:
        log_action(
            session=session,
            username=actor.username,
            role=actor.role,
            action="BULK_CREATE_PARTS",
            details=audit_detail(
                'Creó {pending_len} productos en lote; omitió {skipped_len} filas (stock inicial 0)',
                pending_len=len(pending),
                skipped_len=len(skipped),
            ),
        )
    try:
        session.commit()
    except IntegrityError:
        session.rollback()
        raise HTTPException(status_code=409, detail=t("EXPORT_DUPLICATE_PAIR"))

    created = []
    for _, meta, product in pending:
        session.refresh(product)
        row = _part_bulk_payload(product, include_cost=can_read_cost(actor))
        row.update(meta)
        created.append(row)

    return {
        "status": "success",
        "created_count": len(created),
        "skipped_count": len(skipped),
        "created": created,
        "skipped": skipped,
    }


@router.post("/api/parts/json")
def create_part_json(
    payload: PartCreate,
    actor: Actor = Depends(RequirePermission("parts:manage")),
    session: Session = Depends(get_session),
    x_store_id: Optional[str] = Header(default=None, alias="X-Store-Id"),
):
    """JSON 版。图片走 POST /api/parts/{id}/images 单独上传。"""
    from app.services.store_context import resolve_request_warehouse
    _store, warehouse_id = resolve_request_warehouse(session, actor, x_store_id)
    return _create_part_impl(payload, [], actor, session, warehouse_id=warehouse_id)


@router.post("/api/parts/with-images")
def create_part_with_images(
    payload: str = Form(...),
    files: List[UploadFile] = File(default=[]),
    actor: Actor = Depends(RequirePermission("parts:manage")),
    session: Session = Depends(get_session),
    x_store_id: Optional[str] = Header(default=None, alias="X-Store-Id"),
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
        from app.services.store_context import resolve_request_warehouse
        _store, warehouse_id = resolve_request_warehouse(session, actor, x_store_id)
        result = _create_part_impl(data, image_paths, actor, session, commit=False, warehouse_id=warehouse_id)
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
    warehouse_id: Optional[int] = None,
):
    """update_part 的核心逻辑（multipart 与 JSON 两个端点共享）。

    new_image_paths = None  → 不动图片
    new_image_paths = [...]  → 替换为新列表（空列表=清空）
    commit=False 时只 flush，不提交；供“商品 + 图片同一事务”端点使用。
    """
    code = normalize_product_code(payload.code)
    name = payload.name
    brand = normalize_brand(payload.brand)
    category = payload.category
    stock = payload.stock
    price = payload.price
    cost_price = payload.cost_price
    mayor2_price = payload.mayor2_price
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
            detail={"code": "PART_ARCHIVED", "message": t("PART_ARCHIVED", code=part.code)},
        )
    old_stock = part.stock

    effective_base_unit = (
        (payload.base_unit or part.base_unit or "Unidad").strip() or "Unidad"
    )
    stock = assert_qty_for_unit(
        session, stock, effective_base_unit, field="stock", allow_zero=True
    )
    new_min = (
        assert_qty_for_unit(
            session,
            payload.min_stock,
            effective_base_unit,
            field="min_stock",
            allow_zero=True,
        )
        if payload.min_stock is not None
        else qty(part.min_stock)
    )
    # 商品表单已不再提交 max_stock；只有显式传入时才校验，避免旧值挡住补货线修改。
    if payload.max_stock is not None:
        new_max = assert_qty_for_unit(
            session,
            payload.max_stock,
            effective_base_unit,
            field="max_stock",
            allow_zero=True,
        )
        if new_max != 9999 and new_max < new_min:
            raise HTTPException(status_code=400, detail=t("PART_STOCK_RANGE_INVALID"))
        part.max_stock = new_max
    if payload.min_stock is not None:
        part.min_stock = new_min

    if new_image_paths is not None:
        part.image_url = json.dumps(new_image_paths) if new_image_paths else ""

    _ensure_unique_code_brand(session, code, brand, exclude_id=part_id)

    d_price = _to_decimal(price, "price").quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    if d_price <= 0:
        raise HTTPException(status_code=400, detail=t("ITEM_PRICE_POSITIVE", code=code))
    d_tax_rate = _normalize_tax_rate(_to_decimal(tax_rate, "tax_rate"))

    part.code = code
    part.name = name
    part.brand = brand
    part.category = category
    part.price = float(d_price)
    # 语义修正：不传 cost_price = 保持原值（之前会覆盖成 0）
    # 字段级权限：没有 data:cost_view 时忽略入参，绝不能写 0。
    if cost_price not in (None, "") and can_read_cost(actor):
        d_cost_update = _to_decimal(cost_price, "cost_price").quantize(
            Decimal("0.01"), rounding=ROUND_HALF_UP
        )
        if d_cost_update < 0:
            raise HTTPException(status_code=400, detail="cost_price no puede ser negativo")
        part.cost_price = float(d_cost_update)
    # 多级价：Optional 语义 —— 未传/空字符串 = 保持原值；显式传值才更新
    if mayor2_price not in (None, ""):
        d_mayor2_update = _to_decimal(mayor2_price, "mayor2_price").quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        if d_mayor2_update < 0:
            raise HTTPException(status_code=400, detail="Los precios no pueden ser negativos")
        part.mayor2_price = float(d_mayor2_update)
    if mayorista_price not in (None, ""):
        d_mayorista_update = _to_decimal(mayorista_price, "mayorista_price").quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        if d_mayorista_update < 0:
            raise HTTPException(status_code=400, detail="Los precios no pueden ser negativos")
        part.mayorista_price = float(d_mayorista_update)
    if mayor3_price not in (None, ""):
        d_mayor3_update = _to_decimal(mayor3_price, "mayor3_price").quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        if d_mayor3_update < 0:
            raise HTTPException(status_code=400, detail="Los precios no pueden ser negativos")
        part.mayor3_price = float(d_mayor3_update)
    part.tax_rate = float(d_tax_rate)
    if payload.base_unit is not None:
        part.base_unit = effective_base_unit
    if payload.packaging_unit is not None:
        part.packaging_unit = payload.packaging_unit.strip() or "Unidad"
    if payload.packaging_qty is not None:
        part.packaging_qty = payload.packaging_qty
    part.bin_location = bin_location
    part.cross_references = cross_references

    expected_stock = payload.expected_stock
    before_stock = old_stock
    warehouse_id = int(warehouse_id) if warehouse_id is not None else get_default_warehouse_id(session)
    balance = get_or_create_balance(session, part, warehouse_id)
    if expected_stock is not None:
        # CAS 语义（审计批次2 G1）：表单加载时看到的库存必须与库内一致，
        # 否则说明保存期间发生了销售/收货/盘点，绝对覆盖会冲掉这些变动。
        # 审计批次4.12 #5：目标库存非负硬校验（schema 已拦，这里再兜底）。
        if stock < 0:
            session.rollback()
            raise HTTPException(status_code=400, detail="stock no puede ser negativo")
        if qty(balance.qty or 0) != qty(expected_stock):
            session.rollback()
            raise HTTPException(
                status_code=409,
                detail=(
                    "El stock cambió mientras editaba el producto. "
                    "Recargue el formulario e intente de nuevo."
                ),
            )
        # CAS 成功时库内原值就是 expected_stock，不能用请求开始时可能已过时的 old_stock。
        before_stock = qty(expected_stock)
        apply_balance_delta(
            session,
            part,
            new_qty=stock,
            warehouse_id=warehouse_id,
            check_available=False,
        )
    else:
        # 兼容旧客户端：保持差值语义（expected_stock 未提供时）。
        before_stock = qty(balance.qty or 0)
        stock_delta = stock - old_stock
        if qty(balance.qty or 0) + stock_delta < 0:
            session.rollback()
            raise HTTPException(status_code=400, detail=t("TX_STOCK_INSUFFICIENT"))
        apply_balance_delta(
            session,
            part,
            delta=stock_delta,
            warehouse_id=warehouse_id,
            check_available=False,
        )
    updated_stock = qty(part.stock or 0)
    stock_change = updated_stock - before_stock
    if stock_change != 0:
        # 硬不变量 3：任何库存变动都必须留下 InventoryTransaction，
        # 否则 kardex 与库存脱钩（审计批次2 G1 的另一半）。
        session.add(
            InventoryTransaction(
                part_id=part.id,
                part_code=part.code,
                part_name=part.name,
                type="IN" if stock_change > 0 else "OUT",
                quantity=abs(stock_change),
                balance_after=updated_stock,
                unit_price=part.cost_price or 0.0,
                total_amount=float(
                    abs(stock_change) * Decimal(str(part.cost_price or 0.0))
                ),
                customer_or_supplier=f"Edición de producto|{actor.username}",
                operator=actor.username,
                warehouse_id=warehouse_id,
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
            details=audit_detail(
                "Producto actualizado: {name} (Código: {code}, Código interno: {internal_code}, "
                "IVA: {tax_rate}, stock: {updated_stock}, precio: ${price}, costo: {cost_detail_i18n})",
                name=name,
                code=code,
                internal_code=part.internal_code or "—",
                tax_rate=tax_rate,
                updated_stock=updated_stock,
                price=format_money_ve(price),
                cost_detail_i18n=(
                    f"${format_money_ve(cost_price)}"
                    if can_read_cost(actor) and cost_price not in (None, "")
                    else (
                        f"${format_money_ve(part.cost_price or 0)}"
                        if can_read_cost(actor)
                        else "oculto"
                    )
                ),
            ),
        )
        _log_low_margin(
            session,
            actor,
            code=code,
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
        
        if "UNIQUE constraint failed" in error_msg or "uq_product_code_brand" in error_msg:
            raise HTTPException(
                status_code=409,
                detail=t("PRODUCT_CODE_BRAND_EXISTS", code=code, brand=brand),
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
    x_store_id: Optional[str] = Header(default=None, alias="X-Store-Id"),
):
    """JSON 版。图片走 POST /api/parts/{id}/images 单独上传。"""
    from app.services.store_context import resolve_request_warehouse
    _store, warehouse_id = resolve_request_warehouse(session, actor, x_store_id)
    return _update_part_impl(part_id, payload, None, actor, session, warehouse_id=warehouse_id)


@router.put("/api/parts/{part_id}/with-images")
def update_part_with_images(
    part_id: int,
    payload: str = Form(...),
    files: List[UploadFile] = File(default=[]),
    keep_paths: Optional[str] = Form(default=None),
    actor: Actor = Depends(RequirePermission("parts:manage")),
    session: Session = Depends(get_session),
    x_store_id: Optional[str] = Header(default=None, alias="X-Store-Id"),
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
        from app.services.store_context import resolve_request_warehouse
        _store, warehouse_id = resolve_request_warehouse(session, actor, x_store_id)
        result = _update_part_impl(
            part_id, data, final_paths, actor, session, commit=False, warehouse_id=warehouse_id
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
    if not part.is_active:
        raise HTTPException(
            status_code=409,
            detail={"code": "PART_ARCHIVED", "message": t("PART_ARCHIVED", code=part.code)},
        )

    kept: List[str] = []
    if keep_paths:
        try:
            parsed = json.loads(keep_paths)
            if isinstance(parsed, list):
                kept = [str(p) for p in parsed if _is_safe_upload_path(str(p))]
        except json.JSONDecodeError:
            raise HTTPException(status_code=400, detail="keep_paths inválido")

    new_paths = _save_uploaded_files(files) if files else []
    final_paths = kept + new_paths
    if len(final_paths) > MAX_IMAGES_PER_PART:
        _remove_uploaded_files(new_paths)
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
    part = session.exec(
        select(Product).where(Product.id == part_id).with_for_update()
    ).first()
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
            details=audit_detail(
                'Producto archivado por historial: {part_name} (ID: {part_id})',
                part_name=part_name,
                part_id=part_id,
            ),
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
            details=audit_detail(
                'Producto eliminado: {part_name} (ID: {part_id})',
                part_name=part_name,
                part_id=part_id,
            ),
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
            details=audit_detail(
                'Producto archivado por FK: {part_name} (ID: {part_id})',
                part_name=part_name,
                part_id=part_id,
            ),
        )
        session.commit()
        return {
            "status": "archived",
            "message": "商品已有历史记录，已归档隐藏",
        }

    return {"status": "deleted", "message": "商品已彻底删除"}
