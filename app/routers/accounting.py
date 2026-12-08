"""Contabilidad 税务账本 API。

- `tax_profile`：本店税务身份，前端必须先配置才能生成账本。
- `tax_book_run`：期间头表，草稿可重算/锁版，锁版后只能重出。
- `Libro de Ventas` 锁版前必须与同期 Z 总额对账；差异可走例外审批。
- 导出统一走 `tax_book_export_service`，本路由只负责权限、审计和序列化。
"""

from __future__ import annotations

import json
from datetime import date, datetime
from decimal import Decimal
from typing import Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, Response, UploadFile
from fastapi.encoders import jsonable_encoder
from pydantic import BaseModel, Field
from sqlalchemy import func
from sqlalchemy.exc import IntegrityError
from sqlmodel import Session, select

from app.database import get_session
from app.deps import Actor, get_current_actor, has_permission
from app.fiscal.models import (
    FiscalTerminal,
    FiscalZReport,
    TaxBookEntry,
    TaxBookRun,
    TaxProfile,
    TaxWithholdingRecord,
)
from app.services.audit import log_action
from app.services.fiscal_z_report_service import (
    ZReportError,
    import_z_reports,
    parse_z_report_file,
    record_z_report,
)
from app.services.tax_book_export_service import (
    TaxBookExportError,
    entry_dates,
    export_tax_book,
)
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
from app.services.tax_book_service import (
    BOOK_PURCHASES,
    BOOK_SALES,
    BOOKS,
    TaxBookError,
    collect_voided_sales_documents,
    collect_z_reports,
    generate_tax_book_run,
    list_tax_periods,
    lock_tax_book_run,
    reconcile_z,
    reissue_tax_book_run,
    require_tax_profile,
    get_tax_profile,
    upsert_tax_profile,
)

router = APIRouter(tags=["Contabilidad"])

MANAGE_ERRORS = {
    "TAX_PROFILE_MISSING",
    "PERIOD_FREQUENCY_MISSING",
    "RUN_DRAFT_EXISTS",
    "RUN_ALREADY_LOCKED",
    "RUN_NOT_DRAFT",
    "RUN_NOT_LOCKED",
    "RUN_REISSUED",
    "RUN_NOT_EMPTY",
    "BOOK_NOT_READY",
    "Z_RECONCILIATION_FAILED",
    "Z_REPORT_CONFLICT",
    "WITHHOLDING_CONFLICT",
}


class TaxProfilePayload(BaseModel):
    legal_name: str = Field(min_length=1, max_length=200)
    rif: str = Field(min_length=1, max_length=50)
    taxpayer_type: str = "UNKNOWN"
    period_frequency: Optional[str] = None
    tax_start_date: Optional[date] = None
    spe_valid_until: Optional[date] = None
    default_aliquot: Decimal = Field(default=Decimal("16"), ge=0, le=100)
    status: str = "ACTIVE"


class TaxBookGeneratePayload(BaseModel):
    book: str
    period_start: date
    period_end: date


class TaxBookLockPayload(BaseModel):
    allow_z_exception: bool = False
    z_exception_reason: Optional[str] = None


class TaxBookReissuePayload(BaseModel):
    reason: str = Field(min_length=1, max_length=2000)


class WithholdingPayload(BaseModel):
    direction: str
    agent_rif: str = Field(min_length=1, max_length=50)
    agent_name: Optional[str] = Field(default=None, max_length=200)
    subject_rif: str = Field(min_length=1, max_length=50)
    subject_name: Optional[str] = Field(default=None, max_length=200)
    base_bs: Decimal = Decimal("0")
    iva_bs: Decimal = Decimal("0")
    retencion_pct: Optional[Decimal] = None
    retencion_bs: Optional[Decimal] = None
    certificate_no: str = Field(min_length=1, max_length=60)
    certificate_date: Optional[date] = None
    period_start: date
    period_end: date
    status: str = "RECEIVED"
    source_type: Optional[str] = Field(default=None, max_length=30)
    source_id: int = 0
    attachment_path: Optional[str] = None
    external_id: Optional[str] = Field(default=None, max_length=120)


class WithholdingIntegrationPayload(WithholdingPayload):
    external_id: str = Field(min_length=1, max_length=120)


