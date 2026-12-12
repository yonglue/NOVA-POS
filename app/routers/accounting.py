"""Contabilidad 路由装配。"""

from fastapi import APIRouter, HTTPException

from app.deps import Actor, has_permission

from app.routers.accounting_tax_books import (
    router as accounting_tax_books_router,
)
from app.routers.accounting_withholdings import (
    router as accounting_withholdings_router,
)
from app.routers.accounting_z_reports import router as accounting_z_reports_router


router = APIRouter(tags=["Contabilidad"])
router.include_router(accounting_z_reports_router)
router.include_router(accounting_withholdings_router)
router.include_router(accounting_tax_books_router)


def _require(actor: Actor, permission: str) -> None:
    """兼容旧测试和外部导入；主实现由各子路由保留。"""
    if not has_permission(actor, permission):
        raise HTTPException(status_code=403, detail="AUTH_PERMISSION_MISSING")
