"""库存仓库层统一服务（多店多仓 P1 底座）。

- `inventory_balances` 是库存唯一真源（按仓 qty / reserved_qty / avg_cost）；
- `Product.stock` 仅作「全司合计缓存」，所有写入都经本模块同步；
- 默认门店/仓库/账套在需要时幂等补齐，单店场景下所有业务自动落到默认仓；
- 可用量 = qty - reserved_qty，出库不得超可用量、不得为负。
"""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal, ROUND_HALF_UP
from typing import Optional

from fastapi import HTTPException
from sqlalchemy import func
from sqlalchemy.dialects import postgresql as pg_dialect
from sqlalchemy.dialects import sqlite as sqlite_dialect
from sqlmodel import Session, select

from app.models import InventoryBalance, Ledger, Product, Store, VENEZUELA_TZ, Warehouse
from app.services.quantity import qty as _qty

DEFAULT_STORE_CODE = "S01"
DEFAULT_STORE_NAME = "Tienda Principal"
DEFAULT_WAREHOUSE_CODE = "W-S01"
DEFAULT_WAREHOUSE_NAME = "Almacén Principal"
DEFAULT_STORE_LEDGER_CODE = "L-S01"
DEFAULT_HQ_LEDGER_CODE = "L-HQ"


def _now_str() -> str:
    return datetime.now(VENEZUELA_TZ).strftime("%Y-%m-%d %H:%M:%S")


def _dec(value) -> Decimal:
    try:
        return Decimal(str(value if value is not None else 0)).quantize(
            Decimal("0.0001"), rounding=ROUND_HALF_UP
        )
    except Exception:
        return Decimal("0.0000")


def _insert_default_row(session: Session, model, values: dict) -> None:
    """按 code 幂等插入默认上下文行，并发冲突由数据库 ON CONFLICT 吃掉。"""
    table = model.__table__
    dialect = session.get_bind().dialect.name
    if dialect == "postgresql":
        stmt = pg_dialect.insert(table).values(**values).on_conflict_do_nothing(
            index_elements=["code"]
        )
    elif dialect == "sqlite":
        stmt = sqlite_dialect.insert(table).values(**values).on_conflict_do_nothing(
            index_elements=["code"]
        )
    else:
        if session.exec(select(model).where(model.code == values["code"])).first() is None:
            session.add(model(**values))
    if dialect in ("postgresql", "sqlite"):
        session.execute(stmt)
    session.flush()


def ensure_default_context(session: Session) -> tuple[Store, Warehouse, Ledger]:
    """幂等补齐默认账套 / 门店 / 门店仓，并建立绑定关系。"""
    store_ledger = session.exec(
        select(Ledger).where(Ledger.code == DEFAULT_STORE_LEDGER_CODE)
    ).first()
    if store_ledger is None:
        _insert_default_row(
            session,
            Ledger,
            {
                "code": DEFAULT_STORE_LEDGER_CODE,
                "name": "Cuenta Tienda Principal",
                "kind": "STORE",
                "is_active": True,
                "created_at": _now_str(),
            },
        )
        store_ledger = session.exec(
            select(Ledger).where(Ledger.code == DEFAULT_STORE_LEDGER_CODE)
        ).first()

    hq_ledger = session.exec(
        select(Ledger).where(Ledger.code == DEFAULT_HQ_LEDGER_CODE)
    ).first()
    if hq_ledger is None:
        _insert_default_row(
            session,
            Ledger,
            {
                "code": DEFAULT_HQ_LEDGER_CODE,
                "name": "Cuenta Casa Matriz",
                "kind": "HQ",
                "is_active": True,
                "created_at": _now_str(),
            },
        )

    warehouse = session.exec(
        select(Warehouse).where(Warehouse.code == DEFAULT_WAREHOUSE_CODE)
    ).first()
    if warehouse is None:
        _insert_default_row(
            session,
            Warehouse,
            {
                "code": DEFAULT_WAREHOUSE_CODE,
                "name": DEFAULT_WAREHOUSE_NAME,
                "kind": "STORE",
                "ledger_id": store_ledger.id,
                "transit_target_warehouse_id": None,
                "is_active": True,
                "created_at": _now_str(),
            },
        )
        warehouse = session.exec(
            select(Warehouse).where(Warehouse.code == DEFAULT_WAREHOUSE_CODE)
        ).first()

    store = session.exec(select(Store).where(Store.code == DEFAULT_STORE_CODE)).first()
    if store is None:
        _insert_default_row(
            session,
            Store,
            {
                "code": DEFAULT_STORE_CODE,
                "name": DEFAULT_STORE_NAME,
                "rif": "",
                "address": "",
                "phone": "",
                "logo": "",
                "default_warehouse_id": warehouse.id,
                "ledger_id": store_ledger.id,
                "is_active": True,
                "created_at": _now_str(),
            },
        )
        store = session.exec(select(Store).where(Store.code == DEFAULT_STORE_CODE)).first()
    elif store.default_warehouse_id is None:
        store.default_warehouse_id = warehouse.id
        if store.ledger_id is None:
            store.ledger_id = store_ledger.id
        session.add(store)
        session.flush()
    return store, warehouse, store_ledger