class ZReportPayload(BaseModel):
    z_no: str = Field(min_length=1, max_length=40)
    business_date: datetime
    terminal_id: Optional[int] = None
    terminal_code: Optional[str] = None
    invoice_from: Optional[str] = None
    invoice_to: Optional[str] = None
    invoice_count: int = 0
    gross_bs: Decimal = Decimal("0")
    exempt_bs: Decimal = Decimal("0")
    base_bs: Decimal = Decimal("0")
    tax_bs: Decimal = Decimal("0")
    igtf_bs: Decimal = Decimal("0")
    total_bs: Optional[Decimal] = None
    erp_total_bs: Optional[Decimal] = None
    status: str = "CLOSED"
    raw_response: Optional[str] = None
    diff_detail: Optional[str] = None


def _require(actor: Actor, permission: str) -> None:
    if not has_permission(actor, permission):
        raise HTTPException(status_code=403, detail="AUTH_PERMISSION_MISSING")


def _money(value) -> float:
    return round(float(value or 0), 2)


def _percent(value) -> float:
    return round(float(value or 0), 4)


def _date(value: Optional[date]) -> Optional[str]:
    return value.isoformat() if value else None


def _datetime(value: Optional[datetime]) -> Optional[str]:
    return value.strftime("%Y-%m-%d %H:%M:%S") if value else None


def _flags(value: Optional[str]) -> list[str]:
    if not value:
        return []
    try:
        parsed = json.loads(value)
        if isinstance(parsed, list):
            return [str(item) for item in parsed if item]
    except (TypeError, ValueError):
        pass
    return [part.strip() for part in value.split(",") if part.strip()]


def _profile_payload(profile: Optional[TaxProfile]) -> Optional[dict]:
    if profile is None:
        return None
    return {
        "id": profile.id,
        "store_key": profile.store_key,
        "legal_name": profile.legal_name,
        "rif": profile.rif,
        "taxpayer_type": profile.taxpayer_type,
        "period_frequency": profile.period_frequency,
        "tax_start_date": _date(profile.tax_start_date),
        "spe_valid_until": _date(profile.spe_valid_until),
        "default_aliquot": _percent(profile.default_aliquot),
        "status": profile.status,
        "updated_at": _datetime(profile.updated_at),
    }


def _run_payload(run: TaxBookRun, *, entry_count: Optional[int] = None) -> dict:
    payload = {
        "id": run.id,
        "book": run.book,
        "period_start": _date(run.period_start),
        "period_end": _date(run.period_end),
        "period_kind": run.period_kind,
        "version": run.version,
        "status": run.status,
        "status_flag": run.status_flag,
        "is_empty": run.is_empty,
        "base_bs": _money(run.base_bs),
        "exempt_bs": _money(run.exempt_bs),
        "iva_bs": _money(run.iva_bs),
        "igtf_bs": _money(run.igtf_bs),
        "retencion_bs": _money(run.retencion_bs),
        "total_bs": _money(run.total_bs),
        "run_hash": run.run_hash,
        "previous_run_id": run.previous_run_id,
        "generated_at": _datetime(run.generated_at),
        "generated_by": run.generated_by,
        "notes": run.notes,
        "locked_at": _datetime(run.locked_at),
        "locked_by": run.locked_by,
    }
    if entry_count is not None:
        payload["entry_count"] = entry_count
    return payload


def _entry_payload(entry: TaxBookEntry, source_date: Optional[date]) -> dict:
    return {
        "id": entry.id,
        "source_type": entry.source_type,
        "source_id": entry.source_id,
        "source_order_id": entry.source_order_id,
        "source_date": _date(source_date),
        "doc_no": entry.doc_no,
        "control_no": entry.control_no,
        "party_name": entry.party_name,
        "party_rif": entry.party_rif,
        "party_rif_source": entry.party_rif_source,
        "base_bs": _money(entry.base_bs),
        "exempt_bs": _money(entry.exempt_bs),
        "iva_bs": _money(entry.iva_bs),
        "igtf_bs": _money(entry.igtf_bs),
        "total_bs": _money(entry.total_bs),
        "aliquot": _percent(entry.aliquot),
        "retencion_pct": _percent(entry.retencion_pct),
        "retencion_bs": _money(entry.retencion_bs),
        "retencion_role": entry.retencion_role,
        "additional_iva_pct": _percent(entry.additional_iva_pct),
        "additional_iva_bs": _money(entry.additional_iva_bs),
        "bcv_rate_audit": _percent(entry.bcv_rate_audit),
        "row_flags": _flags(entry.row_flags),
    }


