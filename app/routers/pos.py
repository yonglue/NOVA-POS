"""POS 收银装配入口 + 应收逾期看板。

分域：
- 下单 → pos_orders.py（算钱在 services/pos_order_calculation.py）
- 历史 → pos_order_history.py
- 退款 → pos_refunds.py
- 挂单 → pos_held_orders.py
- 班次/日结/关账 → pos_shifts.py
- 班次报表 → pos_shift_reports.py
"""

from __future__ import annotations

from datetime import datetime
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlmodel import Session

from app.database import get_session
from app.deps import Actor, RequireAnyPermission
from app.i18n import t
from app.services.receivables import business_today, overdue_summary

from app.routers.pos_held_orders import router as pos_held_orders_router
from app.routers.payment_channels import router as payment_channels_router
from app.routers.pos_order_history import router as pos_order_history_router
from app.routers.pos_orders import router as pos_orders_router
from app.routers.pos_refunds import router as pos_refunds_router
from app.routers.pos_shift_reports import router as pos_shift_reports_router
from app.routers.pos_shifts import router as pos_shifts_router


router = APIRouter(tags=["POS 收银"])
router.include_router(payment_channels_router)
router.include_router(pos_orders_router)
router.include_router(pos_held_orders_router)
router.include_router(pos_order_history_router)
router.include_router(pos_refunds_router)
router.include_router(pos_shifts_router)
router.include_router(pos_shift_reports_router)


@router.get("/api/pos/receivables/overdue")
def get_overdue_receivables(
    as_of: Optional[str] = Query(None, description="业务截止日 YYYY-MM-DD，缺省今天（委内瑞拉）"),
    session: Session = Depends(get_session),
    actor: Actor = Depends(
        RequireAnyPermission("fiado:pay", "financial:view", "sales:history_all")
    ),
):
    """应收逾期看板：按客户聚合已过期未结清的销售单。"""
    target = business_today()
    if as_of:
        try:
            target = datetime.strptime(as_of, "%Y-%m-%d").date()
        except ValueError:
            raise HTTPException(status_code=400, detail=t("DATE_FORMAT_INVALID"))
    return overdue_summary(session, target)