def get_default_warehouse_id(session: Session) -> int:
    _store, warehouse, _ledger = ensure_default_context(session)
    return int(warehouse.id)


def get_or_create_balance(
    session: Session, product: Product, warehouse_id: Optional[int] = None
) -> InventoryBalance:
    """取某商品在某仓的余额；不存在时按商品现有缓存/成本惰性建行。"""
    if product.id is None:
        session.flush()
    wid = int(warehouse_id) if warehouse_id is not None else get_default_warehouse_id(session)
    balance = session.exec(
        select(InventoryBalance).where(
            InventoryBalance.product_id == product.id,
            InventoryBalance.warehouse_id == wid,
        )
    ).first()
    if balance is None:
        # 只有该商品完全没有仓余额时，才把 Product.stock 视为默认仓存量（兼容旧数据）；
        # 已有多仓余额时新仓从 0 开始，避免把全司合计复制到每个新仓。
        any_balance = session.exec(
            select(InventoryBalance.id).where(InventoryBalance.product_id == product.id)
        ).first()
        if any_balance is not None:
            initial_qty = Decimal("0")
        else:
            # 从数据库读最新缓存值：旧写入路径/并发事务可能已直接改了 products.stock。
            fresh_stock = session.exec(
                select(Product.stock).where(Product.id == product.id)
            ).first()
            initial_qty = _qty(fresh_stock if fresh_stock is not None else product.stock or 0)
        balance = InventoryBalance(
            product_id=product.id,
            warehouse_id=wid,
            qty=initial_qty,
            reserved_qty=Decimal("0"),
            avg_cost=_dec(product.cost_price or 0),
        )
        session.add(balance)
        session.flush()
    return balance


def create_initial_balance(
    session: Session,
    product: Product,
    quantity: Decimal,
    *,
    avg_cost: Decimal = Decimal("0"),
    warehouse_id: Optional[int] = None,
) -> InventoryBalance:
    """新建商品首次落库存：直接以指定数量/成本建余额（不从 Product.stock 继承）。"""
    if product.id is None:
        session.flush()
    wid = int(warehouse_id) if warehouse_id is not None else get_default_warehouse_id(session)
    balance = session.exec(
        select(InventoryBalance).where(
            InventoryBalance.product_id == product.id,
            InventoryBalance.warehouse_id == wid,
        )
    ).first()
    if balance is None:
        balance = InventoryBalance(
            product_id=product.id,
            warehouse_id=wid,
            qty=Decimal("0"),
            reserved_qty=Decimal("0"),
            avg_cost=Decimal("0"),
        )
        session.add(balance)
    balance.qty = _qty(quantity)
    balance.avg_cost = _dec(avg_cost)
    session.add(balance)
    session.flush()
    sync_product_stock(session, product)
    return balance


def sync_product_stock(session: Session, product: Product) -> Decimal:
    """把商品所有仓的 qty 合计写回 Product.stock 缓存。"""
    if product.id is None:
        return _qty(product.stock or 0)
    total = session.exec(
        select(func.coalesce(func.sum(InventoryBalance.qty), 0)).where(
            InventoryBalance.product_id == product.id
        )
    ).one()
    total_dec = _qty(total or 0)
    product.stock = total_dec
    session.add(product)
    return total_dec