def _z_payload(report: FiscalZReport) -> dict:
    return {
        "id": report.id,
        "terminal_id": report.terminal_id,
        "z_no": report.z_no,
        "business_date": _datetime(report.business_date),
        "invoice_from": report.invoice_from,
        "invoice_to": report.invoice_to,
        "invoice_count": report.invoice_count,
        "gross_bs": _money(report.gross_bs),
        "exempt_bs": _money(report.exempt_bs),
        "base_bs": _money(report.base_bs),
        "tax_bs": _money(report.tax_bs),
        "igtf_bs": _money(report.igtf_bs),
        "total_bs": _money(report.total_bs),
        "erp_total_bs": _money(report.erp_total_bs),
        "diff_bs": _money(report.diff_bs),
        "status": report.status,
        "diff_detail": report.diff_detail,
        "closed_by": report.closed_by,
        "created_at": _datetime(report.created_at),
    }


def _withholding_payload(record: TaxWithholdingRecord) -> dict:
    return {
        "id": record.id,
        "direction": record.direction,
        "source_type": record.source_type,
        "source_id": record.source_id,
        "agent_rif": record.agent_rif,
        "agent_name": record.agent_name,
        "subject_rif": record.subject_rif,
        "subject_name": record.subject_name,
        "base_bs": _money(record.base_bs),
        "iva_bs": _money(record.iva_bs),
        "retencion_pct": _percent(record.retencion_pct),
        "retencion_bs": _money(record.retencion_bs),
        "certificate_no": record.certificate_no,
        "certificate_date": _date(record.certificate_date),
        "period_start": _date(record.period_start),
        "period_end": _date(record.period_end),
        "source_channel": record.source_channel,
        "external_id": record.external_id,
        "status": record.status,
        "attachment_path": record.attachment_path,
        "created_by": record.created_by,
        "created_at": _datetime(record.created_at),
        "updated_at": _datetime(record.updated_at),
    }


def _history(session: Session, run: TaxBookRun) -> list[dict]:
    rows = session.exec(
        select(TaxBookRun)
        .where(
            TaxBookRun.tax_profile_id == run.tax_profile_id,
            TaxBookRun.book == run.book,
            TaxBookRun.period_start == run.period_start,
            TaxBookRun.period_end == run.period_end,
        )
        .order_by(TaxBookRun.version.desc(), TaxBookRun.id.desc())
    ).all()
    return [_run_payload(item) for item in rows]


def _detail_payload(session: Session, run: TaxBookRun) -> dict:
    if run.id is None:
        raise HTTPException(status_code=404, detail="TAX_BOOK_RUN_NOT_FOUND")
    entries = session.exec(
        select(TaxBookEntry)
        .where(TaxBookEntry.run_id == run.id)
        .order_by(TaxBookEntry.id.asc())
    ).all()
    dates = entry_dates(session, entries)
    entries.sort(key=lambda entry: (dates.get(entry.id) or date.min, entry.id or 0))
    profile = session.get(TaxProfile, run.tax_profile_id)
    reconciliation = reconcile_z(session, run)
    z_reports: list[dict] = []
    voided: list[dict] = []
    if run.book == BOOK_SALES:
        z_reports = [
            _z_payload(item)
            for item in collect_z_reports(
                session, period_start=run.period_start, period_end=run.period_end
            )
        ]
        voided = collect_voided_sales_documents(
            session, period_start=run.period_start, period_end=run.period_end
        )
    return {
        "run": _run_payload(run, entry_count=len(entries)),
        "profile": _profile_payload(profile),
        "entries": [
            _entry_payload(entry, dates.get(entry.id)) for entry in entries
        ],
        "reconciliation": reconciliation,
        "z_reports": z_reports,
        "voided": voided,
        "history": _history(session, run),
    }


