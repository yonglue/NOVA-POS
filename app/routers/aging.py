"""应收 / 应付 as-of 账龄汇总接口。"""
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from sqlmodel import Session

from app.database import get_session
from app.deps import Actor, get_current_actor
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
    required = "clients:view" if side == "ar" else "procurement:view"
    if actor.role not in ("super_admin", "admin") and "*" not in actor.permissions:
        if required not in actor.permissions and "financial:view" not in actor.permissions:
            raise HTTPException(
                status_code=403,
                detail=t("AUTH_PERMISSION_MISSING", permission=required),
            )
    try:
        as_of_date = parse_as_of(as_of)
    except ValueError:
        raise HTTPException(status_code=400, detail=t("DATE_FORMAT_INVALID"))
    return get_aging_summary(session, as_of_date, side)