def apply_balance_delta(
    session: Session,
    product: Product,
    *,
    delta: Optional[Decimal] = None,
    new_qty: Optional[Decimal] = None,
    warehouse_id: Optional[int] = None,
    check_available: bool = True,
    inbound_unit_cost: Optional[Decimal] = None,
    avg_cost: Optional[Decimal] = None,
    insufficient_detail=None,
) -> InventoryBalance:
    """在某个仓加减库存并同步 Product.stock。

    - 传 `new_qty` 时按「目标数量 - 当前余额」计算差额（盘点/覆盖式修改）；
    - `delta < 0` 且 `check_available` 时校验可用量（qty - reserved_qty）；
    - `inbound_unit_cost` 按移动加权更新该仓 avg_cost；`avg_cost` 直接设定新均价。
    """
    balance = get_or_create_balance(session, product, warehouse_id)
    current = _qty(balance.qty or 0)
    if new_qty is not None:
        target = _qty(new_qty)
        change = target - current
    else:
        change = _qty(delta or 0)
        target = current + change

    reserved = _qty(balance.reserved_qty or 0)
    if change < 0:
        if target < 0:
            if insufficient_detail is not None:
                raise HTTPException(status_code=400, detail=insufficient_detail)
            raise HTTPException(
                status_code=400,
                detail=f"Stock insuficiente: {product.code} (disponible {current - reserved})",
            )
        if check_available and -change > (current - reserved):
            if insufficient_detail is not None:
                raise HTTPException(status_code=400, detail=insufficient_detail)
            raise HTTPException(
                status_code=400,
                detail=f"Stock insuficiente: {product.code} (disponible {current - reserved})",
            )

    if avg_cost is not None:
        balance.avg_cost = _dec(avg_cost)
    if inbound_unit_cost is not None and change > 0:
        unit_cost = _dec(inbound_unit_cost)
        if current > 0:
            balance.avg_cost = _dec(
                (current * _dec(balance.avg_cost) + change * unit_cost) / (current + change)
            )
        else:
            balance.avg_cost = unit_cost

    balance.qty = target
    session.add(balance)
    session.flush()
    sync_product_stock(session, product)
    return balance


def reserve_inventory(
    session: Session, product: Product, warehouse_id: int, amount: Decimal
) -> InventoryBalance:
    """待发锁库：校验可用量后增加 reserved_qty，不改变 qty。"""
    need = _qty(amount)
    balance = get_or_create_balance(session, product, warehouse_id)
    available = _qty(balance.qty or 0) - _qty(balance.reserved_qty or 0)
    if need <= 0:
        raise HTTPException(status_code=400, detail="Cantidad de traslado inválida")
    if available < need:
        raise HTTPException(
            status_code=400,
            detail=f"Stock insuficiente: {product.code} (disponible {available})",
        )
    balance.reserved_qty = _qty(balance.reserved_qty or 0) + need
    session.add(balance)
    session.flush()
    return balance


def release_reserved(
    session: Session, product: Product, warehouse_id: int, amount: Decimal
) -> InventoryBalance:
    """释放待发锁库（取消/发出时调用），不会把 reserved_qty 减成负数。"""
    release = _qty(amount)
    balance = get_or_create_balance(session, product, warehouse_id)
    reserved = _qty(balance.reserved_qty or 0)
    balance.reserved_qty = max(Decimal("0.0000"), reserved - release)
    session.add(balance)
    session.flush()
    return balance


def transfer_between_warehouses(
    session: Session,
    product: Product,
    *,
    from_warehouse_id: int,
    to_warehouse_id: int,
    quantity: Decimal,
    check_available: bool = True,
) -> tuple[InventoryBalance, InventoryBalance]:
    """调拨（P3 使用）：按源仓均价平移数量，不产生损益。"""
    if from_warehouse_id == to_warehouse_id:
        raise ValueError("source and target warehouse must differ")
    qty_amount = _qty(quantity)
    if qty_amount <= 0:
        raise ValueError("quantity must be positive")
    source = get_or_create_balance(session, product, from_warehouse_id)
    if check_available:
        available = _qty(source.qty or 0) - _qty(source.reserved_qty or 0)
        if available < qty_amount:
            raise HTTPException(
                status_code=400,
                detail=f"Stock insuficiente: {product.code} (disponible {available})",
            )
    unit_cost = _dec(source.avg_cost or 0)
    source.qty = _qty(source.qty or 0) - qty_amount
    session.add(source)
    target = get_or_create_balance(session, product, to_warehouse_id)
    apply_balance_delta(
        session,
        product,
        delta=qty_amount,
        warehouse_id=to_warehouse_id,
        inbound_unit_cost=unit_cost,
    )
    return source, target


def assert_balances_match_product_stock(session: Session, product_id: Optional[int] = None) -> list[dict]:
    """守门校验：商品缓存 Product.stock 必须等于各仓 qty 合计；返回不一致明细。"""
    query = select(Product)
    if product_id is not None:
        query = query.where(Product.id == product_id)
    mismatches: list[dict] = []
    for product in session.exec(query).all():
        total = session.exec(
            select(func.coalesce(func.sum(InventoryBalance.qty), 0)).where(
                InventoryBalance.product_id == product.id
            )
        ).one()
        if _qty(total or 0) != _qty(product.stock or 0):
            mismatches.append(
                {
                    "product_id": product.id,
                    "code": product.code,
                    "product_stock": float(_qty(product.stock or 0)),
                    "balances_total": float(_qty(total or 0)),
                }
            )
    return mismatches