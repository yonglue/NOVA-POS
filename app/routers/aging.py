"""应收 / 应付 as-of 账龄汇总接口。"""
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from sqlmodel import Session

from app.database import get_session
from app.deps import Actor, can_view_supplier_debt, get_current_actor, has_permission_set
from app.i18n import t
from app.services.aging import get_aging_summary, parse_as_of

router = APIRouter(tags=["账龄"])


@router.get("/api/finance/aging-summary")
def get_aging_summary_api(
    as_of: Optional[str] = None,
    side: str = "ar",
    session: Session = Depends(get_session),
    actor: Actor = Depends(get_current_actor),
):
    """按截至日返回应收/应付账龄汇总；side=ar|ap。"""
    if side not in ("ar", "ap"):
        raise HTTPException(status_code=400, detail="side must be ar or ap")
    if side == "ap":
        # 与供应商对账单/应付账龄同权限：财务或具备付款职责的采购人员。
        # procurement:view 只够读供应商档案，不能绕过这层看应付账龄。
        if not can_view_supplier_debt(actor):
            raise HTTPException(
                status_code=403,
                detail=t("AUTH_PERMISSION_MISSING", permission="financial:view | procurement:pay"),
            )
    elif not (
        has_permission_set(actor.role, actor.permissions, "clients:view")
        or has_permission_set(actor.role, actor.permissions, "financial:view")
    ):
        raise HTTPException(
            status_code=403,
            detail=t("AUTH_PERMISSION_MISSING", permission="clients:view"),
        )
    try:
        as_of_date = parse_as_of(as_of)
    except ValueError:
        raise HTTPException(status_code=400, detail=t("DATE_FORMAT_INVALID"))
    return get_aging_summary(session, as_of_date, side)
