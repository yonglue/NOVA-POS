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
from app.services.audit import log_action
from app.services.inventory_kind import classify_inventory_kind


@dataclass(frozen=True)
class StockLine:
    """一条待执行的库存变动。

    - 普通出入库：传 `quantity` + `direction`（IN/OUT）；
    - 盘点：传 `target_stock`，可选 `expected_stock` 做锁内一致性复核。
    """

    part_id: int
    quantity: int = 0
    direction: str = "IN"
    unit: str = "base"
    unit_price: float = 0.0
    customer_or_supplier: str = ""
    tx_type: Optional[str] = None
    batch_no: Optional[str] = None
    reason: Optional[str] = None
    authorized_by: Optional[str] = None
    target_stock: Optional[int] = None
    expected_stock: Optional[int] = None
    audit_label: str = "Movimiento de inventario"
    audit_action: str = "UPDATE_STOCK"
    timestamp: Optional[datetime] = None


@dataclass
class StockApplyResult:
    transactions: list[InventoryTransaction] = field(default_factory=list)
    stock_by_part: dict[int, int] = field(default_factory=dict)


def _money_total(quantity: int, unit_price: float) -> float:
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
            oems = ", ".join(part.oem for part in inactive[:10])
            raise HTTPException(
                status_code=409,
                detail={
                    "code": "PART_ARCHIVED",
                    "message": t("PART_ARCHIVED", oem=oems),
                },
            )
    return parts_by_id


def _validate_line(line: StockLine) -> None:
    if line.target_stock is not None:
        if line.target_stock < 0:
            raise HTTPException(
                status_code=400,
                detail=t("PART_AUDIT_QTY_NEGATIVE", part_id=line.part_id),
            )
        return
    if line.direction not in ("IN", "OUT"):
        raise HTTPException(status_code=400, detail="direction must be IN or OUT")
    if line.quantity <= 0:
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
) -> StockApplyResult:
    """锁行、校验、改库存、写流水与审计；不提交事务。"""
    if not lines:
        raise HTTPException(status_code=400, detail="items must not be empty")

    for line in lines:
        _validate_line(line)

    part_ids = {line.part_id for line in lines}
    parts_by_id = _lock_parts(session, part_ids, require_active=require_active)

    running = {part_id: part.stock for part_id, part in parts_by_id.items()}
    planned: list[tuple[StockLine, Product, int, int, int, str]] = []
    conflicts: list[dict] = []
    insufficient: list[str] = []

    for line in lines:
        part = parts_by_id[line.part_id]
        old_stock = running[line.part_id]

        if line.target_stock is not None:
            if line.expected_stock is not None and old_stock != line.expected_stock:
                conflicts.append({
                    "part_id": part.id,
                    "oem": part.oem,
                    "name": part.name,
                    "expected_stock": line.expected_stock,
                    "current_stock": old_stock,
                })
                continue
            new_stock = line.target_stock
            delta = new_stock - old_stock
            tx_type = "IN" if delta > 0 else "OUT"
            quantity = abs(delta)
        else:
            quantity = line.quantity
            if line.unit == "packaging":
                if part.packaging_qty <= 0:
                    raise HTTPException(
                        status_code=400,
                        detail=f"invalid packaging quantity for part_id {line.part_id}",
                    )
                quantity *= part.packaging_qty
            delta = quantity if line.direction == "IN" else -quantity
            new_stock = old_stock + delta
            tx_type = line.tx_type or line.direction

        if new_stock < 0:
            insufficient.append(
                f"{part.oem}: {old_stock} < {abs(delta)}"
            )
            continue

        # 盘点改到当前值：没有差异就不写流水。
        if line.target_stock is not None and delta == 0:
            continue

        running[line.part_id] = new_stock
        planned.append((line, part, old_stock, new_stock, quantity, tx_type))

    if conflicts:
        names = "；".join(
            f"{c['oem']} {c['expected_stock']}→{c['current_stock']}"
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
        part.stock = new_stock
        session.add(part)

        total_amount = _money_total(quantity, line.unit_price)
        customer_or_supplier = (line.customer_or_supplier or "").strip()
        reason = (line.reason or "").strip() or None
        kind = classify_inventory_kind(
            tx_type, customer_or_supplier, line.batch_no, reason
        )
        tx = InventoryTransaction(
            part_id=part.id,
            part_oem=part.oem,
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
            timestamp=line.timestamp
            or datetime.now(timezone.utc).replace(tzinfo=None),
        )
        session.add(tx)

        detail = (
            f"{line.audit_label}: {part.name} (OEM:{part.oem}) "
            f"stock anterior:{old_stock} -> stock nuevo:{new_stock} "
            f"(tipo: {tx_type}, cantidad: {quantity})"
        )
        if reason:
            detail += f", motivo:{reason}"
        log_action(
            session=session,
            username=actor.username,
            role=actor.role,
            action=line.audit_action,
            details=detail,
        )

        result.transactions.append(tx)
        result.stock_by_part[part.id] = new_stock

    # 保证调用方在 commit 前能拿到 id；log_action 已 flush，这里兜底。
    session.flush()
    return result
