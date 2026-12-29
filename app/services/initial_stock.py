"""期初修正：查原始 INIT 流水，并按“新期初 - 原期初”的净差额调整库存。"""
from __future__ import annotations

from decimal import Decimal
from uuid import uuid4

from fastapi import HTTPException
from sqlalchemy import or_
from sqlmodel import Session, select

from app.deps import Actor
from app.i18n import t
from app.models import InitialStockCorrection, InventoryTransaction, Product
from app.services.audit import audit_detail, log_action
from app.services.quantity import assert_qty_for_unit, format_qty, qty
from app.services.stock import StockLine, apply_stock_lines


def _initial_transaction(
    session: Session, part_id: int
) -> InventoryTransaction | None:
    """找建档时写入的 INIT 流水；导入的初始库存用 reason 兜底。"""
    stmt = (
        select(InventoryTransaction)
        .where(
            InventoryTransaction.part_id == part_id,
            InventoryTransaction.type == "IN",
            or_(
                InventoryTransaction.batch_no.like("INIT-%"),
                InventoryTransaction.reason.like("Carga inicial%"),
                InventoryTransaction.customer_or_supplier == "Carga inicial",
            ),
            or_(
                InventoryTransaction.batch_no.is_(None),
                ~InventoryTransaction.batch_no.like("INIT-ADJ-%"),
            ),
        )
        .order_by(InventoryTransaction.id)
    )
    return session.exec(stmt).first()


def get_initial_stock_info(session: Session, part: Product) -> dict:
    tx = _initial_transaction(session, part.id)
    return {
        "part_id": part.id,
        "initial_quantity": tx.quantity if tx else None,
        "current_stock": part.stock,
        "original_transaction_id": tx.id if tx else None,
        "batch_no": tx.batch_no if tx else None,
        "can_correct": bool(tx and part.is_active),
    }


def correct_initial_stock(
    session: Session,
    *,
    part: Product,
    new_quantity: Decimal,
    reason: str,
    actor: Actor,
) -> dict:
    if not part.is_active:
        raise HTTPException(
            status_code=409,
            detail={
                "code": "PART_ARCHIVED",
                "message": t("PART_ARCHIVED", code=part.code),
            },
        )
    new_quantity = assert_qty_for_unit(
        session,
        new_quantity,
        part.base_unit,
        field="new_quantity",
        allow_zero=True,
    )
    if new_quantity < 0:
        raise HTTPException(status_code=400, detail=t("INITIAL_STOCK_NEGATIVE"))

    original_tx = _initial_transaction(session, part.id)
    if original_tx is None:
        raise HTTPException(status_code=400, detail=t("INITIAL_STOCK_NOT_FOUND"))

    reason_text = (reason or "").strip()
    if not reason_text:
        raise HTTPException(
            status_code=400, detail=t("INITIAL_STOCK_REASON_REQUIRED")
        )

    original_quantity = qty(original_tx.quantity)
    delta = new_quantity - original_quantity
    if delta == 0:
        raise HTTPException(status_code=400, detail=t("INITIAL_STOCK_UNCHANGED"))

    batch_no = f"INIT-ADJ-{part.id:06d}-{uuid4().hex[:6].upper()}"
    applied = apply_stock_lines(
        session,
        actor=actor,
        lines=[
            StockLine(
                part_id=part.id,
                quantity=abs(delta),
                direction="IN" if delta > 0 else "OUT",
                unit_price=part.cost_price or 0.0,
                customer_or_supplier=(
                    f"Corrección de carga inicial|{batch_no}|{actor.username}"
                ),
                batch_no=batch_no,
                reason=f"Corrección carga inicial: {reason_text}"[:100],
                audit_label="Corrección de carga inicial",
            )
        ],
        require_active=True,
    )
    new_stock = applied.stock_by_part.get(part.id, part.stock)

    correction = InitialStockCorrection(
        part_id=part.id,
        original_transaction_id=original_tx.id,
        original_quantity=original_quantity,
        new_quantity=new_quantity,
        delta=delta,
        new_stock_after=new_stock,
        batch_no=batch_no,
        reason=reason_text[:200],
        operator=actor.username,
    )
    session.add(correction)

    log_action(
        session=session,
        username=actor.username,
        role=actor.role,
        action="INITIAL_STOCK_CORRECTED",
        details=(
            audit_detail(
                'Carga inicial corregida: {name} ({code}) {original_quantity_format_qty} -> {new_quantity_format_qty}, delta: {delta_format_qty}, stock resultante: {new_stock_format_qty}, motivo: {reason_text}',
                name=part.name,
                code=part.code,
                original_quantity_format_qty=format_qty(original_quantity),
                new_quantity_format_qty=format_qty(new_quantity),
                delta_format_qty=format_qty(delta),
                new_stock_format_qty=format_qty(new_stock),
                reason_text=reason_text,
            )
        ),
    )

    return {
        "status": "success",
        "part_id": part.id,
        "original_quantity": original_quantity,
        "new_quantity": new_quantity,
        "delta": delta,
        "new_stock": new_stock,
        "batch_no": batch_no,
    }
