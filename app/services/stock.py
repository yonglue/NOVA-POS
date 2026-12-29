"""库存写入统一服务。

批量出入库、手工单笔登记、盘点调整都必须走这里：
- 同一事务内按商品主键排序锁行，锁内读库存、算余额、写流水；
- 负库存统一在落库前拒绝；
- `balance_after` / `operator` / `batch_no` / `kind` 由同一条路径生成；
- 每条流水同事务写 `UPDATE_STOCK` 审计，失败一起回滚。

调用方只负责幂等键、批次号和业务汇总日志，不自行改 `Product.stock`。
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from datetime import datetime, timezone
from decimal import Decimal, ROUND_HALF_UP
from typing import Optional

from fastapi import HTTPException
from sqlmodel import Session, select

from app.i18n import t
from app.models import InventoryTransaction, Product
from app.services.audit import audit_detail, log_action
from app.services.inventory_kind import classify_inventory_kind
from app.services.inventory_balance import (
    apply_balance_delta,
    get_default_warehouse_id,
    get_or_create_balance,
)
from app.services.quantity import (
    assert_qty_for_unit,
    format_qty,
    qty,
    qty_is_integral,
    unit_allows_decimal_map,
)


@dataclass(frozen=True)
class StockLine:
    """一条待执行的库存变动。

    - 普通出入库：传 `quantity` + `direction`（IN/OUT）；
    - 盘点：传 `target_stock`，可选 `expected_stock` 做锁内一致性复核。
    """

    part_id: int
    quantity: Decimal = Decimal("0")
    direction: str = "IN"
    unit: str = "base"
    unit_price: float = 0.0
    customer_or_supplier: str = ""
    tx_type: Optional[str] = None
    batch_no: Optional[str] = None
    reason: Optional[str] = None
    authorized_by: Optional[str] = None
    target_stock: Optional[Decimal] = None
    expected_stock: Optional[Decimal] = None
    audit_label: str = "Movimiento de inventario"
    audit_action: str = "UPDATE_STOCK"
    timestamp: Optional[datetime] = None


@dataclass
class StockApplyResult:
    transactions: list[InventoryTransaction] = field(default_factory=list)
    stock_by_part: dict[int, Decimal] = field(default_factory=dict)


def _money_total(quantity: Decimal, unit_price: float) -> float:
    total = Decimal(str(unit_price)) * Decimal(str(quantity))
    return float(total.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))


def _lock_parts(
    session: Session,
    part_ids: set[int],
    *,
    require_active: bool,
) -> dict[int, Product]:
    """按主键升序锁行，避免多商品批次互相等待形成死锁。"""
    parts = session.exec(
        select(Product)
        .where(Product.id.in_(part_ids))
        .order_by(Product.id)
        .with_for_update()
        .execution_options(populate_existing=True)
    ).all()
    parts_by_id = {part.id: part for part in parts}
    missing = sorted(part_ids - set(parts_by_id))
    if missing:
        detail = f"Producto no encontrado: {', '.join(map(str, missing))}"
        raise HTTPException(status_code=404, detail=detail)
    if require_active:
        inactive = sorted(
            (part for part in parts if not part.is_active),
            key=lambda part: part.id,
        )
        if inactive:
            codes = ", ".join(part.code for part in inactive[:10])
            raise HTTPException(
                status_code=409,
                detail={
                    "code": "PART_ARCHIVED",
                    "message": t("PART_ARCHIVED", code=codes),
                },
            )
    return parts_by_id


def _validate_line(line: StockLine) -> None:
    if line.target_stock is not None:
        target = qty(line.target_stock)
        if target < 0:
            raise HTTPException(
                status_code=400,
                detail=t("PART_AUDIT_QTY_NEGATIVE", part_id=line.part_id),
            )
        if line.expected_stock is not None:
            qty(line.expected_stock)
        return
    if line.direction not in ("IN", "OUT"):
        raise HTTPException(status_code=400, detail="direction must be IN or OUT")
    if qty(line.quantity) <= 0:
        raise HTTPException(status_code=400, detail="quantity must be positive")
    if line.unit not in ("base", "packaging"):
        raise HTTPException(status_code=400, detail="unit must be base or packaging")
    if not math.isfinite(line.unit_price) or line.unit_price < 0:
        raise HTTPException(status_code=400, detail="unit_price must be non-negative")


def apply_stock_lines(
    session: Session,
    *,
    actor,
    lines: list[StockLine],
    require_active: bool = False,
    warehouse_id: int | None = None,
) -> StockApplyResult:
    """锁行、校验、改库存、写流水与审计；不提交事务。"""
    if not lines:
        raise HTTPException(status_code=400, detail="items must not be empty")

    for line in lines:
        _validate_line(line)

    part_ids = {line.part_id for line in lines}
    parts_by_id = _lock_parts(session, part_ids, require_active=require_active)

    unit_map = unit_allows_decimal_map(session)
    warehouse_id = int(warehouse_id) if warehouse_id is not None else get_default_warehouse_id(session)
    balances = {
        part_id: get_or_create_balance(session, part, warehouse_id)
        for part_id, part in parts_by_id.items()
    }
    running = {part_id: qty(bal.qty or 0) for part_id, bal in balances.items()}
    reserved = {part_id: qty(bal.reserved_qty or 0) for part_id, bal in balances.items()}
    planned: list[tuple[StockLine, Product, Decimal, Decimal, Decimal, str]] = []
    conflicts: list[dict] = []
    insufficient: list[str] = []

    for line in lines:
        part = parts_by_id[line.part_id]
        old_stock = running[line.part_id]

        # 小数单位规则只能在锁到商品后校验；不能只信客户端传上来的单位。
        if line.target_stock is not None:
            assert_qty_for_unit(
                session,
                line.target_stock,
                part.base_unit,
                field="stock",
                allow_zero=True,
                unit_map=unit_map,
            )
            if line.expected_stock is not None:
                assert_qty_for_unit(
                    session,
                    line.expected_stock,
                    part.base_unit,
                    field="expected_stock",
                    allow_zero=True,
                    unit_map=unit_map,
                )
            if line.expected_stock is not None and old_stock != qty(line.expected_stock):
                # 409 的 detail 会直接进 JSON 响应：Decimal 无法序列化，
                # 必须转 float，否则并发冲突会被吞成 500。
                conflicts.append({
                    "part_id": part.id,
                    "code": part.code,
                    "name": part.name,
                    "expected_stock": float(line.expected_stock),
                    "current_stock": float(old_stock),
                })
                continue
            new_stock = qty(line.target_stock)
            delta = new_stock - old_stock
            tx_type = "IN" if delta > 0 else "OUT"
            quantity = abs(delta)
        else:
            quantity = qty(line.quantity)
            if line.unit == "packaging":
                if not qty_is_integral(quantity):
                    raise HTTPException(
                        status_code=422,
                        detail={
                            "code": "PACKAGING_QTY_INTEGER_REQUIRED",
                            "message": "El empaque solo admite cantidades enteras.",
                            "quantity": format_qty(quantity),
                        },
                    )
                if part.packaging_qty <= 0:
                    raise HTTPException(
                        status_code=400,
                        detail=f"invalid packaging quantity for part_id {line.part_id}",
                    )
                quantity *= Decimal(part.packaging_qty)
            else:
                assert_qty_for_unit(
                    session,
                    quantity,
                    part.base_unit,
                    field="quantity",
                    unit_map=unit_map,
                )
            delta = quantity if line.direction == "IN" else -quantity
            new_stock = old_stock + delta
            tx_type = line.tx_type or line.direction

        # 按仓可用量校验：不得为负，也不得把已被锁定的库存卖/调出去。
        if new_stock < 0 or (delta < 0 and new_stock < reserved[line.part_id]):
            available = old_stock - reserved[line.part_id]
            insufficient.append(
                f"{part.code}: {format_qty(available)} < {format_qty(abs(delta))}"
            )
            continue

        # 盘点改到当前值：没有差异就不写流水。
        if line.target_stock is not None and delta == 0:
            continue

        running[line.part_id] = new_stock
        planned.append((line, part, old_stock, new_stock, quantity, tx_type))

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

    if insufficient:
        message = t("TX_STOCK_INSUFFICIENT")
        raise HTTPException(
            status_code=400,
            detail=f"{message} ({'; '.join(insufficient)})",
        )

    result = StockApplyResult()
    for line, part, old_stock, new_stock, quantity, tx_type in planned:
        balance = apply_balance_delta(
            session,
            part,
            new_qty=new_stock,
            warehouse_id=warehouse_id,
            check_available=False,
        )
        new_stock = qty(balance.qty or 0)

        total_amount = _money_total(quantity, line.unit_price)
        customer_or_supplier = (line.customer_or_supplier or "").strip()
        reason = (line.reason or "").strip() or None
        kind = classify_inventory_kind(
            tx_type, customer_or_supplier, line.batch_no, reason
        )
        tx = InventoryTransaction(
            part_id=part.id,
            part_code=part.code,
            part_name=part.name,
            type=tx_type,
            kind=kind,
            quantity=quantity,
            balance_after=new_stock,
            unit_price=line.unit_price,
            total_amount=total_amount,
            customer_or_supplier=customer_or_supplier,
            operator=actor.username,
            batch_no=line.batch_no,
            reason=reason,
            authorized_by=line.authorized_by,
            warehouse_id=warehouse_id,
            timestamp=line.timestamp
            or datetime.now(timezone.utc).replace(tzinfo=None),
        )
        session.add(tx)

        detail_template = (
            "{label_i18n}: {name} (Código:{code}) "
            "stock anterior:{old} -> stock nuevo:{new} "
            "(tipo: {tx_type}, cantidad: {qty})"
        )
        if reason:
            detail_template += ", motivo:{reason}"
        log_action(
            session=session,
            username=actor.username,
            role=actor.role,
            action=line.audit_action,
            details=audit_detail(
                detail_template,
                label_i18n=line.audit_label,
                name=part.name,
                code=part.code,
                old=format_qty(old_stock),
                new=format_qty(new_stock),
                tx_type=tx_type,
                qty=format_qty(quantity),
                reason=reason or "",
            ),
        )

        result.transactions.append(tx)
        result.stock_by_part[part.id] = new_stock

    # 保证调用方在 commit 前能拿到 id；log_action 已 flush，这里兜底。
    session.flush()
    return result
