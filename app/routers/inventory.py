"""库存管理：批量出入库 / 盘点 / 移动端极速入库。"""
import logging
import math
import re
from decimal import Decimal
from uuid import uuid4
from datetime import datetime, timedelta, timezone
from typing import List, Optional
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, HTTPException, Query, Form, File, UploadFile, Header
from pydantic import BaseModel, Field
from sqlalchemy import func
from sqlmodel import Session, select

from app.database import get_session
from app.services.idempotency import (
    commit_idempotent,
    operation_key as _idempotency_key,
    replay_or_conflict as _replay_or_conflict,
)
from app.services.search import search_clauses
from app.utils.search_text import compact
from app.deps import Actor, RequireAnyPermission, RequirePermission
from app.models import AuditLog, Product, InventoryTransaction, InventoryBalance
from app.services.data_visibility import can_read_cost, serialize_products
from app.services.inventory_kind import KIND_GROUPS, classify_inventory_kind
from app.services.inventory_time import parse_ve_date, ve_day_start_utc, ve_day_end_utc
from app.schemas import PositiveQuantity, QuantityType
from app.services.quantity import assert_qty_for_unit, format_qty, qty
from app.services.quantity import unit_allows_decimal_map
from app.services.stock import StockLine, apply_stock_lines
from app.services.inventory_balance import apply_balance_delta, get_default_warehouse_id, get_or_create_balance
from app.i18n import t
from app.services.audit import audit_detail, log_action

router = APIRouter(tags=["库存"])
logger = logging.getLogger(__name__)


class BatchMovementItem(BaseModel):
    part_id: int
    quantity: PositiveQuantity = Field(le=10_000_000)
    unit_price: float
    unit: str = "base"


class BatchMovementPayload(BaseModel):
    direction: str
    reason: str
    reference: Optional[str] = ""
    authorized_by: Optional[str] = ""
    request_id: Optional[str] = ""
    items: List[BatchMovementItem]


@router.get("/api/parts/{part_id}/stock-by-warehouse")
def get_part_stock_by_warehouse(
    part_id: int,
    session: Session = Depends(get_session),
    actor: Actor = Depends(RequirePermission("parts:view")),
):
    """商品各仓库存分布（在库/锁定/可用）；员工仅返回授权门店仓库。"""
    from app.models import Store, Warehouse
    from app.services.store_context import allowed_warehouse_ids, is_admin_actor

    part = session.get(Product, part_id)
    if part is None:
        raise HTTPException(status_code=404, detail="PART_NOT_FOUND")
    allowed = None if is_admin_actor(session, actor) else (allowed_warehouse_ids(session, actor) or set())
    warehouses = {w.id: w for w in session.exec(select(Warehouse).order_by(Warehouse.code.asc())).all()}
    bound = {s.default_warehouse_id: s for s in session.exec(select(Store)).all() if s.default_warehouse_id}
    items = []
    for bal in session.exec(select(InventoryBalance).where(InventoryBalance.product_id == part_id)).all():
        if allowed is not None and int(bal.warehouse_id) not in allowed:
            continue
        w = warehouses.get(bal.warehouse_id)
        if w is None:
            continue
        store = bound.get(w.id)
        qty_val = float(bal.qty or 0)
        reserved = float(bal.reserved_qty or 0)
        items.append({
            "warehouse_id": w.id,
            "warehouse_code": w.code,
            "warehouse_name": w.name,
            "warehouse_kind": w.kind,
            "store_code": store.code if store else "",
            "store_name": store.name if store else "",
            "qty": round(qty_val, 4),
            "reserved": round(reserved, 4),
            "available": round(qty_val - reserved, 4),
        })
    items.sort(key=lambda row: row["warehouse_code"])
    return {"part_id": part.id, "code": part.code, "name": part.name, "items": items}


