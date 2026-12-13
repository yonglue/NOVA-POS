"""补货建议路由：按品牌/分类筛出低于安全库存的商品。"""

from typing import Optional

from fastapi import APIRouter, Depends
from sqlmodel import Session, select

from app.database import get_session
from app.deps import Actor, RequirePermission
from app.models import Product
from app.services.data_visibility import serialize_procurement_suggestions
from app.services.procurement_suggestions import build_suggestions


router = APIRouter(tags=["配件"])


@router.get("/api/procurement/suggestions")
def get_procurement_suggestions(
    brand: Optional[str] = None,
    category: Optional[str] = None,
    threshold: int = 5,
    session: Session = Depends(get_session),
    actor: Actor = Depends(RequirePermission("procurement:view")),
):
    query = select(Product).where(Product.is_active == True)  # noqa: E712
    if brand and brand != "ALL":
        query = query.where(Product.brand == brand)
    if category and category != "ALL":
        query = query.where(Product.category == category)

    products = session.exec(query).all()
    return serialize_procurement_suggestions(build_suggestions(products, threshold), actor)
