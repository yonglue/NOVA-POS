"""通用商品分类管理。"""
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import func
from sqlmodel import Session, select
from app.database import get_session
from app.deps import Actor, RequirePermission, get_current_actor
from app.models import Category, Product
from app.i18n import t
from app.services import bs_pricing

router = APIRouter(tags=["分类"])

class CategoryPayload(BaseModel):
    name: str
    # 分类级 Bs 规则：exchange_rate=0 用全局 BCV；bs_rounding_step 见 bs_pricing 预设档位。
    exchange_rate: Optional[float] = Field(default=None, ge=0)
    bs_rounding_step: Optional[float] = Field(default=None, ge=0)

def _category_payload(cat: Category, count: int = 0) -> dict:
    """分类返回体：前端分类页需要 product_count 展示"已登记产品数"。"""
    return {
        "id": cat.id,
        "name": cat.name,
        "product_count": int(count or 0),
        "exchange_rate": float(cat.exchange_rate or 0),
        "bs_rounding_step": float(cat.bs_rounding_step or 0),
    }


def _apply_bs_rule(cat: Category, payload: CategoryPayload) -> None:
    if payload.exchange_rate is not None:
        try:
            cat.exchange_rate = bs_pricing.normalize_exchange_rate(payload.exchange_rate)
        except ValueError:
            raise HTTPException(status_code=400, detail="Tasa de cambio de la categoría inválida")
    if payload.bs_rounding_step is not None:
        try:
            cat.bs_rounding_step = bs_pricing.normalize_rounding_step(payload.bs_rounding_step)
        except ValueError:
            raise HTTPException(status_code=400, detail="Regla de redondeo inválida")


@router.get("/api/categories", dependencies=[Depends(RequirePermission("parts:view"))])
def get_categories(session: Session = Depends(get_session)):
    """返回分类 + 各分类下已登记的产品数（Part.category 按名称关联）。"""
    cats = session.exec(select(Category)).all()
    counts = {
        name: total
        for name, total in session.exec(
            select(Product.category, func.count(Product.id)).group_by(Product.category)
        ).all()
    }
    return [_category_payload(c, counts.get(c.name, 0)) for c in cats]


@router.get("/api/categories/bs-rules")
def get_category_bs_rules(
    session: Session = Depends(get_session),
    actor: Actor = Depends(get_current_actor),
):
    """收银端读取分类级 Bs 汇率与取整规则（所有已登录收银员可用，不需要 parts:view）。"""
    return {"categories": bs_pricing.load_category_rules(session)}


@router.post("/api/categories", dependencies=[Depends(RequirePermission("parts:manage"))])
def create_category(payload: CategoryPayload, session: Session = Depends(get_session)):
    name = (payload.name or "").strip()
    if not name:
        raise HTTPException(status_code=400, detail="Nombre de categoría requerido")
    cat = Category(name=name)
    _apply_bs_rule(cat, payload)
    session.add(cat)
    session.commit()
    session.refresh(cat)
    return _category_payload(cat)

@router.put("/api/categories/{category_id}", dependencies=[Depends(RequirePermission("parts:manage"))])
def update_category(category_id: int, payload: CategoryPayload, session: Session = Depends(get_session)):
    cat = session.get(Category, category_id)
    if not cat: raise HTTPException(404, "Categoría no encontrada")
    if (payload.name or "").strip():
        cat.name = payload.name.strip()
    _apply_bs_rule(cat, payload)
    session.add(cat)
    session.commit()
    session.refresh(cat)
    return _category_payload(cat)

@router.delete("/api/categories/{category_id}", dependencies=[Depends(RequirePermission("parts:manage"))])
def delete_category(category_id: int, session: Session = Depends(get_session)):
    cat = session.get(Category, category_id)
    if cat: session.delete(cat); session.commit()
    return {"ok": True}