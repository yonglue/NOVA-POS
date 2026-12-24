"""报表行钻取服务：商品库存流水等只读数据。"""

from __future__ import annotations

from typing import Any, Optional

from sqlalchemy import or_
from sqlmodel import Session, select

from app.models import InventoryTransaction, Product


def get_product_movements(
    session: Session, product_id: int, *, include_costs: bool = True
) -> Optional[dict[str, Any]]:
    product = session.get(Product, product_id)
    if not product:
        return None
    rows = session.exec(
        select(InventoryTransaction)
        .where(
            or_(
                InventoryTransaction.part_id == product_id,
                InventoryTransaction.part_code == product.code,
            )
        )
        .order_by(InventoryTransaction.timestamp.desc(), InventoryTransaction.id.desc())
    ).all()
    payload_rows = []
    for row in rows:
        item = {
            "id": row.id,
            "timestamp": row.timestamp,
            "type": row.type,
            "quantity": float(row.quantity or 0),
            "balance_after": row.balance_after,
            "customer_or_supplier": row.customer_or_supplier or "",
            "reason": row.reason or "",
            "operator": row.operator or "",
        }
        if include_costs:
            item["unit_price"] = round(float(row.unit_price or 0), 2)
            item["total_amount"] = round(float(row.total_amount or 0), 2)
        payload_rows.append(item)

    # 数量汇总与成本权限无关；REFUND 是退货回库（入），不能当负流出。
    # 按当前 type 语义：IN / PURCHASE_RECEIVE / REFUND 为入，其余（OUT 等）为出。
    inbound_types = ("IN", "PURCHASE_RECEIVE", "REFUND")
    total_in = sum(
        row["quantity"] for row in payload_rows if row["type"] in inbound_types
    )
    total_out = sum(
        row["quantity"] for row in payload_rows if row["type"] not in inbound_types
    )

    return {
        "product": {
            "id": product.id,
            "code": product.code,
            "name": product.name,
            "brand": product.brand,
            "category": product.category,
            "stock": float(product.stock or 0),
            "min_stock": float(product.min_stock or 0),
            "is_active": bool(product.is_active),
        },
        "rows": payload_rows,
        "total": len(payload_rows),
        "total_in": total_in,
        "total_out": total_out,
    }
