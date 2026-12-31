"""门店与仓库主数据（多店多仓 P2）。

- 门店（Store）：交易/税务主体，绑定唯一默认销售仓与一个门店账套；
- 仓库（Warehouse）：归公司所有，类型 STORE / HQ / REGION / TRANSIT；
- 新增门店 / 仓库受 License 数量上限约束（授权基础 entitlements）。
"""

from __future__ import annotations

import re
from datetime import datetime
from typing import Optional

from fastapi import HTTPException
from sqlalchemy import func
from sqlmodel import Session, select

from app.models import InventoryBalance, Ledger, Product, Store, VENEZUELA_TZ, Warehouse
from app.services import entitlements
from app.services.inventory_balance import ensure_default_context

_CODE_RE = re.compile(r"^[A-Z0-9][A-Z0-9_-]{0,23}$")
WAREHOUSE_KINDS = ("STORE", "HQ", "REGION", "TRANSIT")


def _now_str() -> str:
    return datetime.now(VENEZUELA_TZ).strftime("%Y-%m-%d %H:%M:%S")


def normalize_code(raw: str, *, field: str = "Código") -> str:
    code = (raw or "").strip().upper()
    if not _CODE_RE.match(code):
        raise HTTPException(
            status_code=400,
            detail=f"{field} inválido: use letras mayúsculas, números, guion o guion bajo (máx. 24).",
        )
    return code


def _get_store_or_404(session: Session, store_id: int) -> Store:
    row = session.get(Store, store_id)
    if row is None:
        raise HTTPException(status_code=404, detail="Tienda no encontrada")
    return row


def _get_warehouse_or_404(session: Session, warehouse_id: int) -> Warehouse:
    row = session.get(Warehouse, warehouse_id)
    if row is None:
        raise HTTPException(status_code=404, detail="Almacén no encontrado")
    return row


def _warehouse_bound_to_other_store(
    session: Session, warehouse_id: int, *, exclude_store_id: int | None = None
) -> Optional[Store]:
    query = select(Store).where(Store.default_warehouse_id == warehouse_id)
    if exclude_store_id is not None:
        query = query.where(Store.id != exclude_store_id)
    return session.exec(query).first()


def _store_dict(session: Session, store: Store) -> dict:
    warehouse = (
        session.get(Warehouse, store.default_warehouse_id)
        if store.default_warehouse_id
        else None
    )
    ledger = session.get(Ledger, store.ledger_id) if store.ledger_id else None
    return {
        "id": store.id,
        "code": store.code,
        "name": store.name,
        "rif": store.rif,
        "address": store.address,
        "phone": store.phone,
        "logo": store.logo,
        "default_warehouse_id": store.default_warehouse_id,
        "default_warehouse_code": warehouse.code if warehouse else "",
        "default_warehouse_name": warehouse.name if warehouse else "",
        "ledger_id": store.ledger_id,
        "ledger_code": ledger.code if ledger else "",
        "ledger_name": ledger.name if ledger else "",
        "is_active": store.is_active,
        "created_at": store.created_at,
    }


def _warehouse_dict(session: Session, row: Warehouse, store: Optional[Store]) -> dict:
    ledger = session.get(Ledger, row.ledger_id) if row.ledger_id else None
    target = (
        session.get(Warehouse, row.transit_target_warehouse_id)
        if row.transit_target_warehouse_id
        else None
    )
    return {
        "id": row.id,
        "code": row.code,
        "name": row.name,
        "kind": row.kind,
        "ledger_id": row.ledger_id,
        "ledger_code": ledger.code if ledger else "",
        "ledger_name": ledger.name if ledger else "",
        "transit_target_warehouse_id": row.transit_target_warehouse_id,
        "transit_target_code": target.code if target else "",
        "bound_store_id": store.id if store else None,
        "bound_store_code": store.code if store else "",
        "bound_store_name": store.name if store else "",
        "is_active": row.is_active,
        "created_at": row.created_at,
    }


def list_stores(session: Session, *, include_inactive: bool = False) -> list[dict]:
    ensure_default_context(session)
    query = select(Store).order_by(Store.code.asc())
    if not include_inactive:
        query = query.where(Store.is_active == True)  # noqa: E712
    return [_store_dict(session, row) for row in session.exec(query).all()]


def list_warehouses(session: Session, *, include_inactive: bool = False) -> list[dict]:
    ensure_default_context(session)
    query = select(Warehouse).order_by(Warehouse.kind.asc(), Warehouse.code.asc())
    if not include_inactive:
        query = query.where(Warehouse.is_active == True)  # noqa: E712
    rows = list(session.exec(query).all())
    bindings: dict[int, Store] = {}
    for store in session.exec(
        select(Store).where(Store.default_warehouse_id.is_not(None))  # type: ignore[union-attr]
    ).all():
        bindings[store.default_warehouse_id] = store
    return [_warehouse_dict(session, row, bindings.get(row.id)) for row in rows]


