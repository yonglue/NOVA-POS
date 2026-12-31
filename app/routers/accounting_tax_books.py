"""会计税务档案、期间、账本和导出端点。"""

from datetime import date
from typing import Optional

from fastapi import APIRouter, Depends, Header, HTTPException, Query, Response
from fastapi.encoders import jsonable_encoder
from sqlalchemy.exc import IntegrityError
from sqlmodel import Session, select

from app.database import get_session
from app.deps import Actor, get_current_actor, has_permission
from app.fiscal.models import TaxBookEntry, TaxBookRun, TaxProfile
from app.services.accounting_contract import (
    TaxBookGeneratePayload,
    TaxBookLockPayload,
    TaxBookReissuePayload,
    TaxProfilePayload,
)
from app.services.accounting_format import (
    date_text,
    datetime_text,
    flags,
    money,
    percent,
    z_payload,
)
from app.services.audit import audit_detail, log_action
from app.services.tax_book_export_service import (
    TaxBookExportError,
    entry_dates,
    export_tax_book,
)
from app.services.tax_store_scope import store_key_for_store_id, store_id_for_tax_profile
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


def _effective_store_id(store_id: Optional[int], x_store_id: Optional[str]) -> Optional[int]:
    """Query store_id 优先；缺省时回退 X-Store-Id 请求头。"""
    if store_id is not None:
        return store_id
    raw = (x_store_id or "").strip()
    if not raw or raw.upper() == "ALL":
        return None
    try:
        value = int(raw)
    except ValueError:
        return None
    return value if value >= 1 else None


def _require(actor: Actor, permission: str) -> None:
    if not has_permission(actor, permission):
        raise HTTPException(status_code=403, detail="AUTH_PERMISSION_MISSING")


def _raise_tax_error(exc: TaxBookError, *, status: Optional[int] = None) -> None:
    manage_errors = {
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
    http_status = status or (409 if exc.code in manage_errors else 400)
    raise HTTPException(
        status_code=http_status,
        detail={"code": exc.code, "message": exc.message},
    )


def _parse_book(book: str) -> str:
    normalized = (book or "").strip().upper()
    if normalized not in BOOKS:
        raise HTTPException(status_code=400, detail="BOOK_INVALID")
    return normalized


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
        "tax_start_date": date_text(profile.tax_start_date),
        "spe_valid_until": date_text(profile.spe_valid_until),
        "default_aliquot": percent(profile.default_aliquot),
        "status": profile.status,
        "updated_at": datetime_text(profile.updated_at),
    }


def _run_payload(run: TaxBookRun, *, entry_count: Optional[int] = None) -> dict:
    payload = {
        "id": run.id,
        "book": run.book,
        "period_start": date_text(run.period_start),
        "period_end": date_text(run.period_end),
        "period_kind": run.period_kind,
        "version": run.version,
        "status": run.status,
        "status_flag": run.status_flag,
        "is_empty": run.is_empty,
        "base_bs": money(run.base_bs),
        "exempt_bs": money(run.exempt_bs),
        "iva_bs": money(run.iva_bs),
        "igtf_bs": money(run.igtf_bs),
        "retencion_bs": money(run.retencion_bs),
        "total_bs": money(run.total_bs),
        "run_hash": run.run_hash,
        "previous_run_id": run.previous_run_id,
        "generated_at": datetime_text(run.generated_at),
        "generated_by": run.generated_by,
        "notes": run.notes,
        "locked_at": datetime_text(run.locked_at),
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
        "source_date": date_text(source_date),
        "doc_no": entry.doc_no,
        "control_no": entry.control_no,
        "party_name": entry.party_name,
        "party_rif": entry.party_rif,
        "party_rif_source": entry.party_rif_source,
        "base_bs": money(entry.base_bs),
        "exempt_bs": money(entry.exempt_bs),
        "iva_bs": money(entry.iva_bs),
        "igtf_bs": money(entry.igtf_bs),
        "total_bs": money(entry.total_bs),
        "aliquot": percent(entry.aliquot),
        "retencion_pct": percent(entry.retencion_pct),
        "retencion_bs": money(entry.retencion_bs),
        "retencion_role": entry.retencion_role,
        "additional_iva_pct": percent(entry.additional_iva_pct),
        "additional_iva_bs": money(entry.additional_iva_bs),
        "bcv_rate_audit": percent(entry.bcv_rate_audit),
        "row_flags": flags(entry.row_flags),
    }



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


