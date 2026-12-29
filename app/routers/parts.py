"""商品主数据：列表 / 单位 / 归档 / 恢复 / 搜索；CRUD 与图片在 parts_crud。"""

import logging
logger = logging.getLogger(__name__)

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlmodel import Session, select

from app.database import get_session
from app.deps import Actor, RequirePermission
from app.models import Product
from app.services.audit import audit_detail, log_action
from app.services.data_visibility import serialize_products
from app.services.quantity import unit_allows_decimal_map
from app.services.search import search_products

from app.routers.parts_batch import router as parts_batch_router
from app.routers.parts_crud import router as parts_crud_router
from app.routers.parts_initial_stock import router as parts_initial_stock_router
from app.routers.parts_labels import router as parts_labels_router
from app.routers.procurement_suggestions import router as procurement_suggestions_router

router = APIRouter(tags=["商品"])
router.include_router(parts_batch_router)
router.include_router(parts_crud_router)
router.include_router(parts_initial_stock_router)
router.include_router(parts_labels_router)
router.include_router(procurement_suggestions_router)

# 🌟 防护：限制允许上传的图片后缀



@router.get("/api/parts", response_model=None)
def get_parts(
    session: Session = Depends(get_session),
    actor: Actor = Depends(RequirePermission("parts:view")) 
):
    # POS 与商品管理列表只展示未归档商品
    products = session.exec(select(Product).where(Product.is_active == True)).all()
    return serialize_products(products, actor, unit_allows_decimal_map(session))


@router.get("/api/parts/units")
def get_product_units(
    session: Session = Depends(get_session),
    actor: Actor = Depends(RequirePermission("parts:view")),
):
    """返回 FMCG 多包装单位（按商品分组的前端合并用）。

    没有安装/启用 FMCG 表时返回空数组，POS 仍可回退到
    Product.base_unit / packaging_unit。
    """
    try:
        from app.plugins.fmcg.models import ProductUnit

        units = session.exec(
            select(ProductUnit).order_by(
                ProductUnit.product_id,
                ProductUnit.is_base.desc(),
                ProductUnit.qty_per_base,
            )
        ).all()
        return [
            {
                "product_id": unit.product_id,
                "code": unit.code,
                "name": unit.name,
                "is_base": unit.is_base,
                "qty_per_base": float(unit.qty_per_base),
            }
            for unit in units
        ]
    except Exception as exc:
        logger.warning("No se pudieron leer las unidades FMCG: %s", exc)
        return []


@router.get("/api/parts/archived")
def get_archived_parts(
    session: Session = Depends(get_session),
    actor: Actor = Depends(RequirePermission("parts:view")),
):
    """主数据「已归档」视图：默认列表不混入归档商品，管理员可单独查看。"""
    products = session.exec(
        select(Product)
        .where(Product.is_active == False)  # noqa: E712
        .order_by(Product.id.desc())
    ).all()
    return serialize_products(products, actor, unit_allows_decimal_map(session))


@router.post("/api/parts/{part_id}/restore")
def restore_part(
    part_id: int,
    session: Session = Depends(get_session),
    actor: Actor = Depends(RequirePermission("parts:manage")),
):
    """把归档商品恢复到有效列表；历史流水和库存原样保留。"""
    part = session.get(Product, part_id)
    if part is None:
        raise HTTPException(status_code=404, detail="Producto no encontrado")
    if part.is_active:
        return {"status": "active", "message": "El producto ya está activo"}

    part.is_active = True
    session.add(part)
    log_action(
        session,
        actor.username,
        actor.role,
        "PART_RESTORED",
        audit_detail('Producto restaurado: {name} (ID: {part_id})', name=part.name, part_id=part_id),
        before={"is_active": False},
        after={"is_active": True},
    )
    session.commit()
    return {"status": "restored", "message": "Producto restaurado"}


@router.get("/api/parts/search")
def search_parts(
    q: str = Query(...), 
    session: Session = Depends(get_session),
    actor: Actor = Depends(RequirePermission("parts:view"))
):
    if not q or not q.strip():
        return []

    return serialize_products(
        search_products(session, q, limit=50),
        actor,
        unit_allows_decimal_map(session),
    )


# ==========================================
# 新增：分类管理 (Category / Departamento)
# ==========================================

# ==========================================
