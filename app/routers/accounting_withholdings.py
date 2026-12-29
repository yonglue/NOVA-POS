"""会计代扣端点。"""

from datetime import date
from typing import Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile
from sqlalchemy import func
from sqlalchemy.exc import IntegrityError
from sqlmodel import Session, select

from app.database import get_session
from app.deps import Actor, get_current_actor, has_permission
from app.fiscal.models import TaxWithholdingRecord
from app.services.accounting_contract import (
    WithholdingIntegrationPayload,
    WithholdingPayload,
)
from app.services.accounting_format import money, withholding_payload
from app.services.audit import audit_detail, log_action
from app.services.tax_withholding_service import (
    CHANNEL_INTEGRATION,
    CHANNEL_MANUAL,
    CHANNELS,
    DIRECTIONS,
    STATUSES,
    WithholdingError,
    import_withholdings,
    parse_withholding_file,
    record_withholding,
)


router = APIRouter(tags=["Contabilidad"])


def _require(actor: Actor, permission: str) -> None:
    if not has_permission(actor, permission):
        raise HTTPException(status_code=403, detail="AUTH_PERMISSION_MISSING")


def _raise_tax_error(exc: WithholdingError) -> None:
    raise HTTPException(
        status_code=409 if exc.code in {"WITHHOLDING_CONFLICT"} else 400,
        detail={"code": exc.code, "message": exc.message},
    )


@router.get("/api/accounting/withholdings")
def list_withholdings(
    period_start: date = Query(...),
    period_end: date = Query(...),
    direction: Optional[str] = None,
    status: Optional[str] = None,
    source_channel: Optional[str] = None,
    limit: int = Query(200, ge=1, le=500),
    actor: Actor = Depends(get_current_actor),
    session: Session = Depends(get_session),
):
    _require(actor, "accounting:view")
    if period_end < period_start:
        raise HTTPException(status_code=400, detail="PERIOD_INVALID")
    conditions = [
        TaxWithholdingRecord.period_start <= period_end,
        TaxWithholdingRecord.period_end >= period_start,
    ]
    normalized_direction = (direction or "").strip().upper()
    if normalized_direction:
        if normalized_direction not in DIRECTIONS:
            raise HTTPException(status_code=400, detail="WITHHOLDING_DIRECTION_INVALID")
        conditions.append(TaxWithholdingRecord.direction == normalized_direction)
    normalized_status = (status or "").strip().upper()
    if normalized_status:
        if normalized_status not in STATUSES:
            raise HTTPException(status_code=400, detail="WITHHOLDING_STATUS_INVALID")
        conditions.append(TaxWithholdingRecord.status == normalized_status)
    normalized_channel = (source_channel or "").strip().upper()
    if normalized_channel:
        if normalized_channel not in CHANNELS:
            raise HTTPException(status_code=400, detail="WITHHOLDING_CHANNEL_INVALID")
        conditions.append(TaxWithholdingRecord.source_channel == normalized_channel)

    rows = session.exec(
        select(TaxWithholdingRecord)
        .where(*conditions)
        .order_by(
            TaxWithholdingRecord.period_start.desc(),
            TaxWithholdingRecord.id.desc(),
        )
        .limit(limit)
    ).all()
    active_conditions = [*conditions, TaxWithholdingRecord.status != "VOID"]

    def retention_total(direction: str) -> float:
        value = session.exec(
            select(func.sum(TaxWithholdingRecord.retencion_bs)).where(
                *active_conditions,
                TaxWithholdingRecord.direction == direction,
            )
        ).one()
        return money(value or 0)

    purchases = retention_total("PURCHASES")
    sales = retention_total("SALES")
    return {
        "items": [withholding_payload(row) for row in rows],
        "count": len(rows),
        "totals": {
            "purchases": purchases,
            "sales": sales,
            "net": round(purchases - sales, 2),
        },
    }


@router.post("/api/accounting/withholdings")
def create_withholding(
    payload: WithholdingPayload,
    actor: Actor = Depends(get_current_actor),
    session: Session = Depends(get_session),
):
    _require(actor, "accounting:manage")
    try:
        result = record_withholding(
            session,
            payload.model_dump(),
            actor=actor.username,
            source_channel=CHANNEL_MANUAL,
        )
    except WithholdingError as exc:
        session.rollback()
        _raise_tax_error(exc)
    except IntegrityError:
        session.rollback()
        raise HTTPException(
            status_code=409,
            detail={
                "code": "WITHHOLDING_CONFLICT",
                "message": "El comprobante ya existe; recargue y revise los datos.",
            },
        )
    log_action(
        session=session,
        username=actor.username,
        role=actor.role,
        action="RECORD_WITHHOLDING",
        details=(
            audit_detail(
                "Registró retención {certificate_no} ({direction})"
                if result.created
                else "Confirmó retención {certificate_no} ({direction})",
                certificate_no=result.record.certificate_no,
                direction=result.record.direction,
            )
        ),
    )
    session.commit()
    session.refresh(result.record)
    return {
        "created": result.created,
        "warnings": result.warnings,
        "record": withholding_payload(result.record),
    }


