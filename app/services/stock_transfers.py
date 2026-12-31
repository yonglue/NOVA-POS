"""仓间调拨服务（多店多仓 P3）。

流程：
- REQUESTED（无源仓调出权限的员工提交要货申请，不锁库存）
  -> 总部/仓管审批 approve -> PENDING（锁源仓 reserved_qty）
- PENDING -> dispatch -> IN_TRANSIT（释放预占、扣源仓、记录成本快照）
- IN_TRANSIT -> receive -> RECEIVED（按快照成本入目标仓，更新目标仓均价）
- IN_TRANSIT -> reject -> REJECTED（退回源仓，按快照成本恢复）
- REQUESTED / PENDING -> cancel -> CANCELLED（PENDING 释放预占）
有调出权限（parts:stock_adjust）的人直接创建为 PENDING 并立即锁库。
"""

from __future__ import annotations

import json
from datetime import datetime
from decimal import Decimal, ROUND_HALF_UP
from typing import Optional

from fastapi import HTTPException
from sqlalchemy import or_
from sqlmodel import Session, select

from app.models import (
    InventoryTransaction,
    Product,
    StockTransfer,
    VENEZUELA_TZ,
    Warehouse,
)
from app.services.inventory_balance import (
    apply_balance_delta,
    get_or_create_balance,
    release_reserved,
    reserve_inventory,
)
from app.services.inventory_kind import classify_inventory_kind
from app.services.numbering import make_transfer_no
from app.services.quantity import qty as _qty

ACTIVE_STATUSES = {"REQUESTED", "PENDING", "IN_TRANSIT"}


def _now() -> str:
    return datetime.now(VENEZUELA_TZ).strftime("%Y-%m-%d %H:%M:%S")


def _dec(value) -> Decimal:
    return Decimal(str(value if value is not None else 0)).quantize(
        Decimal("0.0001"), rounding=ROUND_HALF_UP
    )


def _parse_items(raw: str | None) -> list[dict]:
    try:
        data = json.loads(raw or "[]")
        return data if isinstance(data, list) else []
    except Exception:
        return []


def _get_warehouse(session: Session, warehouse_id: int, *, label: str) -> Warehouse:
    wh = session.get(Warehouse, int(warehouse_id)) if warehouse_id else None
    if wh is None:
        raise HTTPException(status_code=404, detail=f"{label} no encontrado")
    if not wh.is_active:
        raise HTTPException(status_code=400, detail=f"{label} está inactivo")
    if str(wh.kind or "").upper() == "TRANSIT":
        raise HTTPException(status_code=400, detail=f"{label} no puede ser un almacén en tránsito")
    return wh


def serialize_transfer(session: Session, tr: StockTransfer) -> dict:
    fw = session.get(Warehouse, tr.from_warehouse_id)
    tw = session.get(Warehouse, tr.to_warehouse_id)
    return {
        "id": tr.id,
        "transfer_no": tr.transfer_no,
        "status": tr.status,
        "from_warehouse_id": tr.from_warehouse_id,
        "from_warehouse_code": fw.code if fw else "",
        "from_warehouse_name": fw.name if fw else "",
        "to_warehouse_id": tr.to_warehouse_id,
        "to_warehouse_code": tw.code if tw else "",
        "to_warehouse_name": tw.name if tw else "",
        "items": _parse_items(tr.items_json),
        "notes": tr.notes or "",
        "total_cost_usd": float(tr.total_cost_usd or 0),
        "requested_by": tr.requested_by,
        "requested_at": tr.requested_at,
        "approved_by": tr.approved_by,
        "approved_at": tr.approved_at,
        "dispatched_by": tr.dispatched_by,
        "dispatched_at": tr.dispatched_at,
        "received_by": tr.received_by,
        "received_at": tr.received_at,
        "rejected_by": tr.rejected_by,
        "rejected_at": tr.rejected_at,
        "rejected_reason": tr.rejected_reason,
        "cancelled_by": tr.cancelled_by,
        "cancelled_at": tr.cancelled_at,
        "created_at": tr.created_at,
    }


def _resolve_product(session: Session, item: dict) -> Product:
    part_id = item.get("part_id") or item.get("product_id")
    if part_id:
        product = session.get(Product, int(part_id))
    else:
        code = str(item.get("code") or "").strip().upper()
        brand = str(item.get("brand") or "GENERAL").strip().upper()
        if not code:
            raise HTTPException(status_code=400, detail="Cada línea requiere part_id o code")
        product = session.exec(
            select(Product).where(
                Product.code == code,
                Product.brand == brand,
            )
        ).first()
        if product is None:
            product = session.exec(select(Product).where(Product.code == code)).first()
    if product is None:
        raise HTTPException(status_code=404, detail=f"Producto no encontrado: {item.get('code') or part_id}")
    if not product.is_active:
        raise HTTPException(status_code=409, detail=f"Producto archivado: {product.code}")
    return product