def _raise_tax_error(exc: TaxBookError, *, status: Optional[int] = None) -> None:
    code = exc.code
    http_status = status or (409 if code in MANAGE_ERRORS else 400)
    raise HTTPException(
        status_code=http_status,
        detail={"code": code, "message": exc.message},
    )


def _parse_book(book: str) -> str:
    normalized = (book or "").strip().upper()
    if normalized not in BOOKS:
        raise HTTPException(status_code=400, detail="BOOK_INVALID")
    return normalized


def _latest_run(
    session: Session,
    profile_id: int,
    book: str,
    period_start: date,
    period_end: date,
) -> Optional[TaxBookRun]:
    return session.exec(
        select(TaxBookRun)
        .where(
            TaxBookRun.tax_profile_id == profile_id,
            TaxBookRun.book == book,
            TaxBookRun.period_start == period_start,
            TaxBookRun.period_end == period_end,
        )
        .order_by(TaxBookRun.version.desc(), TaxBookRun.id.desc())
    ).first()


# ---------------------------------------------------------------------------
# Perfil fiscal + períodos
# ---------------------------------------------------------------------------


@router.get("/api/accounting/tax-profile")
def read_tax_profile(
    actor: Actor = Depends(get_current_actor),
    session: Session = Depends(get_session),
):
    _require(actor, "accounting:view")
    return {"profile": _profile_payload(get_tax_profile(session))}


@router.put("/api/accounting/tax-profile")
def update_tax_profile(
    payload: TaxProfilePayload,
    actor: Actor = Depends(get_current_actor),
    session: Session = Depends(get_session),
):
    _require(actor, "accounting:manage")
    try:
        profile = upsert_tax_profile(
            session,
            legal_name=payload.legal_name,
            rif=payload.rif,
            taxpayer_type=payload.taxpayer_type,
            period_frequency=payload.period_frequency,
            tax_start_date=payload.tax_start_date,
            spe_valid_until=payload.spe_valid_until,
            default_aliquot=payload.default_aliquot,
            status=payload.status,
        )
    except TaxBookError as exc:
        _raise_tax_error(exc)
    log_action(
        session=session,
        username=actor.username,
        role=actor.role,
        action="UPDATE_TAX_PROFILE",
        details=(
            f"Actualizó identidad fiscal {profile.rif} ({profile.taxpayer_type}, "
            f"{profile.period_frequency or 'sin frecuencia'})"
        ),
    )
    session.commit()
    return {"profile": _profile_payload(profile)}


@router.get("/api/accounting/tax-periods")
def read_tax_periods(
    reference: Optional[date] = Query(None),
    count: int = Query(18, ge=1, le=60),
    actor: Actor = Depends(get_current_actor),
    session: Session = Depends(get_session),
):
    _require(actor, "accounting:view")
    profile = get_tax_profile(session)
    if profile is None:
        return {"profile": None, "periods": [], "needs_profile": True}
    try:
        periods = list_tax_periods(profile, reference=reference, count=count)
        return {
            "profile": _profile_payload(profile),
            "periods": [
                {
                    **period,
                    "period_start": _date(period["period_start"]),
                    "period_end": _date(period["period_end"]),
                }
                for period in periods
            ],
            "needs_profile": False,
            "needs_frequency": False,
        }
    except TaxBookError as exc:
        if exc.code == "PERIOD_FREQUENCY_MISSING":
            return {
                "profile": _profile_payload(profile),
                "periods": [],
                "needs_profile": False,
                "needs_frequency": True,
            }
        _raise_tax_error(exc)


# ---------------------------------------------------------------------------
# Libro de Ventas / Compras
# ---------------------------------------------------------------------------


