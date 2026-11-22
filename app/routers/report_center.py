"""报表中心 API：按模块返回表格数据和汇总卡片。"""

from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlmodel import Session

from app.database import get_session
from app.deps import Actor, get_current_actor
from app.i18n import t
from app.services.report_center import (
    REPORT_SECTIONS,
    SECTION_PERMISSIONS,
    TITLES,
    actor_allowed,
    collect_section,
)
from app.services.data_visibility import sanitize_report_payload
from app.services.report_analysis import collect_analysis, get_catalog, list_report_operators

router = APIRouter(tags=["报表中心"])


def _actor_allowed(actor: Actor, section: str) -> bool:
    return actor_allowed(actor.role, actor.permissions, section)


@router.get("/api/reports/available")
def get_available_reports(actor: Actor = Depends(get_current_actor)):
    """返回当前用户有权限查看的报表模块，前端据此隐藏无权限 Tab。"""
    sections = [
        {
            "key": section,
            "title": TITLES[section]["es"],
        }
        for section in REPORT_SECTIONS
        if _actor_allowed(actor, section)
    ]
    return {"sections": sections}


@router.get("/api/reports/center/{section}/reports")
def get_section_reports(
    section: str,
    lang: str = Query("es"),
    actor: Actor = Depends(get_current_actor),
):
    """返回某个报表模块下的子报表目录（Ventas / Caja）。"""
    if section not in REPORT_SECTIONS:
        raise HTTPException(status_code=404, detail="Report section not found")
    if not _actor_allowed(actor, section):
        raise HTTPException(
            status_code=403,
            detail=t("AUTH_PERMISSION_MISSING", permission=SECTION_PERMISSIONS[section][0]),
        )
    return {"section": section, "reports": get_catalog(section, lang)}


@router.get("/api/reports/center/{section}/operators")
def get_report_operators(
    section: str,
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
    actor: Actor = Depends(get_current_actor),
    session: Session = Depends(get_session),
):
    """报表筛选用：所选期间内实际有单据的收银员/操作员。"""
    if section not in REPORT_SECTIONS:
        raise HTTPException(status_code=404, detail="Report section not found")
    if not _actor_allowed(actor, section):
        raise HTTPException(
            status_code=403,
            detail=t("AUTH_PERMISSION_MISSING", permission=SECTION_PERMISSIONS[section][0]),
        )
    try:
        operators = list_report_operators(
            session, section, start_date=start_date, end_date=end_date
        )
    except ValueError as exc:
        if str(exc) in ("invalid_start_date", "invalid_end_date"):
            raise HTTPException(status_code=400, detail=t("DATE_FORMAT_INVALID"))
        raise HTTPException(status_code=400, detail="Invalid report request")
    return {"section": section, "operators": operators}


@router.get("/api/reports/center/{section}")
def get_report_center_section(
    section: str,
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
    q: str = "",
    operator: str = "",
    report: str = "",
    mode: str = "",
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=200),
    lang: str = Query("es"),
    actor: Actor = Depends(get_current_actor),
    session: Session = Depends(get_session),
):
    if section not in REPORT_SECTIONS:
        raise HTTPException(status_code=404, detail="Report section not found")
    if not _actor_allowed(actor, section):
        raise HTTPException(
            status_code=403,
            detail=t("AUTH_PERMISSION_MISSING", permission=SECTION_PERMISSIONS[section][0]),
        )

    try:
        if report and report not in ("orders", "sessions"):
            data = collect_analysis(
                session,
                section,
                report,
                lang=lang,
                mode=mode,
                start_date=start_date,
                end_date=end_date,
                q=q,
                operator=operator,
                page=page,
                page_size=page_size,
            )
            return sanitize_report_payload(
                {
                    **data,
                    "page": page,
                    "page_size": page_size,
                },
                actor,
                section,
            )

        data = collect_section(
            session,
            section,
            lang=lang,
            start_date=start_date,
            end_date=end_date,
            q=q,
            operator=operator,
            actor_permissions=actor.permissions,
            actor_role=actor.role,
        )
    except PermissionError:
        raise HTTPException(
            status_code=403,
            detail=t("AUTH_PERMISSION_MISSING", permission=SECTION_PERMISSIONS[section][0]),
        )
    except ValueError as exc:
        if str(exc) in ("invalid_start_date", "invalid_end_date"):
            raise HTTPException(status_code=400, detail=t("DATE_FORMAT_INVALID"))
        if str(exc) == "range_too_large":
            raise HTTPException(status_code=400, detail="Date range too large (max 10 years)")
        if str(exc) == "unknown_report":
            raise HTTPException(status_code=404, detail="Report not found")
        raise HTTPException(status_code=400, detail="Invalid report request")

    total = data["total"]
    rows = data["rows"]
    if section != "summary":
        start = (page - 1) * page_size
        rows = rows[start : start + page_size]
    else:
        rows = []

    return sanitize_report_payload(
        {
            **data,
            "report": report,
            "mode": mode,
            "rows": rows,
            "page": page,
            "page_size": page_size,
            "total": total,
        },
        actor,
        section,
    )
