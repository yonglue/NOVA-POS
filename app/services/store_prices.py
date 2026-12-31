"""分店独立价目（store_prices）：每店一套四档价，未设置时回退商品基准价。"""

from __future__ import annotations

from datetime import datetime
from types import SimpleNamespace
from typing import Optional

from fastapi import HTTPException
from sqlmodel import Session, select

from app.models import Product, Store, StorePrice, VENEZUELA_TZ

PRICE_FIELDS = ("price", "mayorista_price", "mayor2_price", "mayor3_price")


def _now_str() -> str:
    return datetime.now(VENEZUELA_TZ).strftime("%Y-%m-%d %H:%M:%S")


def _get_store_or_404(session: Session, store_id: int) -> Store:
    store = session.get(Store, store_id)
    if store is None:
        raise HTTPException(status_code=404, detail="Tienda no encontrada")
    return store


def get_store_price_row(
    session: Session, store_id: Optional[int], product_id: Optional[int]
) -> Optional[StorePrice]:
    if not store_id or not product_id:
        return None
    return session.exec(
        select(StorePrice).where(
            StorePrice.store_id == store_id,
            StorePrice.product_id == product_id,
        )
    ).first()


def price_source(session: Session, store_id: Optional[int], product: Product):
    """返回用于 pick_catalog_price 的价源对象：有门店价用门店价，否则商品基准价。"""
    if store_id:
        row = get_store_price_row(session, store_id, product.id)
        if row is not None:
            return SimpleNamespace(
                price=row.price,
                mayorista_price=row.mayorista_price,
                mayor2_price=row.mayor2_price,
                mayor3_price=row.mayor3_price,
            )
    return product


def serialize_price_row(row: Optional[StorePrice], product: Product, store_id: int) -> dict:
    values = {
        field: float(getattr(row, field)) if row is not None else float(getattr(product, field) or 0)
        for field in PRICE_FIELDS
    }
    return {
        "store_id": store_id,
        "product_id": product.id,
        "code": product.code,
        "brand": product.brand,
        "name": product.name,
        "category": product.category,
        "is_custom": row is not None,
        "updated_at": row.updated_at if row is not None else "",
        **values,
    }


def list_store_prices(
    session: Session,
    store_id: int,
    *,
    search: str = "",
    limit: int = 200,
    offset: int = 0,
) -> dict:
    _get_store_or_404(session, store_id)
    query = select(Product).order_by(Product.code.asc(), Product.brand.asc())
    term = (search or "").strip()
    if term:
        pattern = f"%{term}%"
        query = query.where(
            (Product.code.ilike(pattern))
            | (Product.internal_code.ilike(pattern))
            | (Product.name.ilike(pattern))
        )
    products = list(session.exec(query.offset(max(0, offset)).limit(max(1, min(limit, 500)))).all())
    rows = {
        row.product_id: row
        for row in session.exec(
            select(StorePrice).where(
                StorePrice.store_id == store_id,
                StorePrice.product_id.in_([p.id for p in products]) if products else False,
            )
        ).all()
    } if products else {}
    return {
        "items": [serialize_price_row(rows.get(p.id), p, store_id) for p in products],
        "total": len(products),
    }


def upsert_store_prices(session: Session, store_id: int, items: list[dict]) -> dict:
    _get_store_or_404(session, store_id)
    updated = []
    for item in items or []:
        try:
            product_id = int(item.get("product_id"))
        except (TypeError, ValueError):
            raise HTTPException(status_code=400, detail="Producto inválido")
        product = session.get(Product, product_id)
        if product is None:
            raise HTTPException(status_code=404, detail=f"Producto {product_id} no encontrado")
        row = get_store_price_row(session, store_id, product_id)
        if row is None:
            row = StorePrice(
                store_id=store_id,
                product_id=product_id,
                price=float(product.price or 0),
                mayorista_price=float(product.mayorista_price or 0),
                mayor2_price=float(product.mayor2_price or 0),
                mayor3_price=float(product.mayor3_price or 0),
            )
        for field in PRICE_FIELDS:
            if field in item and item[field] is not None:
                try:
                    value = float(item[field])
                except (TypeError, ValueError):
                    raise HTTPException(status_code=400, detail=f"Precio inválido en {field}")
                if value < 0:
                    raise HTTPException(status_code=400, detail="El precio no puede ser negativo")
                setattr(row, field, value)
        row.updated_at = _now_str()
        session.add(row)
        updated.append(row)
    session.flush()
    return {"updated": len(updated)}


def copy_store_prices(
    session: Session,
    target_store_id: int,
    source_store_id: int,
    *,
    only_missing: bool = False,
) -> dict:
    if int(target_store_id) == int(source_store_id):
        raise HTTPException(status_code=400, detail="La tienda origen y destino deben ser distintas")
    _get_store_or_404(session, target_store_id)
    _get_store_or_404(session, source_store_id)
    source_rows = list(
        session.exec(select(StorePrice).where(StorePrice.store_id == source_store_id)).all()
    )
    target_existing = {
        row.product_id: row
        for row in session.exec(
            select(StorePrice).where(StorePrice.store_id == target_store_id)
        ).all()
    }
    copied = 0
    for src in source_rows:
        if only_missing and src.product_id in target_existing:
            continue
        row = target_existing.get(src.product_id)
        if row is None:
            row = StorePrice(store_id=target_store_id, product_id=src.product_id)
        for field in PRICE_FIELDS:
            setattr(row, field, getattr(src, field))
        row.updated_at = _now_str()
        session.add(row)
        copied += 1
    session.flush()
    return {"copied": copied}