@router.get("/api/accounting/tax-books")
def list_tax_book_runs(
    book: str = Query(...),
    period_start: date = Query(...),
    period_end: date = Query(...),
    actor: Actor = Depends(get_current_actor),
    session: Session = Depends(get_session),
):
    _require(actor, "accounting:view")
    book = _parse_book(book)
    if period_end < period_start:
        raise HTTPException(status_code=400, detail="PERIOD_INVALID")
    profile = get_tax_profile(session)
    if profile is None:
        return {"profile": None, "runs": []}
    runs = session.exec(
        select(TaxBookRun)
        .where(
            TaxBookRun.tax_profile_id == profile.id,
            TaxBookRun.book == book,
            TaxBookRun.period_start == period_start,
            TaxBookRun.period_end == period_end,
        )
        .order_by(TaxBookRun.version.desc(), TaxBookRun.id.desc())
    ).all()
    return {
        "profile": _profile_payload(profile),
        "runs": [_run_payload(run) for run in runs],
    }


@router.get("/api/accounting/tax-books/{run_id}")
def read_tax_book_run(
    run_id: int,
    actor: Actor = Depends(get_current_actor),
    session: Session = Depends(get_session),
):
    _require(actor, "accounting:view")
    run = session.get(TaxBookRun, run_id)
    if run is None:
        raise HTTPException(status_code=404, detail="TAX_BOOK_RUN_NOT_FOUND")
    return _detail_payload(session, run)


@router.post("/api/accounting/tax-books")
def create_tax_book_run_endpoint(
    payload: TaxBookGeneratePayload,
    actor: Actor = Depends(get_current_actor),
    session: Session = Depends(get_session),
):
    _require(actor, "accounting:manage")
    book = _parse_book(payload.book)
    try:
        profile = require_tax_profile(session)
        run = generate_tax_book_run(
            session,
            profile,
            book=book,
            period_start=payload.period_start,
            period_end=payload.period_end,
            actor=actor.username,
        )
    except TaxBookError as exc:
        session.rollback()
        _raise_tax_error(exc)
    log_action(
        session=session,
        username=actor.username,
        role=actor.role,
        action="GENERATE_TAX_BOOK",
        details=(
            f"Generó {book} {payload.period_start}~{payload.period_end} "
            f"v{run.version}"
        ),
    )
    session.commit()
    session.refresh(run)
    return _detail_payload(session, run)


@router.post("/api/accounting/tax-books/{run_id}/lock")
def lock_tax_book_run_endpoint(
    run_id: int,
    payload: TaxBookLockPayload,
    actor: Actor = Depends(get_current_actor),
    session: Session = Depends(get_session),
):
    _require(actor, "accounting:manage")
    run = session.get(TaxBookRun, run_id)
    if run is None:
        raise HTTPException(status_code=404, detail="TAX_BOOK_RUN_NOT_FOUND")
    try:
        lock_tax_book_run(
            session,
            run,
            actor=actor.username,
            allow_z_exception=payload.allow_z_exception,
            z_exception_reason=payload.z_exception_reason,
        )
    except TaxBookError as exc:
        session.rollback()
        detail = {"code": exc.code, "message": exc.message}
        if exc.code == "Z_RECONCILIATION_FAILED":
            run = session.get(TaxBookRun, run_id)
            detail["reconciliation"] = reconcile_z(session, run) if run else None
        raise HTTPException(status_code=409, detail=jsonable_encoder(detail))
    log_action(
        session=session,
        username=actor.username,
        role=actor.role,
        action="LOCK_TAX_BOOK",
        details=(
            f"Bloqueó {run.book} {run.period_start}~{run.period_end} v{run.version}"
            f"{' con excepción Z' if payload.allow_z_exception else ''}"
        ),
    )
    session.commit()
    session.refresh(run)
    return _detail_payload(session, run)


@router.post("/api/accounting/tax-books/{run_id}/reissue")
def reissue_tax_book_run_endpoint(
    run_id: int,
    payload: TaxBookReissuePayload,
    actor: Actor = Depends(get_current_actor),
    session: Session = Depends(get_session),
):
    _require(actor, "accounting:reissue")
    run = session.get(TaxBookRun, run_id)
    if run is None:
        raise HTTPException(status_code=404, detail="TAX_BOOK_RUN_NOT_FOUND")
    reason = (payload.reason or "").strip()
    if not reason:
        raise HTTPException(status_code=400, detail="REISSUE_REASON_REQUIRED")
    try:
        new_run = reissue_tax_book_run(
            session, run, actor=actor.username, reason=reason
        )
    except TaxBookError as exc:
        session.rollback()
        _raise_tax_error(exc)
    log_action(
        session=session,
        username=actor.username,
        role=actor.role,
        action="REISSUE_TAX_BOOK",
        details=(
            f"Reemitió {run.book} {run.period_start}~{run.period_end} "
            f"v{run.version} → v{new_run.version}: {reason}"
        ),
    )
    session.commit()
    session.refresh(new_run)
    return _detail_payload(session, new_run)