_MAX_WITHHOLDING_UPLOAD_BYTES = 10 * 1024 * 1024


def _safe_filename(name: Optional[str]) -> str:
    cleaned = "".join(ch for ch in (name or "archivo") if ch.isprintable()).strip()
    return cleaned[:120] or "archivo"


@router.post("/api/accounting/withholdings/import")
async def import_withholding_file(
    file: UploadFile = File(...),
    direction: Optional[str] = Form(None),
    actor: Actor = Depends(get_current_actor),
    session: Session = Depends(get_session),
):
    _require(actor, "accounting:manage")
    content = await file.read(_MAX_WITHHOLDING_UPLOAD_BYTES + 1)
    if len(content) > _MAX_WITHHOLDING_UPLOAD_BYTES:
        raise HTTPException(
            status_code=413,
            detail={
                "code": "FILE_TOO_LARGE",
                "message": "El archivo supera el límite máximo permitido de 10 MB.",
            },
        )
    default_direction = (
        direction
        if direction and direction.strip().upper() not in {"", "ALL"}
        else None
    )
    try:
        rows = parse_withholding_file(
            content,
            file.filename or "",
            default_direction=default_direction,
        )
        result = import_withholdings(session, rows, actor=actor.username)
    except WithholdingError as exc:
        session.rollback()
        _raise_tax_error(exc)
    except IntegrityError:
        session.rollback()
        return {
            "status": "error",
            "created": 0,
            "skipped": 0,
            "records": [],
            "warnings": [],
            "errors": [
                {
                    "row": 0,
                    "code": "WITHHOLDING_CONFLICT",
                    "message": "El comprobante ya existe; recargue y revise los datos.",
                }
            ],
        }
    if result.get("status") == "error":
        session.rollback()
    else:
        log_action(
            session=session,
            username=actor.username,
            role=actor.role,
            action="IMPORT_WITHHOLDINGS",
            details=(
                audit_detail(
                    'Importó {get} retenciones y omitió {get2} ({filename__safe_filename})',
                    get=result.get('created', 0),
                    get2=result.get('skipped', 0),
                    filename__safe_filename=_safe_filename(file.filename),
                )
            ),
        )
        session.commit()
        for record in result.get("records", []):
            session.refresh(record)
    records = [
        withholding_payload(record)
        for record in result.get("records", [])
        if isinstance(record, TaxWithholdingRecord)
    ]
    return {
        "status": result.get("status"),
        "created": result.get("created", 0),
        "skipped": result.get("skipped", 0),
        "records": records,
        "warnings": result.get("warnings", []),
        "errors": result.get("errors", []),
    }


@router.post("/api/accounting/withholdings/integration")
def receive_withholding_integration(
    payload: WithholdingIntegrationPayload,
    actor: Actor = Depends(get_current_actor),
    session: Session = Depends(get_session),
):
    _require(actor, "accounting:manage")
    try:
        result = record_withholding(
            session,
            payload.model_dump(),
            actor=actor.username,
            source_channel=CHANNEL_INTEGRATION,
        )
    except WithholdingError as exc:
        session.rollback()
        _raise_tax_error(exc)
    except IntegrityError:
        session.rollback()
        raise HTTPException(
            status_code=409,
            detail={
                "code": "WITHHOLDING_CONFLICT",
                "message": "El comprobante externo ya existe; recargue y revise los datos.",
            },
        )
    log_action(
        session=session,
        username=actor.username,
        role=actor.role,
        action="RECEIVE_WITHHOLDING_INTEGRATION",
        details=(
            audit_detail(
                "Recibió retención externa {certificate_no} / {external_id}"
                if result.created
                else "Confirmó retención externa {certificate_no} / {external_id}",
                certificate_no=result.record.certificate_no,
                external_id=result.record.external_id,
            )
        ),
    )
    session.commit()
    session.refresh(result.record)
    return {
        "created": result.created,
        "warnings": result.warnings,
        "record": withholding_payload(result.record),
    }
