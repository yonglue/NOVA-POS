"""通用商品分类管理。"""
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import func
from sqlmodel import Session, select
from app.database import get_session
from app.deps import RequirePermission
from app.models import Category, Product
from app.i18n import t

router = APIRouter(tags=["分类"])

class CategoryPayload(BaseModel):
    name: str

def _category_payload(cat: Category, count: int = 0) -> dict:
    """分类返回体：前端分类页需要 product_count 展示"已登记产品数"。"""
    return {"id": cat.id, "name": cat.name, "product_count": int(count or 0)}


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

@router.post("/api/categories", dependencies=[Depends(RequirePermission("parts:manage"))])
def create_category(payload: CategoryPayload, session: Session = Depends(get_session)):
    cat = Category(name=payload.name)
    session.add(cat)
    session.commit()
    session.refresh(cat)
    return _category_payload(cat)

@router.put("/api/categories/{category_id}", dependencies=[Depends(RequirePermission("parts:manage"))])
def update_category(category_id: int, payload: CategoryPayload, session: Session = Depends(get_session)):
    cat = session.get(Category, category_id)
    if not cat: raise HTTPException(404, "Categoría no encontrada")
    cat.name = payload.name
    session.add(cat)
    session.commit()
    return _category_payload(cat)

@router.delete("/api/categories/{category_id}", dependencies=[Depends(RequirePermission("parts:manage"))])
def delete_category(category_id: int, session: Session = Depends(get_session)):
    cat = session.get(Category, category_id)
    if cat: session.delete(cat); session.commit()
    return {"ok": True}
