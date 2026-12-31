"""会计 Z 报告端点。"""

from datetime import date
from typing import Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile
from sqlmodel import Session, select

from app.database import get_session
from app.deps import Actor, get_current_actor, has_permission
from app.fiscal.models import FiscalTerminal, FiscalZReport
from app.services.accounting_contract import ZReportPayload
from app.services.accounting_format import z_payload
from app.services.audit import audit_detail, log_action
from app.services.fiscal_z_report_service import (
    MAX_Z_IMPORT_BYTES,
    ZReportError,
    import_z_reports,
    parse_z_report_file,
    record_z_report,
)
from app.services.tax_book_service import collect_z_reports


router = APIRouter(tags=["Contabilidad"])


def _require(actor: Actor, permission: str) -> None:
    if not has_permission(actor, permission):
        raise HTTPException(status_code=403, detail="AUTH_PERMISSION_MISSING")


def _raise_tax_error(exc: ZReportError) -> None:
    raise HTTPException(
        status_code=409 if exc.code in {"Z_REPORT_CONFLICT"} else 400,
        detail={"code": exc.code, "message": exc.message},
    )


@router.get("/api/accounting/fiscal-terminals")
def list_accounting_terminals(
    actor: Actor = Depends(get_current_actor),
    session: Session = Depends(get_session),
):
    _require(actor, "accounting:view")
    terminals = session.exec(select(FiscalTerminal).order_by(FiscalTerminal.id.asc())).all()
    return {
        "items": [
            {
                "id": terminal.id,
                "code": terminal.code,
                "name": terminal.name,
                "store_id": terminal.store_id,
                "is_default": terminal.is_default,
                "enabled": terminal.enabled,
                "status": terminal.status,
            }
            for terminal in terminals
        ]
    }


@router.get("/api/accounting/z-reports")
def list_z_reports(
    period_start: date = Query(...),
    period_end: date = Query(...),
    actor: Actor = Depends(get_current_actor),
    session: Session = Depends(get_session),
):
    _require(actor, "accounting:view")
    if period_end < period_start:
        raise HTTPException(status_code=400, detail="PERIOD_INVALID")
    reports = collect_z_reports(
        session,
        period_start=period_start,
        period_end=period_end,
    )
    return {"items": [z_payload(report) for report in reports]}


@router.post("/api/accounting/z-reports")
def create_z_report(
    payload: ZReportPayload,
    actor: Actor = Depends(get_current_actor),
    session: Session = Depends(get_session),
):
    _require(actor, "accounting:manage")
    try:
        result = record_z_report(
            session,
            z_no=payload.z_no,
            business_date=payload.business_date,
            actor=actor.username,
            terminal_id=payload.terminal_id,
            terminal_code=payload.terminal_code,
            invoice_from=payload.invoice_from,
            invoice_to=payload.invoice_to,
            invoice_count=payload.invoice_count,
            gross_bs=payload.gross_bs,
            exempt_bs=payload.exempt_bs,
            base_bs=payload.base_bs,
            tax_bs=payload.tax_bs,
            igtf_bs=payload.igtf_bs,
            total_bs=payload.total_bs,
            erp_total_bs=payload.erp_total_bs,
            status=payload.status,
            raw_response=payload.raw_response,
            diff_detail=payload.diff_detail,
            closed_by=actor.username,
        )
    except ZReportError as exc:
        session.rollback()
        _raise_tax_error(exc)
    log_action(
        session=session,
        username=actor.username,
        role=actor.role,
        action="RECORD_Z_REPORT",
        details=(
            audit_detail(
                "Registró Z {z_no} del terminal {terminal_id}"
                if result.created
                else "Confirmó Z {z_no} del terminal {terminal_id}",
                z_no=result.report.z_no,
                terminal_id=result.report.terminal_id,
            )
        ),
    )
    session.commit()
    session.refresh(result.report)
    return {
        "created": result.created,
        "warnings": result.warnings,
        "report": z_payload(result.report),
    }


@router.post("/api/accounting/z-reports/import")
def import_z_report_file(
    file: UploadFile = File(...),
    terminal_id: Optional[int] = Form(None),
    terminal_code: Optional[str] = Form(None),
    dry_run: bool = Form(False),
    actor: Actor = Depends(get_current_actor),
    session: Session = Depends(get_session),
):
    _require(actor, "accounting:manage")
    content = file.file.read(MAX_Z_IMPORT_BYTES + 1)
    if len(content) > MAX_Z_IMPORT_BYTES:
        raise HTTPException(
            status_code=413,
            detail={
                "code": "Z_IMPORT_TOO_LARGE",
                "message": f"El archivo supera el límite de {MAX_Z_IMPORT_BYTES // (1024 * 1024)} MB.",
            },
        )
    try:
        rows = parse_z_report_file(content, file.filename or "")
        result = import_z_reports(
            session,
            rows,
            actor=actor.username,
            terminal_id=terminal_id,
            terminal_code=terminal_code,
            dry_run=dry_run,
        )
    except ZReportError as exc:
        session.rollback()
        _raise_tax_error(exc)
    if result.get("status") == "error":
        session.rollback()
    elif result.get("status") == "preview":
        # 预览不写库：清掉任何待提交状态，也不写审计。
        session.rollback()
    else:
        log_action(
            session=session,
            username=actor.username,
            role=actor.role,
            action="IMPORT_Z_REPORTS",
            details=(
                audit_detail(
                    'Importó {get} Z y omitió {get2} ({filename})',
                    get=result.get('created', 0),
                    get2=result.get('skipped', 0),
                    filename=file.filename,
                )
            ),
        )
        session.commit()
    reports = []
    for report in result.get("reports", []):
        if isinstance(report, FiscalZReport):
            reports.append(z_payload(report))
    return {
        "status": result.get("status"),
        "created": result.get("created", 0),
        "skipped": result.get("skipped", 0),
        "would_create": result.get("would_create", 0),
        "reports": reports,
        "warnings": result.get("warnings", []),
        "errors": result.get("errors", []),
    }
