"""通用商品分类管理。"""
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlmodel import Session, select
from app.database import get_session
from app.deps import Actor, get_current_actor
from app.models import Category
from app.i18n import t

router = APIRouter(tags=["分类"])

class CategoryPayload(BaseModel):
    name: str

@router.get("/api/categories")
def get_categories(session: Session = Depends(get_session)):
    return session.exec(select(Category)).all()

@router.post("/api/categories")
def create_category(payload: CategoryPayload, session: Session = Depends(get_session)):
    cat = Category(name=payload.name)
    session.add(cat)
    session.commit()
    session.refresh(cat)
    return cat

@router.put("/api/categories/{category_id}")
def update_category(category_id: int, payload: CategoryPayload, session: Session = Depends(get_session)):
    cat = session.get(Category, category_id)
    if not cat: raise HTTPException(404, "Categoría no encontrada")
    cat.name = payload.name
    session.add(cat)
    session.commit()
    return cat

@router.delete("/api/categories/{category_id}")
def delete_category(category_id: int, session: Session = Depends(get_session)):
    cat = session.get(Category, category_id)
    if cat: session.delete(cat); session.commit()
    return {"ok": True}