def create_store(
    session: Session,
    *,
    code: str,
    name: str,
    rif: str = "",
    address: str = "",
    phone: str = "",
    logo: str = "",
    default_warehouse_id: Optional[int] = None,
    ledger_id: Optional[int] = None,
) -> dict:
    ensure_default_context(session)
    code = normalize_code(code, field="Código de tienda")
    clean_name = (name or "").strip()
    if not clean_name:
        raise HTTPException(status_code=400, detail="El nombre de la tienda es obligatorio")
    if session.exec(select(Store).where(Store.code == code)).first() is not None:
        raise HTTPException(status_code=409, detail=f"Ya existe una tienda con código {code}")

    # 授权功能与门店数限制（默认门店 S01 已计入总数）
    entitlements.require_feature(entitlements.FEATURE_MULTI_STORE)
    entitlements.assert_store_capacity(session)

    if default_warehouse_id is not None:
        warehouse = _get_warehouse_or_404(session, default_warehouse_id)
        if not warehouse.is_active:
            raise HTTPException(status_code=400, detail="El almacén seleccionado está inactivo")
        if warehouse.kind != "STORE":
            raise HTTPException(
                status_code=400,
                detail="Solo un almacén de tipo STORE puede ser almacén de venta de una tienda",
            )
        if _warehouse_bound_to_other_store(session, warehouse.id) is not None:
            raise HTTPException(status_code=409, detail="Ese almacén ya está vinculado a otra tienda")
        if ledger_id is not None and warehouse.ledger_id and ledger_id != warehouse.ledger_id:
            raise HTTPException(
                status_code=400, detail="El almacén y la tienda deben usar el mismo libro contable"
            )
        resolved_ledger_id = ledger_id or warehouse.ledger_id
    else:
        # 一店一仓：自动为新门店创建独立账套 + 门店仓
        ledger_code = f"L-{code}"
        if session.exec(select(Ledger).where(Ledger.code == ledger_code)).first() is not None:
            raise HTTPException(status_code=409, detail=f"El libro contable {ledger_code} ya existe")
        warehouse_code = f"W-{code}"
        if session.exec(select(Warehouse).where(Warehouse.code == warehouse_code)).first() is not None:
            raise HTTPException(status_code=409, detail=f"El almacén {warehouse_code} ya existe")
        entitlements.assert_warehouse_capacity(session)
        ledger = Ledger(
            code=ledger_code,
            name=f"Cuenta {clean_name}",
            kind="STORE",
            is_active=True,
            created_at=_now_str(),
        )
        session.add(ledger)
        session.flush()
        warehouse = Warehouse(
            code=warehouse_code,
            name=f"Almacén {clean_name}",
            kind="STORE",
            ledger_id=ledger.id,
            is_active=True,
            created_at=_now_str(),
        )
        session.add(warehouse)
        session.flush()
        resolved_ledger_id = ledger.id

    store = Store(
        code=code,
        name=clean_name,
        rif=(rif or "").strip(),
        address=(address or "").strip(),
        phone=(phone or "").strip(),
        logo=(logo or "").strip(),
        default_warehouse_id=warehouse.id,
        ledger_id=resolved_ledger_id or warehouse.ledger_id,
        is_active=True,
        created_at=_now_str(),
    )
    session.add(store)
    session.flush()
    return _store_dict(session, store)


def update_store(session: Session, store_id: int, changes: dict) -> dict:
    store = _get_store_or_404(session, store_id)
    for field in ("name", "rif", "address", "phone", "logo"):
        if field in changes and changes[field] is not None:
            value = str(changes[field]).strip()
            if field == "name" and not value:
                raise HTTPException(status_code=400, detail="El nombre de la tienda es obligatorio")
            setattr(store, field, value)
    if changes.get("default_warehouse_id") is not None:
        warehouse = _get_warehouse_or_404(session, int(changes["default_warehouse_id"]))
        if not warehouse.is_active:
            raise HTTPException(status_code=400, detail="El almacén seleccionado está inactivo")
        if warehouse.kind != "STORE":
            raise HTTPException(
                status_code=400,
                detail="Solo un almacén de tipo STORE puede ser almacén de venta de una tienda",
            )
        other = _warehouse_bound_to_other_store(
            session, warehouse.id, exclude_store_id=store.id
        )
        if other is not None:
            raise HTTPException(status_code=409, detail="Ese almacén ya está vinculado a otra tienda")
        store.default_warehouse_id = warehouse.id
        if warehouse.ledger_id:
            store.ledger_id = warehouse.ledger_id
    if "is_active" in changes and changes["is_active"] is not None:
        new_active = bool(changes["is_active"])
        if not new_active:
            if session.exec(
                select(func.count()).select_from(Store).where(
                    Store.is_active == True, Store.id != store.id  # noqa: E712
                )
            ).one() == 0:
                raise HTTPException(status_code=400, detail="No se puede desactivar la última tienda activa")
        store.is_active = new_active
    session.add(store)
    session.flush()
    return _store_dict(session, store)


