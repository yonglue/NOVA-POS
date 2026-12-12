"""税控 API 装配入口。

子域：
- 终端与代理 → fiscal_terminals.py
- 单据与开票 → fiscal_documents.py
- 支付方式与报表 → fiscal_reports.py
"""

from fastapi import APIRouter

from app.routers.fiscal_documents import router as fiscal_documents_router
from app.routers.fiscal_reports import router as fiscal_reports_router
from app.routers.fiscal_terminals import router as fiscal_terminals_router


router = APIRouter(tags=["税控"])
router.include_router(fiscal_documents_router)
router.include_router(fiscal_reports_router)
router.include_router(fiscal_terminals_router)