@router.get("/api/accounting/tax-profile")
def read_tax_profile(
    store_id: Optional[int] = Query(default=None, ge=1),
    x_store_id: Optional[str] = Header(default=None, alias="X-Store-Id"),
    actor: Actor = Depends(get_current_actor),
    session: Session = Depends(get_session),
):
    _require(actor, "accounting:view")
    store_key = store_key_for_store_id(session, _effective_store_id(store_id, x_store_id))
    return {"profile": _profile_payload(get_tax_profile(session, store_key))}


@router.put("/api/accounting/tax-profile")
def update_tax_profile(
    payload: TaxProfilePayload,
    store_id: Optional[int] = Query(default=None, ge=1),
    x_store_id: Optional[str] = Header(default=None, alias="X-Store-Id"),
    actor: Actor = Depends(get_current_actor),
    session: Session = Depends(get_session),
):
    _require(actor, "accounting:manage")
    store_key = store_key_for_store_id(session, _effective_store_id(store_id, x_store_id))
    try:
        profile = upsert_tax_profile(
            session,
            store_key=store_key,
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
        session.rollback()
        _raise_tax_error(exc)
    log_action(
        session=session,
        username=actor.username,
        role=actor.role,
        action="UPDATE_TAX_PROFILE",
        details=audit_detail('Actualizó perfil fiscal {rif}', rif=profile.rif),
    )
    session.commit()
    session.refresh(profile)
    return {"profile": _profile_payload(profile)}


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
        scope_store_id = store_id_for_tax_profile(session, profile)
        z_reports = [
            z_payload(item)
            for item in collect_z_reports(
                session,
                period_start=run.period_start,
                period_end=run.period_end,
                store_id=scope_store_id,
            )
        ]
        voided = collect_voided_sales_documents(
            session,
            period_start=run.period_start,
            period_end=run.period_end,
            store_id=scope_store_id,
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


@router.get("/api/accounting/tax-periods")
def read_tax_periods(
    reference: Optional[date] = None,
    count: int = Query(12, ge=1, le=60),
    store_id: Optional[int] = Query(default=None, ge=1),
    x_store_id: Optional[str] = Header(default=None, alias="X-Store-Id"),
    actor: Actor = Depends(get_current_actor),
    session: Session = Depends(get_session),
):
    _require(actor, "accounting:view")
    profile = get_tax_profile(session, store_key_for_store_id(session, _effective_store_id(store_id, x_store_id)))
    if profile is None:
        return {
            "profile": None,
            "periods": [],
            "needs_profile": True,
            "needs_frequency": False,
        }
    try:
        periods = list_tax_periods(profile, reference=reference, count=count)
        return {
            "profile": _profile_payload(profile),
            "periods": [
                {
                    **period,
                    "period_start": date_text(period["period_start"]),
                    "period_end": date_text(period["period_end"]),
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


@router.get("/api/accounting/tax-books")
def list_tax_book_runs(
    book: str = Query(...),
    period_start: date = Query(...),
    period_end: date = Query(...),
    store_id: Optional[int] = Query(default=None, ge=1),
    x_store_id: Optional[str] = Header(default=None, alias="X-Store-Id"),
    actor: Actor = Depends(get_current_actor),
    session: Session = Depends(get_session),
):
    _require(actor, "accounting:view")
    book = _parse_book(book)
    if period_end < period_start:
        raise HTTPException(status_code=400, detail="PERIOD_INVALID")
    profile = get_tax_profile(session, store_key_for_store_id(session, _effective_store_id(store_id, x_store_id)))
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
    store_id: Optional[int] = Query(default=None, ge=1),
    x_store_id: Optional[str] = Header(default=None, alias="X-Store-Id"),
    actor: Actor = Depends(get_current_actor),
    session: Session = Depends(get_session),
):
    _require(actor, "accounting:manage")
    book = _parse_book(payload.book)
    store_key = store_key_for_store_id(session, _effective_store_id(store_id, x_store_id))
    try:
        profile = require_tax_profile(session, store_key)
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
    except IntegrityError:
        session.rollback()
        raise HTTPException(
            status_code=409,
            detail={
                "code": "TAX_BOOK_CONFLICT",
                "message": "Otro usuario generó este libro fiscal simultáneamente; recargue e intente de nuevo.",
            },
        )
    log_action(
        session=session,
        username=actor.username,
        role=actor.role,
        action="GENERATE_TAX_BOOK",
        details=(
            audit_detail(
                'Generó {book} {period_start}~{period_end} v{version}',
                book=book,
                period_start=payload.period_start,
                period_end=payload.period_end,
                version=run.version,
            )
        ),
    )
    try:
        session.commit()
    except IntegrityError:
        session.rollback()
        raise HTTPException(
            status_code=409,
            detail={
                "code": "TAX_BOOK_CONFLICT",
                "message": "Otro usuario generó este libro fiscal simultáneamente; recargue e intente de nuevo.",
            },
        )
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
            audit_detail(
                "Bloqueó {book} {period_start}~{period_end} v{version}"
                + (" con excepción Z" if payload.allow_z_exception else ""),
                book=run.book,
                period_start=run.period_start,
                period_end=run.period_end,
                version=run.version,
            )
        ),
    )
    try:
        session.commit()
    except IntegrityError:
        session.rollback()
        raise HTTPException(
            status_code=409,
            detail={
                "code": "TAX_BOOK_CONFLICT",
                "message": "El libro fiscal fue modificado por otro usuario; recargue e intente de nuevo.",
            },
        )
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
            session,
            run,
            actor=actor.username,
            reason=reason,
        )
    except TaxBookError as exc:
        session.rollback()
        _raise_tax_error(exc)
    except IntegrityError:
        session.rollback()
        raise HTTPException(
            status_code=409,
            detail={
                "code": "TAX_BOOK_CONFLICT",
                "message": "Otro usuario reemitió este libro fiscal simultáneamente; recargue e intente de nuevo.",
            },
        )
    log_action(
        session=session,
        username=actor.username,
        role=actor.role,
        action="REISSUE_TAX_BOOK",
        details=(
            audit_detail(
                'Reemitió {book} {period_start}~{period_end} v{version} → v{version2}: {reason}',
                book=run.book,
                period_start=run.period_start,
                period_end=run.period_end,
                version=run.version,
                version2=new_run.version,
                reason=reason,
            )
        ),
    )
    try:
        session.commit()
    except IntegrityError:
        session.rollback()
        raise HTTPException(
            status_code=409,
            detail={
                "code": "TAX_BOOK_CONFLICT",
                "message": "Otro usuario reemitió este libro fiscal simultáneamente; recargue e intente de nuevo.",
            },
        )
    session.refresh(new_run)
    return _detail_payload(session, new_run)


@router.get("/api/accounting/vat-summary")
def read_vat_summary(
    period_start: date = Query(...),
    period_end: date = Query(...),
    store_id: Optional[int] = Query(default=None, ge=1),
    x_store_id: Optional[str] = Header(default=None, alias="X-Store-Id"),
    actor: Actor = Depends(get_current_actor),
    session: Session = Depends(get_session),
):
    _require(actor, "accounting:view")
    if period_end < period_start:
        raise HTTPException(status_code=400, detail="PERIOD_INVALID")
    profile = get_tax_profile(session, store_key_for_store_id(session, _effective_store_id(store_id, x_store_id)))
    if profile is None:
        return {"profile": None, "summary": None}
    sales = _latest_run(session, profile.id, BOOK_SALES, period_start, period_end)
    purchases = _latest_run(
        session,
        profile.id,
        BOOK_PURCHASES,
        period_start,
        period_end,
    )

    def totals(run: Optional[TaxBookRun]) -> dict:
        return {
            "run_id": run.id if run else None,
            "version": run.version if run else None,
            "status": run.status if run else None,
            "base_bs": money(run.base_bs) if run else 0.0,
            "exempt_bs": money(run.exempt_bs) if run else 0.0,
            "iva_bs": money(run.iva_bs) if run else 0.0,
            "igtf_bs": money(run.igtf_bs) if run else 0.0,
            "retencion_bs": money(run.retencion_bs) if run else 0.0,
            "total_bs": money(run.total_bs) if run else 0.0,
        }

    sales_totals = totals(sales)
    purchase_totals = totals(purchases)
    summary = {
        "period_start": date_text(period_start),
        "period_end": date_text(period_end),
        "sales": sales_totals,
        "purchases": purchase_totals,
        "iva_por_pagar_bs": round(
            sales_totals["iva_bs"] - purchase_totals["iva_bs"],
            2,
        ),
        "retencion_neta_bs": round(
            purchase_totals["retencion_bs"] - sales_totals["retencion_bs"],
            2,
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
            audit_detail(
                'Exportó {filename} ({book} {period_start}~{period_end} v{version}, plantilla {template_version})',
                filename=result.filename,
                book=run.book,
                period_start=run.period_start,
                period_end=run.period_end,
                version=run.version,
                template_version=result.template_version,
            )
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
