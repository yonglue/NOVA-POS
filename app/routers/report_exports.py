"""报表中心导出路由。"""

from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlmodel import Session

from app.database import get_session
from app.deps import Actor, get_current_actor
from app.i18n import t
from app.services.audit import audit_detail, log_action
from app.services.report_export import build_multi_report_export, build_report_export
from app.services.report_filters import build_filter_dict

router = APIRouter(tags=["报表中心"])


@router.get("/api/export/reportes")
def export_reportes(
    section: str = Query("all"),
    fmt: str = Query("xlsx", alias="format"),
    lang: str = Query("es"),
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
    all_time: bool = Query(False),
    q: str = "",
    operator: str = "",
    supplier_id: Optional[int] = None,
    status: str = "",
    payment_status: str = "",
    category: str = "",
    brand: str = "",
    stock_status: str = "",
    client_type: str = "",
    debt_status: str = "",
    payment_method: str = "",
    username: str = "",
    action: str = "",
    report: str = "",
    mode: str = "",
    reports: str = "",
    actor: Actor = Depends(get_current_actor),
    session: Session = Depends(get_session),
):
    filters = build_filter_dict(
        operator=operator,
        supplier_id=supplier_id,
        status=status,
        payment_status=payment_status,
        category=category,
        brand=brand,
        stock_status=stock_status,
        client_type=client_type,
        debt_status=debt_status,
        payment_method=payment_method,
        username=username,
        action=action,
    )
    try:
        if reports:
            response = build_multi_report_export(
                session,
                reports=reports,
                lang=lang,
                fmt=fmt,
                start_date=start_date,
                end_date=end_date,
                all_time=all_time,
                q=q,
                operator=operator,
                filters=filters,
                mode=mode,
                role=actor.role,
                permissions=actor.permissions,
            )
        else:
            response = build_report_export(
                session,
                section=section,
                lang=lang,
                fmt=fmt,
                start_date=start_date,
                end_date=end_date,
                all_time=all_time,
                q=q,
                operator=operator,
                filters=filters,
                report=report,
                mode=mode,
                role=actor.role,
                permissions=actor.permissions,
            )
    except PermissionError as exc:
        raise HTTPException(status_code=403, detail=t("PERMISSION_DENIED"))
    except ValueError as exc:
        message = str(exc)
        if message in ("invalid_start_date", "invalid_end_date"):
            raise HTTPException(status_code=400, detail=t("DATE_FORMAT_INVALID"))
        if message == "range_too_large":
            raise HTTPException(status_code=400, detail="Date range too large (max 10 years)")
        if message == "all_requires_xlsx":
            raise HTTPException(status_code=400, detail="Full report export requires Excel (.xlsx)")
        if message == "pdf_only_summary":
            raise HTTPException(status_code=400, detail="PDF is only available for summary, sales, sales book, purchases book and purchases")
        if message == "unknown_section":
            raise HTTPException(status_code=404, detail="Report section not found")
        if message == "unknown_report":
            raise HTTPException(status_code=404, detail="Report not found")
        if message in ("invalid_target", "empty_targets"):
            raise HTTPException(status_code=400, detail="Invalid report selection")
        if message == "multi_requires_xlsx":
            raise HTTPException(status_code=400, detail="Multiple reports require Excel (.xlsx)")
        raise HTTPException(status_code=400, detail="Invalid report export request")

    log_action(
        session=session,
        username=actor.username,
        role=actor.role,
        action="EXPORT_REPORTS",
        details=audit_detail(
            'Exportó reporte {v}{v2} ({upper}, lang={lang}, {start_date}~{end_date})',
            v=reports or section,
            v2=('/' + report) if report and not reports else '',
            upper=fmt.upper(),
            lang=lang,
            start_date=start_date,
            end_date=end_date,
        ),
    )
    session.commit()
    return response
