"""POS 挂单路由：Detal / Mayor 各自独立的挂单池。

挂单保留销售单位、手选档位与换算数量快照，取回结账不丢包装换算和税额口径。
"""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal, ROUND_HALF_UP
import json
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from sqlmodel import Session, select

from app.database import get_session
from app.deps import Actor, RequirePermission, has_permission
from app.i18n import t
from app.models import HeldOrder, Product, _VENEZUELA_TZ
from app.schemas import HeldOrderCreatePayload
from app.services.quantity import unit_allows_decimal_map


router = APIRouter(tags=["POS 收银"])


@router.get("/api/held-orders")
def get_held_orders(
    sale_mode: Optional[str] = None,
    session: Session = Depends(get_session),
    actor: Actor = Depends(RequirePermission("pos:hold"))
):
    # Detal / Mayor 各自独立挂单池；sale_mode 传了就按来源隔离，
    # 不传时保留旧客户端“全店可见”的兼容行为。
    stmt = select(HeldOrder)
    if sale_mode:
        stmt = stmt.where(HeldOrder.sale_mode == sale_mode)
    stmt = stmt.order_by(HeldOrder.id.desc())
    return session.exec(stmt).all()


@router.post("/api/held-orders")
def create_held_order(
    payload: HeldOrderCreatePayload,
    session: Session = Depends(get_session),
    actor: Actor = Depends(RequirePermission("pos:hold"))
):
    if not payload.items:
        raise HTTPException(status_code=400, detail=t("HELD_ORDER_EMPTY"))

    now = datetime.now(_VENEZUELA_TZ)
    unit_decimal_map = unit_allows_decimal_map(session)
    matched_products = session.exec(
        select(Product).where(
            Product.code.in_({item.code for item in payload.items})
        )
    ).all()
    base_unit_by_key = {
        (
            str(product.code or "").strip(),
            str(product.brand or "").strip().casefold(),
        ): str(product.base_unit or "").strip()
        for product in matched_products
    }
    base_unit_by_code = {
        str(product.code or "").strip(): str(product.base_unit or "").strip()
        for product in matched_products
    }
    items_payload = [
        {
            "code": item.code,
            "name": item.name,
            "brand": item.brand,
            "quantity": float(item.quantity),
            "price": float(item.price),
            # 审计批次5 W3：挂单必须保留销售单位与换算数量快照，
            # 取回结账才不丢包装换算（箱装线少扣库存）与税额口径。
            "unit_code": item.unit_code,
            # 同模式取回时保留手选档位；不同模式已由 sale_mode 隔离。
            "price_tier": item.price_tier,
            "base_quantity": float(item.base_quantity) if item.base_quantity is not None else None,
            "base_unit_allows_decimal": bool(
                unit_decimal_map.get(
                    base_unit_by_key.get(
                        (
                            str(item.code or "").strip(),
                            str(item.brand or "").strip().casefold(),
                        ),
                        base_unit_by_code.get(
                            str(item.code or "").strip(),
                            str(item.unit_code or ""),
                        ),
                    )
                    .strip()
                    .casefold(),
                    False,
                )
            ),
        }
        for item in payload.items
    ]
    total_amount = sum(
        Decimal(str(item.price)) * item.quantity for item in payload.items
    ).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)

    held = HeldOrder(
        hold_no=f"HOLD-{now.strftime('%Y%m%d-%H%M%S%f')}",
        client_name=payload.client_name.strip() or "Cliente general",
        payment_method=payload.payment_method,
        sale_mode=payload.sale_mode,
        sales_channel=payload.sales_channel or payload.sale_mode,
        created_by=actor.username,
        items_json=json.dumps(items_payload, ensure_ascii=False),
        total_amount=float(total_amount),
        timestamp=now.strftime("%Y-%m-%d %H:%M:%S"),
    )
    session.add(held)
    session.commit()
    session.refresh(held)
    return {"status": "success", "held_order": held}


@router.delete("/api/held-orders/{order_id}")
def delete_held_order(
    order_id: int,
    session: Session = Depends(get_session),
    actor: Actor = Depends(RequirePermission("pos:hold"))
):
    held = session.get(HeldOrder, order_id)
    if not held:
        raise HTTPException(status_code=404, detail=t("HELD_ORDER_NOT_FOUND"))
    is_manager = actor.role in ("super_admin", "admin", "manager") or has_permission(
        actor, "users:manage"
    )
    if held.created_by != actor.username and not is_manager:
        raise HTTPException(
            status_code=403,
            detail="Solo puede eliminar sus propios pedidos en espera",
        )
    session.delete(held)
    session.commit()
    return {"status": "success", "message": "Pedido en espera eliminado"}