# ---------------------------------------------------------------------------
# Resumen de IVA
# ---------------------------------------------------------------------------


@router.get("/api/accounting/vat-summary")
def read_vat_summary(
    period_start: date = Query(...),
    period_end: date = Query(...),
    actor: Actor = Depends(get_current_actor),
    session: Session = Depends(get_session),
):
    _require(actor, "accounting:view")
    if period_end < period_start:
        raise HTTPException(status_code=400, detail="PERIOD_INVALID")
    profile = get_tax_profile(session)
    if profile is None:
        return {"profile": None, "summary": None}
    sales = _latest_run(session, profile.id, BOOK_SALES, period_start, period_end)
    purchases = _latest_run(
        session, profile.id, BOOK_PURCHASES, period_start, period_end
    )

    def totals(run: Optional[TaxBookRun]) -> dict:
        return {
            "run_id": run.id if run else None,
            "version": run.version if run else None,
            "status": run.status if run else None,
            "base_bs": _money(run.base_bs) if run else 0.0,
            "exempt_bs": _money(run.exempt_bs) if run else 0.0,
            "iva_bs": _money(run.iva_bs) if run else 0.0,
            "igtf_bs": _money(run.igtf_bs) if run else 0.0,
            "retencion_bs": _money(run.retencion_bs) if run else 0.0,
            "total_bs": _money(run.total_bs) if run else 0.0,
        }

    sales_totals = totals(sales)
    purchase_totals = totals(purchases)
    summary = {
        "period_start": _date(period_start),
        "period_end": _date(period_end),
        "sales": sales_totals,
        "purchases": purchase_totals,
        "iva_por_pagar_bs": round(
            sales_totals["iva_bs"] - purchase_totals["iva_bs"], 2
        ),
        "retencion_neta_bs": round(
            purchase_totals["retencion_bs"] - sales_totals["retencion_bs"], 2
        ),
        "has_sales": sales is not None,
        "has_purchases": purchases is not None,
        "both_locked": bool(
            sales
            and purchases
            and sales.status != "DRAFT"
            and purchases.status != "DRAFT"
        ),
    }
    return {"profile": _profile_payload(profile), "summary": summary}


# ---------------------------------------------------------------------------
# Retenciones de IVA：手工、CSV/XLSX、外部适配器骨架
# ---------------------------------------------------------------------------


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
        return _money(value or 0)

    purchases = retention_total("PURCHASES")
    sales = retention_total("SALES")
    return {
        "items": [_withholding_payload(row) for row in rows],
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
            f"{'Registró' if result.created else 'Confirmó'} retención "
            f"{result.record.certificate_no} ({result.record.direction})"
        ),
    )
    session.commit()
    session.refresh(result.record)
    return {
        "created": result.created,
        "warnings": result.warnings,
        "record": _withholding_payload(result.record),
    }


@router.post("/api/accounting/withholdings/import")
async def import_withholding_file(
    file: UploadFile = File(...),
    direction: Optional[str] = Form(None),
    actor: Actor = Depends(get_current_actor),
    session: Session = Depends(get_session),
):
    _require(actor, "accounting:manage")
    content = await file.read()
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
                f"Importó {result.get('created', 0)} retenciones y omitió "
                f"{result.get('skipped', 0)} ({file.filename})"
            ),
        )
        session.commit()
        for record in result.get("records", []):
            session.refresh(record)

    records = [
        _withholding_payload(record)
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
    """外部代扣系统接入骨架；真实签名/认证按 D8 接口规范替换。"""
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
            f"{'Recibió' if result.created else 'Confirmó'} retención externa "
            f"{result.record.certificate_no} / {result.record.external_id}"
        ),
    )
    session.commit()
    session.refresh(result.record)
    return {
        "created": result.created,
        "warnings": result.warnings,
        "record": _withholding_payload(result.record),
    }