def _normalize_items(session: Session, raw_items: list[dict]) -> list[dict]:
    if not raw_items:
        raise HTTPException(status_code=400, detail="El traslado requiere al menos una línea")
    merged: dict[int, dict] = {}
    for item in raw_items:
        product = _resolve_product(session, item or {})
        q = _qty((item or {}).get("quantity"))
        if q <= 0:
            raise HTTPException(status_code=400, detail="Cantidad de traslado inválida")
        if product.id in merged:
            merged[product.id]["quantity"] = float(_qty(merged[product.id]["quantity"]) + q)
        else:
            merged[product.id] = {
                "part_id": product.id,
                "code": product.code,
                "brand": product.brand,
                "name": product.name,
                "quantity": float(q),
                "unit_cost": 0.0,
            }
    return list(merged.values())


def _lock_items(session: Session, items: list[dict], warehouse_id: int) -> None:
    for item in items:
        product = session.get(Product, int(item["part_id"]))
        reserve_inventory(session, product, warehouse_id, _qty(item["quantity"]))


def list_transfers(
    session: Session,
    *,
    status: Optional[str] = None,
    warehouse_id: Optional[int] = None,
    limit: int = 200,
    offset: int = 0,
) -> list[dict]:
    query = select(StockTransfer).order_by(StockTransfer.id.desc())
    if status:
        query = query.where(StockTransfer.status == status.strip().upper())
    if warehouse_id:
        query = query.where(
            or_(
                StockTransfer.from_warehouse_id == int(warehouse_id),
                StockTransfer.to_warehouse_id == int(warehouse_id),
            )
        )
    rows = session.exec(query.offset(offset).limit(limit)).all()
    return [serialize_transfer(session, row) for row in rows]


def get_transfer(session: Session, transfer_id: int) -> StockTransfer:
    tr = session.get(StockTransfer, transfer_id)
    if tr is None:
        raise HTTPException(status_code=404, detail="Traslado no encontrado")
    return tr


def create_transfer(
    session: Session,
    *,
    from_warehouse_id: int,
    to_warehouse_id: int,
    items: list[dict],
    actor_name: str,
    can_dispatch: bool,
    notes: str = "",
) -> StockTransfer:
    if int(from_warehouse_id) == int(to_warehouse_id):
        raise HTTPException(status_code=400, detail="El almacén de origen y destino deben ser diferentes")
    source = _get_warehouse(session, from_warehouse_id, label="Almacén de origen")
    _get_warehouse(session, to_warehouse_id, label="Almacén de destino")
    normalized = _normalize_items(session, items)
    now = _now()
    status = "PENDING" if can_dispatch else "REQUESTED"
    if status == "PENDING":
        _lock_items(session, normalized, source.id)
    tr = StockTransfer(
        transfer_no=make_transfer_no(session, source.code),
        from_warehouse_id=source.id,
        to_warehouse_id=int(to_warehouse_id),
        status=status,
        items_json=json.dumps(normalized, ensure_ascii=False),
        notes=notes or "",
        requested_by=actor_name,
        requested_at=now,
        created_at=now,
    )
    session.add(tr)
    session.flush()
    return tr


def approve_transfer(session: Session, transfer_id: int, actor_name: str) -> StockTransfer:
    tr = get_transfer(session, transfer_id)
    if tr.status != "REQUESTED":
        raise HTTPException(status_code=409, detail="Solo se puede aprobar un traslado en estado REQUESTED")
    items = _parse_items(tr.items_json)
    _lock_items(session, items, tr.from_warehouse_id)
    tr.status = "PENDING"
    tr.approved_by = actor_name
    tr.approved_at = _now()
    session.add(tr)
    session.flush()
    return tr


def dispatch_transfer(session: Session, transfer_id: int, actor_name: str) -> StockTransfer:
    tr = get_transfer(session, transfer_id)
    if tr.status != "PENDING":
        raise HTTPException(status_code=409, detail="Solo se puede despachar un traslado en estado PENDING")
    items = _parse_items(tr.items_json)
    target = session.get(Warehouse, tr.to_warehouse_id)
    target_label = target.name if target else f"WH-{tr.to_warehouse_id}"
    total_cost = Decimal("0")
    for item in items:
        product = session.get(Product, int(item["part_id"]))
        amount = _qty(item["quantity"])
        balance = get_or_create_balance(session, product, tr.from_warehouse_id)
        unit_cost = _dec(balance.avg_cost or 0)
        release_reserved(session, product, tr.from_warehouse_id, amount)
        balance = apply_balance_delta(
            session,
            product,
            delta=-amount,
            warehouse_id=tr.from_warehouse_id,
            check_available=True,
        )
        item["unit_cost"] = float(unit_cost)
        line_cost = (unit_cost * amount).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        total_cost += line_cost
        session.add(
            InventoryTransaction(
                part_id=product.id,
                part_code=product.code,
                part_name=product.name,
                type="TRANSFER_OUT",
                kind=classify_inventory_kind("TRANSFER_OUT", target_label, None, tr.transfer_no),
                quantity=-amount,
                balance_after=balance.qty,
                unit_price=float(unit_cost),
                total_amount=-float(line_cost),
                customer_or_supplier=target_label,
                operator=actor_name,
                warehouse_id=tr.from_warehouse_id,
                reason=tr.transfer_no,
            )
        )
    tr.items_json = json.dumps(items, ensure_ascii=False)
    tr.total_cost_usd = float(total_cost)
    tr.status = "IN_TRANSIT"
    tr.dispatched_by = actor_name
    tr.dispatched_at = _now()
    session.add(tr)
    session.flush()
    return tr