def create_warehouse(
    session: Session,
    *,
    code: str,
    name: str,
    kind: str = "HQ",
    ledger_id: Optional[int] = None,
    transit_target_warehouse_id: Optional[int] = None,
) -> dict:
    _default_store, _default_warehouse, _ledger = ensure_default_context(session)
    code = normalize_code(code, field="Código de almacén")
    clean_name = (name or "").strip()
    if not clean_name:
        raise HTTPException(status_code=400, detail="El nombre del almacén es obligatorio")
    kind = (kind or "HQ").strip().upper()
    if kind not in WAREHOUSE_KINDS:
        raise HTTPException(
            status_code=400,
            detail="Tipo de almacén inválido (STORE / HQ / REGION / TRANSIT)",
        )
    if session.exec(select(Warehouse).where(Warehouse.code == code)).first() is not None:
        raise HTTPException(status_code=409, detail=f"Ya existe un almacén con código {code}")

    entitlements.require_feature(entitlements.FEATURE_MULTI_STORE)
    entitlements.assert_warehouse_capacity(session)

    resolved_ledger_id = ledger_id
    if resolved_ledger_id is not None:
        if session.get(Ledger, resolved_ledger_id) is None:
            raise HTTPException(status_code=404, detail="Libro contable no encontrado")
    else:
        hq_ledger = session.exec(
            select(Ledger).where(Ledger.kind == "HQ").order_by(Ledger.id.asc())
        ).first()
        if hq_ledger is None:
            raise HTTPException(status_code=400, detail="No hay libro contable de casa matriz")
        resolved_ledger_id = hq_ledger.id

    target = None
    if kind == "TRANSIT":
        if transit_target_warehouse_id is None:
            raise HTTPException(
                status_code=400,
                detail="Un almacén en tránsito debe indicar su almacén destino",
            )
        target = _get_warehouse_or_404(session, int(transit_target_warehouse_id))
        if target.kind == "TRANSIT":
            raise HTTPException(status_code=400, detail="El almacén destino no puede estar en tránsito")
        if not target.is_active:
            raise HTTPException(status_code=400, detail="El almacén destino está inactivo")

    row = Warehouse(
        code=code,
        name=clean_name,
        kind=kind,
        ledger_id=resolved_ledger_id,
        transit_target_warehouse_id=target.id if target else None,
        is_active=True,
        created_at=_now_str(),
    )
    session.add(row)
    session.flush()
    return _warehouse_dict(session, row, None)


def update_warehouse(session: Session, warehouse_id: int, changes: dict) -> dict:
    row = _get_warehouse_or_404(session, warehouse_id)
    if changes.get("name") is not None:
        value = str(changes["name"]).strip()
        if not value:
            raise HTTPException(status_code=400, detail="El nombre del almacén es obligatorio")
        row.name = value
    if changes.get("ledger_id") is not None:
        if session.get(Ledger, int(changes["ledger_id"])) is None:
            raise HTTPException(status_code=404, detail="Libro contable no encontrado")
        row.ledger_id = int(changes["ledger_id"])
    if changes.get("transit_target_warehouse_id") is not None and row.kind == "TRANSIT":
        target = _get_warehouse_or_404(session, int(changes["transit_target_warehouse_id"]))
        if target.id == row.id or target.kind == "TRANSIT":
            raise HTTPException(status_code=400, detail="Almacén destino inválido")
        row.transit_target_warehouse_id = target.id
    if changes.get("is_active") is not None:
        new_active = bool(changes["is_active"])
        if not new_active:
            store = _warehouse_bound_to_other_store(session, row.id)
            if store is not None and store.is_active:
                raise HTTPException(
                    status_code=409,
                    detail=f"El almacén está vinculado a la tienda {store.code}; desvincúlelo primero",
                )
            pending = session.exec(
                select(func.count()).select_from(InventoryBalance).where(
                    InventoryBalance.warehouse_id == row.id,
                    InventoryBalance.qty != 0,
                )
            ).one()
            if pending:
                raise HTTPException(
                    status_code=409,
                    detail="El almacén tiene existencias; no se puede desactivar",
                )
        row.is_active = new_active
    session.add(row)
    session.flush()
    binding = _warehouse_bound_to_other_store(session, row.id)
    return _warehouse_dict(session, row, binding)

def warehouse_overview(session: Session) -> dict[int, dict]:
    """每个仓库的在库 SKU 数、总件数与按售价计算的库存货值。"""
    balances = session.exec(
        select(InventoryBalance).where(InventoryBalance.qty > 0)  # type: ignore[operator]
    ).all()
    product_ids = {b.product_id for b in balances}
    products = {}
    if product_ids:
        for product in session.exec(select(Product).where(Product.id.in_(product_ids))).all():  # type: ignore[attr-defined]
            products[product.id] = product
    stats: dict[int, dict] = {}
    for b in balances:
        item = stats.setdefault(b.warehouse_id, {"sku_count": 0, "units": 0.0, "value_usd": 0.0})
        qty = float(b.qty or 0)
        product = products.get(b.product_id)
        price = float(getattr(product, "price", 0) or 0)
        item["sku_count"] += 1
        item["units"] += qty
        item["value_usd"] += qty * price
    return stats