# ---------------------------------------------------------------------------
# Z 报告：手工录入、批量导入、终端列表
# ---------------------------------------------------------------------------


@router.get("/api/accounting/fiscal-terminals")
def list_accounting_terminals(
    actor: Actor = Depends(get_current_actor),
    session: Session = Depends(get_session),
):
    _require(actor, "accounting:view")
    terminals = session.exec(
        select(FiscalTerminal).order_by(FiscalTerminal.id.asc())
    ).all()
    return {
        "items": [
            {
                "id": terminal.id,
                "code": terminal.code,
                "name": terminal.name,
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
    reports = collect_z_reports(
        session, period_start=period_start, period_end=period_end
    )
    return {"items": [_z_payload(report) for report in reports]}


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
            f"{'Registró' if result.created else 'Confirmó'} Z {result.report.z_no} "
            f"del terminal {result.report.terminal_id}"
        ),
    )
    session.commit()
    session.refresh(result.report)
    return {
        "created": result.created,
        "warnings": result.warnings,
        "report": _z_payload(result.report),
    }


@router.post("/api/accounting/z-reports/import")
async def import_z_report_file(
    file: UploadFile = File(...),
    terminal_id: Optional[int] = Form(None),
    terminal_code: Optional[str] = Form(None),
    actor: Actor = Depends(get_current_actor),
    session: Session = Depends(get_session),
):
    _require(actor, "accounting:manage")
    content = await file.read()
    try:
        rows = parse_z_report_file(content, file.filename or "")
        result = import_z_reports(
            session,
            rows,
            actor=actor.username,
            terminal_id=terminal_id,
            terminal_code=terminal_code,
        )
    except ZReportError as exc:
        session.rollback()
        _raise_tax_error(exc)
    if result.get("status") == "error":
        session.rollback()
    else:
        log_action(
            session=session,
            username=actor.username,
            role=actor.role,
            action="IMPORT_Z_REPORTS",
            details=(
                f"Importó {result.get('created', 0)} Z y omitió "
                f"{result.get('skipped', 0)} ({file.filename})"
            ),
        )
        session.commit()
    reports = []
    for report in result.get("reports", []):
        if isinstance(report, FiscalZReport):
            reports.append(_z_payload(report))
    return {
        "status": result.get("status"),
        "created": result.get("created", 0),
        "skipped": result.get("skipped", 0),
        "reports": reports,
        "warnings": result.get("warnings", []),
        "errors": result.get("errors", []),
    }


# ---------------------------------------------------------------------------
# Exportación oficial (PR4-A)
# ---------------------------------------------------------------------------


@router.get("/api/accounting/tax-books/{run_id}/export")
def export_tax_book_endpoint(
    run_id: int,
    fmt: str = Query("pdf", alias="format"),
    actor: Actor = Depends(get_current_actor),
    session: Session = Depends(get_session),
):
    _require(actor, "accounting:export")
    run = session.get(TaxBookRun, run_id)
    if run is None:
        raise HTTPException(status_code=404, detail="TAX_BOOK_RUN_NOT_FOUND")
    try:
        result = export_tax_book(session, run, fmt=fmt)
    except TaxBookExportError as exc:
        if exc.code == "FORMAT_NOT_SUPPORTED":
            raise HTTPException(status_code=400, detail=exc.code)
        if exc.code == "BOOK_NOT_EXPORTABLE":
            raise HTTPException(status_code=409, detail=exc.code)
        raise HTTPException(status_code=400, detail=exc.code)
    log_action(
        session=session,
        username=actor.username,
        role=actor.role,
        action="EXPORT_TAX_BOOK",
        details=(
            f"Exportó {result.filename} ({run.book} {run.period_start}~{run.period_end} "
            f"v{run.version}, plantilla {result.template_version})"
        ),
    )
    session.commit()
    return Response(
        content=result.content,
        media_type=result.media_type,
        headers={
            "Content-Disposition": f'attachment; filename="{result.filename}"',
            "X-Tax-Book-Template": result.template_version,
            "X-Tax-Book-Provisional": "true" if result.provisional else "false",
        },
    )