def _in_transit_items(tr: StockTransfer) -> list[dict]:
    if tr.status != "IN_TRANSIT":
        raise HTTPException(status_code=409, detail="El traslado no está en tránsito")
    return _parse_items(tr.items_json)


def receive_transfer(session: Session, transfer_id: int, actor_name: str) -> StockTransfer:
    tr = get_transfer(session, transfer_id)
    items = _in_transit_items(tr)
    source = session.get(Warehouse, tr.from_warehouse_id)
    source_label = source.name if source else f"WH-{tr.from_warehouse_id}"
    for item in items:
        product = session.get(Product, int(item["part_id"]))
        amount = _qty(item["quantity"])
        unit_cost = _dec(item.get("unit_cost") or 0)
        balance = apply_balance_delta(
            session,
            product,
            delta=amount,
            warehouse_id=tr.to_warehouse_id,
            inbound_unit_cost=unit_cost,
        )
        session.add(
            InventoryTransaction(
                part_id=product.id,
                part_code=product.code,
                part_name=product.name,
                type="TRANSFER_IN",
                kind=classify_inventory_kind("TRANSFER_IN", source_label, None, tr.transfer_no),
                quantity=amount,
                balance_after=balance.qty,
                unit_price=float(unit_cost),
                total_amount=float((unit_cost * amount).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)),
                customer_or_supplier=source_label,
                operator=actor_name,
                warehouse_id=tr.to_warehouse_id,
                reason=tr.transfer_no,
            )
        )
    tr.status = "RECEIVED"
    tr.received_by = actor_name
    tr.received_at = _now()
    session.add(tr)
    session.flush()
    return tr


def reject_transfer(
    session: Session, transfer_id: int, actor_name: str, reason: str = ""
) -> StockTransfer:
    tr = get_transfer(session, transfer_id)
    items = _in_transit_items(tr)
    target = session.get(Warehouse, tr.to_warehouse_id)
    target_label = target.name if target else f"WH-{tr.to_warehouse_id}"
    for item in items:
        product = session.get(Product, int(item["part_id"]))
        amount = _qty(item["quantity"])
        unit_cost = _dec(item.get("unit_cost") or 0)
        balance = apply_balance_delta(
            session,
            product,
            delta=amount,
            warehouse_id=tr.from_warehouse_id,
            inbound_unit_cost=unit_cost,
        )
        session.add(
            InventoryTransaction(
                part_id=product.id,
                part_code=product.code,
                part_name=product.name,
                type="TRANSFER_REJECT",
                kind=classify_inventory_kind("TRANSFER_REJECT", target_label, None, tr.transfer_no),
                quantity=amount,
                balance_after=balance.qty,
                unit_price=float(unit_cost),
                total_amount=float((unit_cost * amount).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)),
                customer_or_supplier=target_label,
                operator=actor_name,
                warehouse_id=tr.from_warehouse_id,
                reason=reason or tr.transfer_no,
            )
        )
    tr.status = "REJECTED"
    tr.rejected_by = actor_name
    tr.rejected_at = _now()
    tr.rejected_reason = (reason or "")[:500]
    session.add(tr)
    session.flush()
    return tr


def cancel_transfer(
    session: Session,
    transfer_id: int,
    actor_name: str,
    *,
    can_manage: bool,
) -> StockTransfer:
    tr = get_transfer(session, transfer_id)
    if tr.status not in ("REQUESTED", "PENDING"):
        raise HTTPException(status_code=409, detail="Solo se puede cancelar un traslado REQUESTED o PENDING")
    if not can_manage and tr.requested_by != actor_name:
        raise HTTPException(status_code=403, detail="Solo quien solicitó el traslado o un encargado puede cancelarlo")
    if tr.status == "PENDING":
        for item in _parse_items(tr.items_json):
            product = session.get(Product, int(item["part_id"]))
            release_reserved(session, product, tr.from_warehouse_id, _qty(item["quantity"]))
    tr.status = "CANCELLED"
    tr.cancelled_by = actor_name
    tr.cancelled_at = _now()
    session.add(tr)
    session.flush()
    return tr
