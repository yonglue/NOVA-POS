"""商品批量调价与调价历史。

调价规则是纯函数（`compute_new_price`），路由只负责选品、落库和审计；
历史记录写入 `PriceAdjustmentLog`，便于事后核对。
"""

from __future__ import annotations

import json
import math
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel
from sqlalchemy import and_
from sqlmodel import Session, select

from app.database import get_session
from app.deps import Actor, RequirePermission
from app.models import PriceAdjustmentLog, Product
from app.services.audit import audit_detail, log_action
from app.services.search import search_clauses


router = APIRouter(tags=["商品"])


class BatchPricePayload(BaseModel):
    custom_prices: Optional[dict[str, float]] = None
    part_ids: Optional[List[int]] = None
    category: Optional[str] = None
    brand: Optional[str] = None
    search: Optional[str] = None
    type: Optional[str] = None  # 已改为可选
    value: Optional[float] = 0.0  # 已改为可选


def compute_new_price(old_price: float, kind: Optional[str], value: float) -> float:
    """按调价类型算出新价，最低 0，保留 2 位。"""
    if kind == "percent":
        return round(max(0.0, old_price * (1 + (value or 0) / 100)), 2)
    return round(max(0.0, old_price + (value or 0)), 2)


@router.post("/api/parts/batch-price")
def update_batch_price(
    payload: BatchPricePayload,
    session: Session = Depends(get_session),
    actor: Actor = Depends(RequirePermission("parts:manage")),
):
    # 防呆校验：如果没有传 custom_prices，且没有传调价类型/数值，直接拦截
    if not payload.custom_prices and (not payload.type or payload.value is None or payload.value == 0):
        raise HTTPException(
            status_code=400,
            detail="Faltan parámetros: debe enviar custom_prices o un ajuste de type/value",
        )
    if not payload.custom_prices and payload.type not in ("percent", "fixed"):
        raise HTTPException(status_code=400, detail="type must be percent or fixed")
    if not payload.custom_prices and not math.isfinite(float(payload.value or 0)):
        raise HTTPException(status_code=400, detail="El valor de ajuste debe ser un número finito")

    query = select(Product).where(Product.is_active == True)  # noqa: E712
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
            price_val = float(raw_price)
            if not math.isfinite(price_val) or price_val < 0:
                raise HTTPException(
                    status_code=400,
                    detail="El precio personalizado debe ser un número finito mayor o igual a 0",
                )
            new_price = round(price_val, 2)
        else:
            new_price = compute_new_price(old_price, payload.type, payload.value or 0)

        if abs(new_price - old_price) < 0.000001:
            continue

        part.price = new_price
        session.add(part)
        details_arr.append({
            "code": part.code,
            "name": part.name,
            "old_price": old_price,
            "new_price": part.price,
        })

    if not details_arr:
        return {"status": "success", "updated": 0}

    # 记录专门的价格调整日志
    log = PriceAdjustmentLog(
        operator=actor.username,
        adjustment_type=payload.type or "custom",
        adjustment_value=float(payload.value or 0.0),
        affected_count=len(details_arr),
        filter_summary=(
            f"Cat: {payload.category or 'ALL'} | Brand: {payload.brand or 'ALL'} | "
            f"Search: {payload.search or 'None'}"
        ),
        details=json.dumps(details_arr),
    )
    session.add(log)
    log_action(
        session=session,
        username=actor.username,
        role=actor.role,
        action="BATCH_PRICE_UPDATE",
        details=(
            audit_detail(
                'Ajuste masivo de precios: {details_arr_len} productos actualizados (Tipo: {v}, Valor: {v2})',
                details_arr_len=len(details_arr),
                v=payload.type or 'custom',
                v2=float(payload.value or 0.0),
            )
        ),
    )
    session.commit()

    return {"status": "success", "updated": len(details_arr)}


@router.get("/api/parts/price-history")
def get_price_history(
    limit: int = Query(50, ge=1, le=500),
    session: Session = Depends(get_session),
    actor: Actor = Depends(RequirePermission("parts:view")),
):
    query = select(PriceAdjustmentLog).order_by(PriceAdjustmentLog.id.desc()).limit(limit)
    return session.exec(query).all()
