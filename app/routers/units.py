"""通用商品单位管理。"""
from fastapi import APIRouter, Depends, HTTPException
from decimal import Decimal
from typing import Optional
from pydantic import BaseModel
from sqlalchemy import func
from sqlmodel import Session, select
from app.database import get_session
from app.deps import RequirePermission
from app.models import Product, Unit

router = APIRouter(tags=["单位"])

class UnitPayload(BaseModel):
    name: str
    # 旧客户端只传 name 时不能把已有单位的“允许小数”重置为 false。
    allows_decimal: Optional[bool] = None

@router.get("/api/units", dependencies=[Depends(RequirePermission("parts:view"))])
def get_units(session: Session = Depends(get_session)):
    return session.exec(select(Unit)).all()

@router.post("/api/units", dependencies=[Depends(RequirePermission("parts:manage"))])
def create_unit(payload: UnitPayload, session: Session = Depends(get_session)):
    u = Unit(name=payload.name, allows_decimal=bool(payload.allows_decimal))
    session.add(u)
    session.commit()
    session.refresh(u)
    return u

@router.put("/api/units/{unit_id}", dependencies=[Depends(RequirePermission("parts:manage"))])
def update_unit(unit_id: int, payload: UnitPayload, session: Session = Depends(get_session)):
    u = session.get(Unit, unit_id)
    if not u: raise HTTPException(404, "Unidad no encontrada")
    if payload.allows_decimal is False and u.allows_decimal:
        # 有小数库存时禁止关闭，否则这些余数将无法再通过盘点/出入库修正。
        products = session.exec(
            select(Product).where(
                func.lower(func.trim(Product.base_unit)) == u.name.strip().lower()
            )
        ).all()
        has_fraction = any(
            Decimal(str(product.stock or 0)) % 1 != 0 for product in products
        )
        if has_fraction:
            raise HTTPException(
                status_code=409,
                detail={
                    "code": "UNIT_HAS_DECIMAL_STOCK",
                    "message": (
                        "No se puede desactivar: hay productos con stock decimal "
                        "en esta unidad."
                    ),
                },
            )
    u.name = payload.name
    if payload.allows_decimal is not None:
        u.allows_decimal = payload.allows_decimal
    session.add(u)
    session.commit()
    session.refresh(u)
    return u

@router.delete("/api/units/{unit_id}", dependencies=[Depends(RequirePermission("parts:manage"))])
def delete_unit(unit_id: int, session: Session = Depends(get_session)):
    u = session.get(Unit, unit_id)
    if u: session.delete(u); session.commit()
    return {"ok": True}
