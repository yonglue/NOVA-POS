"""按仓库低库存预警（多店多仓 P4）。

口径与商品列表 low_stock 保持一致：补货线 = max(Product.min_stock, 5)；
只对已有库存余额记录（inventory_balances）的商品 × 仓库组合预警，含库存为 0 的售罄行。
"""

from __future__ import annotations

from typing import Optional

from sqlmodel import Session, select

from app.models import InventoryBalance, Product, Warehouse


def _threshold(product: Product) -> float:
    min_stock = float(getattr(product, "min_stock", 0) or 0)
    return min_stock if min_stock > 5 else 5.0


def low_stock_by_warehouse(
    session: Session,
    *,
    warehouse_id: Optional[int] = None,
) -> dict:
    warehouses = session.exec(select(Warehouse).order_by(Warehouse.code.asc())).all()
    wh_by_id = {w.id: w for w in warehouses}
    if warehouse_id is not None and warehouse_id not in wh_by_id:
        return {"items": [], "summary": {"low_count": 0, "out_count": 0, "warehouse_count": 0}}

    products = {
        p.id: p
        for p in session.exec(select(Product).where(Product.is_active == True)).all()  # noqa: E712
    }
    stmt = select(InventoryBalance)
    if warehouse_id is not None:
        stmt = stmt.where(InventoryBalance.warehouse_id == warehouse_id)
    balances = session.exec(stmt).all()

    items = []
    low_count = 0
    out_count = 0
    for b in balances:
        product = products.get(b.product_id)
        warehouse = wh_by_id.get(b.warehouse_id)
        if product is None or warehouse is None:
            continue
        qty = float(b.qty or 0)
        threshold = _threshold(product)
        if qty > threshold:
            continue
        status = "OUT" if qty <= 0 else "LOW"
        if status == "OUT":
            out_count += 1
        else:
            low_count += 1
        items.append(
            {
                "product_id": product.id,
                "code": product.code,
                "barcode": getattr(product, "barcode", "") or "",
                "name": product.name,
                "warehouse_id": warehouse.id,
                "warehouse_code": warehouse.code,
                "warehouse_name": warehouse.name,
                "warehouse_kind": warehouse.kind,
                "qty": round(qty, 4),
                "reserved_qty": round(float(b.reserved_qty or 0), 4),
                "threshold": round(threshold, 4),
                "shortage": round(max(threshold - qty, 0.0), 4),
                "status": status,
            }
        )

    items.sort(key=lambda row: (row["warehouse_code"], row["status"] != "OUT", -row["shortage"], row["code"]))
    return {
        "items": items,
        "summary": {
            "low_count": low_count,
            "out_count": out_count,
            "warehouse_count": len({row["warehouse_id"] for row in items}),
        },
    }