@router.get("/api/parts/paginated")
def get_parts_paginated(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    q: Optional[str] = None,
    category: Optional[str] = None,
    in_stock: bool = False,
    low_stock: bool = False,
    out_of_stock: bool = False,
    session: Session = Depends(get_session),
    actor: Actor = Depends(RequirePermission("parts:view")),
    x_store_id: Optional[str] = Header(default=None, alias="X-Store-Id"),
):
    """移动端商品列表分页：服务端过滤 + 全局库存聚合，消灭全量拉取。"""
    from sqlalchemy import and_, case as sa_case, func, or_

    # 归档商品（is_active=False）不再出现在库存列表与统计里，否则删除后汇总还带着它
    active_only = Product.is_active == True  # noqa: E712
    base = select(Product).where(active_only)

    warehouse_id: Optional[int] = None
    if x_store_id and str(x_store_id).strip() and str(x_store_id).strip().upper() != "ALL":
        from app.services.store_context import resolve_request_warehouse
        _store, warehouse_id = resolve_request_warehouse(session, actor, x_store_id)
    if warehouse_id is not None:
        base = base.outerjoin(
            InventoryBalance,
            and_(
                InventoryBalance.product_id == Product.id,
                InventoryBalance.warehouse_id == warehouse_id,
            ),
        )
    stock_expr = (
        func.coalesce(InventoryBalance.qty, 0.0)
        if warehouse_id is not None
        else Product.stock
    )

    if q:
        # 统一搜索：数字字母分离 + 词序无关（「co la 35ml」可命中）
        clauses = search_clauses(Product, q)
        if clauses:
            base = base.where(and_(*clauses))

    if category:
        base = base.where(Product.category == category)

    if in_stock:
        base = base.where(stock_expr > 0)
    if low_stock:
        # 低库存 = 有库存但已到补货线；售罄（stock <= 0）归入 Agotados，不重复纳入。
        base = base.where(
            stock_expr > 0,
            stock_expr <= sa_case((Product.min_stock > 5, Product.min_stock), else_=5),
        )
    if out_of_stock:
        base = base.where(stock_expr <= 0)

    total = session.exec(select(func.count()).select_from(base.subquery())).one()

    # 全局 stats（不受分页/搜索影响）
    # total_value = 库存 × 售价（真实货值，不含税）。
    # 2026-12-17: 取消 "cost_price 为 0 时回退 price*0.7" 的估值兜底——
    # 那是伪造的成本，会让「库存价值」显示成既不是成本也不是货值的假数字。
    # 真实成本只能来自采购单（cost_price > 0），成本缺失时成本类指标显示为无数据。
    stats_stmt = select(
        func.count(Product.id),
        func.coalesce(func.sum(stock_expr * Product.price), 0.0),
        func.coalesce(func.sum(sa_case(
            (Product.cost_price > 0, stock_expr * Product.cost_price),
            else_=0.0,
        )), 0.0),
        func.coalesce(func.sum(sa_case(
            (stock_expr > 0, 1),
            else_=0,
        )), 0),
        func.coalesce(func.sum(sa_case(
            (
                and_(
                    stock_expr > 0,
                    stock_expr <= sa_case((Product.min_stock > 5, Product.min_stock), else_=5),
                ),
                1,
            ),
            else_=0,
        )), 0),
        func.coalesce(func.sum(sa_case(
            (stock_expr <= 0, 1),
            else_=0,
        )), 0),
    )
    if warehouse_id is not None:
        stats_stmt = stats_stmt.outerjoin(
            InventoryBalance,
            and_(
                InventoryBalance.product_id == Product.id,
                InventoryBalance.warehouse_id == warehouse_id,
            ),
        )
    total_skus, total_value, total_cost_value, in_stock_count, low_stock_count, out_of_stock_count = session.exec(
        stats_stmt.where(active_only)
    ).one()

    # 列表分页也要把“精确编码”排在最前：
    # 只按 id desc 时，内部编码同为 318 的 442 会压在 编码 318 前面。
    order_by = [Product.id.desc()]
    if q:
        q_text = q.strip()
        q_compact = compact(q_text)
        if q_compact:
            exact_code = func.lower(Product.code) == q_text.lower()
            exact_internal = func.lower(func.coalesce(Product.internal_code, "")) == q_text.lower()
            prefix_code = Product.code.ilike(f"{q_text}%")
            prefix_internal = func.coalesce(Product.internal_code, "").ilike(f"{q_text}%")
            order_by = [
                sa_case(
                    (exact_code, 0),
                    (exact_internal, 1),
                    (prefix_code, 2),
                    (prefix_internal, 3),
                    else_=4,
                ),
                Product.id.desc(),
            ]

    items = session.exec(
        base.order_by(*order_by)
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()

    stats = {
        "total_skus": int(total_skus),
        # total_value = 真实货值（库存 × 售价，不含税），与库存报表 retail_value 同口径
        "total_value": float(total_value),
        "in_stock_count": int(in_stock_count),
        "low_stock_count": int(low_stock_count),
        "out_of_stock_count": int(out_of_stock_count),
    }
    if can_read_cost(actor):
        # 真实成本金额：仅统计维护过成本价的商品；成本缺失时不返回，前端显示"—"
        stats["total_cost_value"] = float(total_cost_value)

    payload_items = serialize_products(items, actor, unit_allows_decimal_map(session))
    if warehouse_id is not None and payload_items:
        ids = [row["id"] for row in payload_items]
        balances = {
            bal.product_id: bal
            for bal in session.exec(
                select(InventoryBalance).where(
                    InventoryBalance.warehouse_id == warehouse_id,
                    InventoryBalance.product_id.in_(ids),
                )
            ).all()
        }
        for row in payload_items:
            bal = balances.get(row["id"])
            row["stock"] = float(bal.qty or 0) if bal is not None else 0.0
            row["reserved_stock"] = float(bal.reserved_qty or 0) if bal is not None else 0.0
            row["warehouse_id"] = warehouse_id
    return {
        "items": payload_items,
        "total": int(total),
        "stats": stats,
        "warehouse_id": warehouse_id,
    }

_VENEZUELA_TZ = ZoneInfo("America/Caracas")

@router.get("/api/inventory/low-stock-by-warehouse")
def get_low_stock_by_warehouse(
    warehouse_id: Optional[int] = Query(default=None),
    session: Session = Depends(get_session),
    actor: Actor = Depends(RequirePermission("parts:view")),
):
    """按仓库低库存预警（多店多仓 P4）：返回到补货线及以下的商品 × 仓库行。"""
    from app.services.warehouse_alerts import low_stock_by_warehouse
    from app.services.store_context import allowed_warehouse_ids, is_admin_actor

    allowed = None if is_admin_actor(session, actor) else (allowed_warehouse_ids(session, actor) or set())
    if warehouse_id is not None and allowed is not None and int(warehouse_id) not in allowed:
        raise HTTPException(
            status_code=403,
            detail={"code": "WAREHOUSE_ACCESS_DENIED", "message": "No tiene permiso para este almacén."},
        )
    data = low_stock_by_warehouse(session, warehouse_id=warehouse_id)
    if allowed is not None:
        items = [row for row in data.get("items", []) if int(row["warehouse_id"]) in allowed]
        data = {
            "items": items,
            "summary": {
                "low_count": sum(1 for row in items if row["status"] == "LOW"),
                "out_count": sum(1 for row in items if row["status"] == "OUT"),
                "warehouse_count": len({row["warehouse_id"] for row in items}),
            },
        }
    return data


@router.post("/api/inventory/batch-movements")
def create_batch_inventory_movement(
    payload: BatchMovementPayload,
    session: Session = Depends(get_session),
    actor: Actor = Depends(RequirePermission("parts:stock_adjust")),
    x_request_id: Optional[str] = Header(default=None, alias="X-Request-Id"),
    x_store_id: Optional[str] = Header(default=None, alias="X-Store-Id"),
):
    if payload.direction not in ("IN", "OUT"):
        raise HTTPException(status_code=400, detail="direction must be IN or OUT")
    if not payload.reason.strip():
        raise HTTPException(status_code=400, detail="reason is required")
    if not payload.items:
        raise HTTPException(status_code=400, detail="items must not be empty")
    idem_key = _idempotency_key("batch_movements", payload.request_id or x_request_id)
    replayed = _replay_or_conflict(session, idem_key, "batch_movements", payload)
    if replayed is not None:
        return replayed

    for item in payload.items:
        if item.quantity <= 0:
            raise HTTPException(status_code=400, detail="quantity must be positive")
        if not math.isfinite(item.unit_price) or item.unit_price < 0:
            raise HTTPException(status_code=400, detail="unit_price must be non-negative")
        if item.unit not in ("base", "packaging"):
            raise HTTPException(status_code=400, detail="unit must be base or packaging")

    batch_no = f"INV-{uuid4().hex[:12].upper()}"
    reference = (payload.reference or "").strip()
    reason = payload.reason.strip()
    from app.services.store_context import resolve_request_warehouse
    _store, warehouse_id = resolve_request_warehouse(session, actor, x_store_id)

    try:
        # D1：库存变更、结余、流水、审计统一由 stock service 处理。
        apply_stock_lines(
            session,
            actor=actor,
            lines=[
                StockLine(
                    part_id=item.part_id,
                    quantity=item.quantity,
                    direction=payload.direction,
                    unit=item.unit,
                    unit_price=item.unit_price,
                    customer_or_supplier=reference or reason,
                    batch_no=batch_no,
                    reason=reason,
                    authorized_by=payload.authorized_by,
                    audit_label=(
                        "Entrada por lote"
                        if payload.direction == "IN"
                        else "Salida por lote"
                    ),
                )
                for item in payload.items
            ],
            require_active=True,
        )
        result = {
            "status": "success",
            "batch_no": batch_no,
            "direction": payload.direction,
            "processed_count": len(payload.items),
        }
        result, replayed = commit_idempotent(
            session, idem_key, "batch_movements", payload, result
        )
        if replayed:
            return result
    except HTTPException:
        session.rollback()
        raise
    except Exception:
        session.rollback()
        logger.exception("Batch inventory movement failed; transaction rolled back")
        raise

    return result


# ==================== 🌟 库存盘点接口 ====================
class AuditItemPayload(BaseModel):
    part_id: int
    expected_stock: QuantityType = Field(le=10_000_000)
    actual_stock: QuantityType = Field(le=10_000_000)
    reason: Optional[str] = ""

class AuditPayload(BaseModel):
    items: List[AuditItemPayload]
    reason: Optional[str] = ""
    note: Optional[str] = ""
    request_id: Optional[str] = ""

@router.post("/api/inventory/audit")
def audit_inventory(
    payload: AuditPayload,
    session: Session = Depends(get_session),
    actor: Actor = Depends(RequirePermission("parts:stock_adjust")),
    x_request_id: Optional[str] = Header(default=None, alias="X-Request-Id"),
    x_store_id: Optional[str] = Header(default=None, alias="X-Store-Id"),
):
    """批次盘点：先全量校验，再一次性调整库存并写汇总/逐项审计日志。"""
    if not payload.items:
        raise HTTPException(status_code=400, detail="El conteo no contiene productos.")
    idem_key = _idempotency_key("audit", payload.request_id or x_request_id)
    replayed = _replay_or_conflict(session, idem_key, "audit", payload)
    if replayed is not None:
        return replayed

    batch_no = (
        f"AUDIT-{datetime.now(ZoneInfo('America/Caracas')).strftime('%Y%m%d%H%M%S')}"
        f"-{uuid4().hex[:4].upper()}"
    )
    operator = actor.username
    batch_reason = (payload.reason or "").strip() or "No especificado"
    notes = (payload.note or "").strip()
    from app.services.store_context import resolve_request_warehouse
    _store, warehouse_id = resolve_request_warehouse(session, actor, x_store_id)

    # 先校验全部行，避免执行到一半才发现重复 ID / 负库存 / 商品不存在。
    seen_ids: set[int] = set()
    for item in payload.items:
        if item.expected_stock < 0 or item.actual_stock < 0:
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

    # 与 POS 出库/采购收货/移动入库串行：先锁行，再读取最新库存。
    parts = session.exec(
        select(Product)
        .where(Product.id.in_(seen_ids), Product.is_active == True)
        # 与 stock service 同口径：按主键升序锁行，两个盘点批次不会互等（审计 4.12）。
        .order_by(Product.id)
        .with_for_update()
    ).all()
    parts_by_id = {part.id: part for part in parts}
    missing_ids = seen_ids - set(parts_by_id)
    if missing_ids:
        raise HTTPException(
            status_code=404,
            detail=f"Producto no encontrado: {sorted(missing_ids)[0]}",
        )

    # 等锁期间同 request_id 的首个盘点可能已提交：锁后先回放，避免再判
    # expected_stock 冲突时把幂等重试误报成 409。
    replayed = _replay_or_conflict(session, idem_key, "audit", payload)
    if replayed is not None:
        return replayed

    # 盘点值不能直接盖掉盘点期间发生的 POS/采购/入库变更（按当前门店仓库余额校验）。
    balances = {
        part_id: get_or_create_balance(session, part, warehouse_id)
        for part_id, part in parts_by_id.items()
    }
    conflicts = []
    for item in payload.items:
        part = parts_by_id[item.part_id]
        current_stock = qty(balances[part.id].qty or 0)
        if current_stock != qty(item.expected_stock):
            conflicts.append({
                "part_id": part.id,
                "code": part.code,
                "name": part.name,
                "expected_stock": float(item.expected_stock),
                "current_stock": float(current_stock),
            })
    if conflicts:
        names = "；".join(
            f"{c['code']} {c['expected_stock']}→{c['current_stock']}"
            for c in conflicts[:5]
        )
        raise HTTPException(
            status_code=409,
            detail={
                "code": "AUDIT_STOCK_CONFLICT",
                "message": (
                    "El stock cambió durante el conteo; vuelva a contar los productos marcados. "
                    f"{names}"
                ),
                "conflicts": conflicts,
            },
        )

    changed_count = 0
    unchanged_count = 0
    stock_lines: list[StockLine] = []

    for item in payload.items:
        part = parts_by_id[item.part_id]
        old_stock = qty(balances[part.id].qty or 0)
        diff = item.actual_stock - old_stock
        if diff == 0:
            unchanged_count += 1
            continue

        changed_count += 1
        # 审计 4.12 P2：有差异的行必须给出真实理由（行内或整单理由二选一），
        # 不再用 "No especificado" 静默兜底。
        item_reason = (item.reason or "").strip() or (payload.reason or "").strip()
        if not item_reason:
            raise HTTPException(
                status_code=400,
                detail={
                    "code": "AUDIT_REASON_REQUIRED",
                    "message": (
                        "Indique el motivo de la diferencia: "
                        f"{part.code} {part.name}"
                    ),
                    "part_id": part.id,
                },
            )
        stock_lines.append(
            StockLine(
                part_id=part.id,
                target_stock=item.actual_stock,
                expected_stock=item.expected_stock,
                unit_price=part.cost_price or 0.0,
                customer_or_supplier=f"Ajuste de inventario|{batch_no}|{operator}",
                batch_no=batch_no,
                reason=item_reason,
                audit_label="Ajuste de inventario",
            )
        )

    if stock_lines:
        # D1：盘点只提交目标库存，差异方向、数量、结余和审计由 stock service 统一生成。
        apply_stock_lines(
            session,
            actor=actor,
            lines=stock_lines,
            require_active=True,
            warehouse_id=warehouse_id,
        )

    result = {
        "status": "success",
        "batch_no": batch_no,
        "counted_count": len(payload.items),
        "changed_count": changed_count,
        "unchanged_count": unchanged_count,
        "message": f"Conteo completado: {changed_count} productos ajustados, {unchanged_count} sin diferencia",
    }
    summary_template = (
        "Auditoría de inventario (lote:{batch_no}): {counted} contados, "
        "{changed} ajustados, {unchanged} sin diferencia, motivo:{reason}"
    )
    summary_params = dict(
        batch_no=batch_no,
        counted=len(payload.items),
        changed=changed_count,
        unchanged=unchanged_count,
        reason=batch_reason,
    )
    if notes:
        summary_template += ", nota:{notes}"
        summary_params["notes"] = notes
    log_action(
        session=session,
        username=actor.username,
        role=actor.role,
        action="STOCK_AUDIT",
        details=audit_detail(summary_template, **summary_params),
    )
    result, replayed = commit_idempotent(session, idem_key, "audit", payload, result)
    if replayed:
        return result

    return result



# ==================== 🌟 移动端极速入库接口 ====================
class StockInItem(BaseModel):
    part_id: int
    quantity: PositiveQuantity = Field(le=10_000_000)

class StockInPayload(BaseModel):
    items: List[StockInItem]
    request_id: Optional[str] = ""

@router.post("/api/inventory/stock-in")
def mobile_stock_in(
    payload: StockInPayload,
    session: Session = Depends(get_session),
    actor: Actor = Depends(RequirePermission("parts:stock_adjust")),
    x_request_id: Optional[str] = Header(default=None, alias="X-Request-Id"),
    x_store_id: Optional[str] = Header(default=None, alias="X-Store-Id"),
):
    """移动端连续扫码极速入库（不挂供应商应付，按档案成本记账）"""
    if not payload.items:
        raise HTTPException(status_code=400, detail=t("PART_STOCKIN_EMPTY"))
    idem_key = _idempotency_key("mobile_stock_in", payload.request_id or x_request_id)
    replayed = _replay_or_conflict(session, idem_key, "mobile_stock_in", payload)
    if replayed is not None:
        return replayed

    batch_no = (
        f"MOBILE-IN-{datetime.now(ZoneInfo('America/Caracas')).strftime('%Y%m%d%H%M%S')}"
        f"-{uuid4().hex[:4].upper()}"
    )
    operator = actor.username
    audit_logs = []
    processed_count = 0
    from app.services.store_context import resolve_request_warehouse
    _store, warehouse_id = resolve_request_warehouse(session, actor, x_store_id)

    try:
        part_ids = {item.part_id for item in payload.items if item.quantity > 0}
        parts = session.exec(
            select(Product)
            .where(Product.id.in_(part_ids))
            .order_by(Product.id)
            .with_for_update()
        ).all()
        parts_by_id = {part.id: part for part in parts}
        missing_ids = part_ids - set(parts_by_id)
        if missing_ids:
            raise HTTPException(
                status_code=404,
                detail=t("PART_STOCKIN_NOT_FOUND", part_id=sorted(missing_ids)[0]),
            )
        archived = sorted(
            (part for part in parts if not part.is_active),
            key=lambda part: part.id,
        )
        if archived:
            raise HTTPException(
                status_code=409,
                detail={
                    "code": "PART_ARCHIVED",
                    "message": t("PART_ARCHIVED", code=", ".join(p.code for p in archived[:10])),
                },
            )

        for item in payload.items:
            if item.quantity <= 0:
                continue

            part = parts_by_id[item.part_id]
            assert_qty_for_unit(
                session,
                item.quantity,
                part.base_unit,
                field="quantity",
            )
            old_stock = part.stock
            balance = apply_balance_delta(
                session,
                part,
                delta=qty(item.quantity),
                warehouse_id=warehouse_id,
            )
            new_stock_value = balance.qty

            unit_cost = part.cost_price or 0.0
            total_amount = float(
                Decimal(str(item.quantity)) * Decimal(str(unit_cost))
            )

            tx_counterparty = f"Ingreso rápido móvil|{batch_no}|{operator}"
            tx = InventoryTransaction(
                part_id=part.id,
                part_code=part.code,
                part_name=part.name,
                type="PURCHASE_RECEIVE",
                kind=classify_inventory_kind(
                    "PURCHASE_RECEIVE", tx_counterparty, batch_no, None
                ),
                quantity=item.quantity,
                balance_after=new_stock_value,
                unit_price=unit_cost,
                total_amount=total_amount,
                customer_or_supplier=tx_counterparty,
                operator=operator,
                warehouse_id=warehouse_id,
                batch_no=batch_no,
                timestamp=datetime.now(timezone.utc).replace(tzinfo=None)
            )
            session.add(tx)
            processed_count += 1

            audit_logs.append(
                audit_detail(
                    "Ingreso rápido móvil (lote:{batch_no}): {name}(Código:{code}) "
                    "stock anterior:{old} -> +{added}",
                    batch_no=batch_no,
                    name=part.name,
                    code=part.code,
                    old=format_qty(old_stock),
                    added=format_qty(item.quantity),
                )
            )

        result = {
            "status": "success",
            "batch_no": batch_no,
            "processed_count": processed_count,
            "message": f"{processed_count} productos ingresados exitosamente",
        }
        for log_detail in audit_logs:
            log_action(
                session=session,
                username=actor.username,
                role=actor.role,
                action="STOCK_IN",
                details=log_detail
            )
        result, replayed = commit_idempotent(
            session, idem_key, "mobile_stock_in", payload, result
        )
        if replayed:
            return result

        return result

    except HTTPException:
        session.rollback()
        raise
    except Exception as e:
        session.rollback()
        logger.exception(f"❌ Error en ingreso rápido, rollback ejecutado: {e}")
        raise HTTPException(status_code=500, detail=t("PART_STOCKIN_FAILED"))

# ══════════════════════════ 移动端分页接口 ══════════════════════════

# ══════════════════════════ 库存流水（Kardex）══════════════════════════
# 「库存历史」页读这张表，不再拿审计日志当流水用：
# 审计日志记的是"谁点了什么"，库存流水记的是"数量怎么变的"，两者不能互相顶替。
# kind 在后端归一，前端不再靠猜 customer_or_supplier 的前缀。

_KIND_GROUPS = KIND_GROUPS


def _tx_kind(tx: InventoryTransaction) -> str:
    """优先读落库列；历史空值按同一套规则回退。"""
    if tx.kind:
        return tx.kind
    return classify_inventory_kind(
        tx.type, tx.customer_or_supplier, tx.batch_no, tx.reason
    )


def _tx_counterparty(tx: InventoryTransaction) -> str:
    """对方单位：盘点/移动入库的字段里塞了批次与操作员，只取第一段。"""
    raw = (tx.customer_or_supplier or "").strip()
    if not raw:
        return ""
    if "|" in raw:
        return raw.split("|", 1)[0]
    if raw.startswith("退货回滚-"):
        return raw.split("-", 1)[1]
    return raw


_AUDIT_DETAIL_RE = re.compile(
    r"^Auditoría de inventario \(lote:(?P<batch>.+?)\): "
    r"(?P<counted>\d+) contados, (?P<changed>\d+) ajustados, "
    r"(?P<unchanged>\d+) sin diferencia, motivo:(?P<reason>.*?)"
    r"(?:, nota:(?P<notes>.*))?$",
    re.DOTALL,
)


def _parse_audit_log_details(details: str) -> dict:
    """从 STOCK_AUDIT 审计详情里解析盘点批次摘要；旧格式解析失败时保留原文。"""
    match = _AUDIT_DETAIL_RE.match(details or "")
    if not match:
        return {
            "batch_no": "",
            "counted_count": None,
            "changed_count": None,
            "unchanged_count": None,
            "reason": "",
            "notes": "",
        }
    return {
        "batch_no": match.group("batch") or "",
        "counted_count": int(match.group("counted")),
        "changed_count": int(match.group("changed")),
        "unchanged_count": int(match.group("unchanged")),
        "reason": (match.group("reason") or "").strip(),
        "notes": (match.group("notes") or "").strip(),
    }


@router.get("/api/inventory/audits")
def list_inventory_audits(
    start_date: str = Query("", description="YYYY-MM-DD"),
    end_date: str = Query("", description="YYYY-MM-DD"),
    limit: int = Query(20, ge=1, le=100),
    offset: int = Query(0, ge=0),
    session: Session = Depends(get_session),
    actor: Actor = Depends(RequireAnyPermission("transactions:history", "parts:stock_adjust")),
):
    """移动端盘点记录：按盘点批次返回审计摘要与对应的调整流水。"""
    start_day = end_day = None
    if start_date:
        try:
            start_day = parse_ve_date(start_date, "start_date")
        except ValueError:
            raise HTTPException(status_code=400, detail="start_date must be YYYY-MM-DD")
    if end_date:
        try:
            end_day = parse_ve_date(end_date, "end_date")
        except ValueError:
            raise HTTPException(status_code=400, detail="end_date must be YYYY-MM-DD")
    if start_day and end_day and start_day > end_day:
        raise HTTPException(status_code=400, detail="start_date must be <= end_date")

    clauses = [AuditLog.action == "STOCK_AUDIT"]
    if start_day:
        clauses.append(AuditLog.created_at >= f"{start_day.isoformat()} 00:00:00")
    if end_day:
        next_day = end_day + timedelta(days=1)
        clauses.append(AuditLog.created_at < f"{next_day.isoformat()} 00:00:00")

    total = int(
        session.exec(select(func.count()).select_from(AuditLog).where(*clauses)).one()
        or 0
    )
    logs = session.exec(
        select(AuditLog)
        .where(*clauses)
        .order_by(AuditLog.id.desc())
        .offset(offset)
        .limit(limit)
    ).all()

    parsed = [(_parse_audit_log_details(log.details), log) for log in logs]
    batch_nos = [meta["batch_no"] for meta, _log in parsed if meta["batch_no"]]
    lines_by_batch: dict[str, list[dict]] = {}
    if batch_nos:
        txs = session.exec(
            select(InventoryTransaction)
            .where(InventoryTransaction.batch_no.in_(tuple(batch_nos)))
            .order_by(InventoryTransaction.id.asc())
        ).all()
        for tx in txs:
            lines_by_batch.setdefault(tx.batch_no or "", []).append({
                "id": tx.id,
                "part_id": tx.part_id,
                "code": tx.part_code,
                "name": tx.part_name,
                "type": tx.type,
                "kind": _tx_kind(tx),
                "quantity": tx.quantity,
                "balance_after": tx.balance_after,
                "reason": tx.reason or "",
                "timestamp": tx.timestamp.strftime("%Y-%m-%d %H:%M:%S") if tx.timestamp else "",
            })

    items = []
    for meta, log in parsed:
        items.append({
            "id": log.id,
            "created_at": log.created_at,
            "username": log.username,
            "role": log.role,
            "details": log.details,
            **meta,
            "items": lines_by_batch.get(meta["batch_no"], []),
        })
    return {"total": total, "items": items}


@router.get("/api/inventory/transactions")
def list_inventory_transactions(
    start_date: str = Query("", description="YYYY-MM-DD"),
    end_date: str = Query("", description="YYYY-MM-DD"),
    kind: str = Query("all", description="all|in|out|adjust|refund"),
    q: str = Query("", description="编码 / 商品名 / 对方单位"),
    part_id: Optional[int] = Query(None),
    limit: int = Query(100, ge=1, le=500),
    offset: int = Query(0, ge=0),
    session: Session = Depends(get_session),
    # 4.12 #18 用户拍板：流水读取恢复 transactions:history。
    actor: Actor = Depends(RequirePermission("transactions:history")),
):
    from app.services.search import sql_words  # 局部导入：只有这个接口用得着
    use_regexp = session.get_bind().dialect.name == "postgresql"

    clauses = []
    start_day = end_day = None
    if start_date:
        try:
            start_day = parse_ve_date(start_date, "start_date")
        except ValueError:
            raise HTTPException(status_code=400, detail="start_date must be YYYY-MM-DD")
    if end_date:
        try:
            end_day = parse_ve_date(end_date, "end_date")
        except ValueError:
            raise HTTPException(status_code=400, detail="end_date must be YYYY-MM-DD")
    if start_day and end_day and start_day > end_day:
        raise HTTPException(status_code=400, detail="start_date must be <= end_date")
    # 营业日按 America/Caracas 切日，落库 timestamp 是 UTC naive。
    if start_day:
        clauses.append(
            InventoryTransaction.timestamp >= ve_day_start_utc(start_day)
        )
    if end_day:
        clauses.append(
            InventoryTransaction.timestamp < ve_day_end_utc(end_day)
        )
    if part_id:
        clauses.append(InventoryTransaction.part_id == part_id)
    if kind and kind != "all":
        wanted = _KIND_GROUPS.get(kind)
        if wanted is None:
            raise HTTPException(status_code=400, detail=f"Tipo de movimiento inválido: {kind}")
    else:
        wanted = None

    if q.strip():
        import re

        from sqlalchemy import or_
        # 与 sql_words 保持同一套归一：标点当分隔符，商品编码里的 "-" 要拆开，
        # 否则 "KDX-001" 会被当成一个词，匹配不到库里的 "kdx 001"。
        tokens = [
            piece
            for chunk in q.strip().lower().split()
            for piece in re.split(r"[^0-9a-záéíóúñü]+", chunk)
            if piece
        ]
        for token in tokens:
            clauses.append(
                or_(
                    sql_words(InventoryTransaction.part_code, use_regexp).like(f"%{token}%"),
                    sql_words(InventoryTransaction.part_name, use_regexp).like(f"%{token}%"),
                    sql_words(InventoryTransaction.customer_or_supplier, use_regexp).like(f"%{token}%"),
                    func.lower(func.coalesce(InventoryTransaction.batch_no, "")).like(f"%{token}%"),
                )
            )

    stmt = select(InventoryTransaction)
    count_stmt = select(func.count()).select_from(InventoryTransaction)
    if clauses:
        stmt = stmt.where(*clauses)
        count_stmt = count_stmt.where(*clauses)
    if wanted is not None:
        stmt = stmt.where(InventoryTransaction.kind.in_(tuple(wanted)))
        count_stmt = count_stmt.where(InventoryTransaction.kind.in_(tuple(wanted)))

    total = int(session.exec(count_stmt).one())
    page = list(
        session.exec(
            stmt.order_by(
                InventoryTransaction.timestamp.desc(),
                InventoryTransaction.id.desc(),
            )
            .offset(offset)
            .limit(limit)
        ).all()
    )
    show_cost = can_read_cost(actor)

    items = []
    for tx in page:
        item = {
            "id": tx.id,
            "timestamp": tx.timestamp.strftime("%Y-%m-%d %H:%M:%S") if tx.timestamp else "",
            "part_id": tx.part_id,
            "code": tx.part_code,
            "name": tx.part_name,
            "type": tx.type,
            "kind": _tx_kind(tx),
            "quantity": tx.quantity,
            "balance_after": tx.balance_after,
            "counterparty": _tx_counterparty(tx),
            "operator": tx.operator or "",
            "batch_no": tx.batch_no or "",
            "reason": tx.reason or "",
        }
        if show_cost:
            item["unit_price"] = tx.unit_price
            item["total_amount"] = tx.total_amount
        items.append(item)

    return {"total": total, "items": items, "can_view_cost": show_cost}
