"""总部视角全司合并报表接口（多店多仓 P4）。"""

from __future__ import annotations

from datetime import date
from typing import Optional

from fastapi import APIRouter, Depends, Query
from sqlmodel import Session

from app.database import get_session
from app.deps import Actor, RequirePermission
from app.services import entitlements
from app.services.consolidated_reports import consolidated_report

router = APIRouter(tags=["consolidated-reports"])


@router.get("/api/reports/consolidated")
def get_consolidated_report(
    date_from: Optional[date] = Query(default=None),
    date_to: Optional[date] = Query(default=None),
    session: Session = Depends(get_session),
    _actor: Actor = Depends(RequirePermission("financial:view")),
):
    entitlements.require_feature(entitlements.FEATURE_HQ_REPORTS)
    if date_from and date_to and date_from > date_to:
        from fastapi import HTTPException
        raise HTTPException(status_code=400, detail="La fecha inicial no puede ser mayor que la final")
    return consolidated_report(session, date_from=date_from, date_to=date_to)
