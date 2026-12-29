"""PR2-A / PR3-A 税务账本服务骨架。

边界：
- 期间频率必须显式来自 `tax_profile`，不从 RIF 或当前日期猜。
- 销售/采购只落快照；代扣比例、免税分类、官方列序、导出格式留给后续 PR。
- `VOIDED` 只进内部 Anuladas 清单；销售锁版前必须与同期 Z 总额对齐。
- 本模块不 commit，调用方负责事务。
"""

from __future__ import annotations

import calendar
import hashlib
import json
import re
from datetime import date, datetime, time, timedelta, timezone
from decimal import Decimal, ROUND_HALF_UP
from typing import Iterable, Optional

from sqlalchemy import or_
from sqlmodel import Session, select
from app.services.money import amount_or_zero as _money, quantize_rate

from app.fiscal.constants import (
    FISCAL_DOC_CREDIT_NOTE,
    FISCAL_DOC_INVOICE,
    FISCAL_STATUS_ISSUED,
    FISCAL_STATUS_MANUAL_ENTERED,
    FISCAL_STATUS_VOIDED,
)
from app.fiscal.models import (
    FiscalDocument,
    FiscalZReport,
    TaxBookEntry,
    TaxBookRun,
    TaxProfile,
)
from app.models import Order, PurchaseOrder, Store, Supplier
from app.fiscal.models import FiscalTerminal
from app.services.tax_store_scope import get_default_store_id, store_id_for_tax_profile
from app.utils.timezone import VENEZUELA_TZ

BOOK_SALES = "SALES"
BOOK_PURCHASES = "PURCHASES"
BOOK_VAT = "VAT"
BOOKS = {BOOK_SALES, BOOK_PURCHASES, BOOK_VAT}

PERIOD_MONTHLY = "MONTHLY"
PERIOD_BIWEEKLY = "BIWEEKLY"
PERIOD_KINDS = {PERIOD_MONTHLY, PERIOD_BIWEEKLY}

TAXPAYER_TYPES = {"UNKNOWN", "ORDINARY", "SPE", "STATE", "PRECIOUS_METALS"}

RUN_DRAFT = "DRAFT"
RUN_LOCKED = "LOCKED"
RUN_REISSUED = "REISSUED"
RUN_STATUSES = {RUN_DRAFT, RUN_LOCKED, RUN_REISSUED}
RUN_FLAG_OK = "OK"
RUN_FLAG_NO_ACTIVITY = "NO_HUBO_ACTIVIDAD"
RUN_FLAG_Z_DIFF_EXCEPTION = "Z_DIFF_EXCEPTION"
Z_REPORT_STATUSES = {"CLOSED", "ISSUED", "RECONCILED", "DIFF"}
Z_DIFF_STATUS = "DIFF"

SPECIAL_WITHHOLDING_TYPES = {"SPE", "STATE", "PRECIOUS_METALS"}
SALES_WITHHOLDING_STANDARD = Decimal("75.0000")
SALES_WITHHOLDING_FULL = Decimal("100.0000")
RIF_PATTERN = re.compile(r"^[VEJG]-?\d{8,9}(-\d)?$", re.IGNORECASE)

ZERO = Decimal("0.00")
CENT = Decimal("0.01")


class TaxBookError(ValueError):
    """服务层可识别的税务账本错误；API 层后续映射为 HTTP 错误。"""

    def __init__(self, code: str, message: str):
        self.code = code
        self.message = message
        super().__init__(message)


def _now_ve() -> datetime:
    return datetime.now(VENEZUELA_TZ).replace(tzinfo=None)


def _rate(value) -> Decimal:
    return quantize_rate(value, default=ZERO)


def today_ve() -> date:
    return datetime.now(VENEZUELA_TZ).date()


def resolve_period(
    period_kind: str,
    reference: Optional[date] = None,
    *,
    tax_start_date: Optional[date] = None,
) -> tuple[date, date]:
    """返回包含 reference 的完整自然月/双周期间。

    首期以 tax_start_date 为锚点：reference 早于起始日时，取包含起始日的期间。
    """
    if period_kind not in PERIOD_KINDS:
        raise TaxBookError("PERIOD_KIND_INVALID", f"Periodo no soportado: {period_kind}")
    anchor = reference or today_ve()
    if tax_start_date and anchor < tax_start_date:
        anchor = tax_start_date

    if period_kind == PERIOD_MONTHLY:
        start = anchor.replace(day=1)
        end = anchor.replace(day=calendar.monthrange(anchor.year, anchor.month)[1])
        return start, end

    if anchor.day <= 15:
        return anchor.replace(day=1), anchor.replace(day=15)
    return anchor.replace(day=16), anchor.replace(
        day=calendar.monthrange(anchor.year, anchor.month)[1]
    )


def list_tax_periods(
    profile: TaxProfile,
    *,
    reference: Optional[date] = None,
    count: int = 18,
) -> list[dict]:
    """按 profile 频率倒序返回最近期间，供 Contabilidad 选择器使用。"""
    frequency = (profile.period_frequency or "").strip().upper()
    if frequency not in PERIOD_KINDS:
        raise TaxBookError(
            "PERIOD_FREQUENCY_MISSING",
            "Configure la frecuencia fiscal (mensual o quincenal) primero.",
        )
    if count < 1 or count > 60:
        raise TaxBookError("PERIOD_COUNT_INVALID", "El número de períodos debe estar entre 1 y 60.")
    anchor = reference or today_ve()
    start, end = resolve_period(
        frequency, anchor, tax_start_date=profile.tax_start_date
    )
    periods: list[dict] = []
    while len(periods) < count:
        label = (
            f"{start.year:04d}-{start.month:02d}"
            if frequency == PERIOD_MONTHLY
            else f"{start.year:04d}-{start.month:02d}-Q{1 if start.day == 1 else 2}"
        )
        periods.append(
            {
                "period_start": start,
                "period_end": end,
                "period_kind": frequency,
                "label": label,
            }
        )
        if profile.tax_start_date and start <= profile.tax_start_date:
            break
        previous_start, previous_end = resolve_period(
            frequency,
            start - timedelta(days=1),
            tax_start_date=profile.tax_start_date,
        )
        if previous_start >= start:
            break
        start, end = previous_start, previous_end
    return periods


def _fiscal_bounds(start: date, end: date) -> tuple[datetime, datetime]:
    """FiscalDocument 的时间是委内瑞拉本地 naive 时间。"""
    return datetime.combine(start, time.min), datetime.combine(end + timedelta(days=1), time.min)


def _purchase_bounds_utc(start: date, end: date) -> tuple[datetime, datetime]:
    """PurchaseOrder.created_at/received_at 是 UTC naive 时间。"""
    start_ve = datetime.combine(start, time.min, tzinfo=VENEZUELA_TZ)
    end_ve = datetime.combine(end + timedelta(days=1), time.min, tzinfo=VENEZUELA_TZ)
    return (
        start_ve.astimezone(timezone.utc).replace(tzinfo=None),
        end_ve.astimezone(timezone.utc).replace(tzinfo=None),
    )


def _fiscal_date(doc: FiscalDocument) -> date:
    value = doc.fiscal_issued_at or doc.created_at
    if value.tzinfo is None:
        return value.date()
    return value.astimezone(VENEZUELA_TZ).date()


def _purchase_date(order: PurchaseOrder) -> date:
    value = order.received_at or order.created_at
    if value.tzinfo is None:
        value = value.replace(tzinfo=timezone.utc)
    return value.astimezone(VENEZUELA_TZ).date()


def get_tax_profile(session: Session, store_key: str = "default") -> Optional[TaxProfile]:
    return session.exec(
        select(TaxProfile).where(TaxProfile.store_key == store_key)
    ).first()


def require_tax_profile(session: Session, store_key: str = "default") -> TaxProfile:
    profile = get_tax_profile(session, store_key)
    if profile is None:
        raise TaxBookError(
            "TAX_PROFILE_MISSING",
            "Configure la identidad fiscal antes de generar libros.",
        )
    return profile


def upsert_tax_profile(
    session: Session,
    *,
    store_key: str = "default",
    legal_name: str,
    rif: str,
    taxpayer_type: str = "UNKNOWN",
    period_frequency: Optional[str] = None,
    tax_start_date: Optional[date] = None,
    spe_valid_until: Optional[date] = None,
    default_aliquot: Decimal = Decimal("16.0000"),
    status: str = "ACTIVE",
) -> TaxProfile:
    """创建/更新本店税务身份；SPE 明确时强制双周，未明确不填默认频率。"""
    legal_name = (legal_name or "").strip()
    rif = (rif or "").strip()
    taxpayer_type = (taxpayer_type or "UNKNOWN").strip().upper()
    period_frequency = period_frequency.strip().upper() if period_frequency else None
    status = (status or "ACTIVE").strip().upper()
    if not legal_name or not rif:
        raise TaxBookError("TAX_PROFILE_IDENTITY_REQUIRED", "Nombre legal y RIF son obligatorios.")
    if taxpayer_type not in TAXPAYER_TYPES:
        raise TaxBookError("TAXPAYER_TYPE_INVALID", f"Tipo de contribuyente inválido: {taxpayer_type}")
    if period_frequency is not None and period_frequency not in PERIOD_KINDS:
        raise TaxBookError("PERIOD_KIND_INVALID", f"Periodo no soportado: {period_frequency}")
    if status not in {"ACTIVE", "INACTIVE"}:
        raise TaxBookError("TAX_PROFILE_STATUS_INVALID", f"Estado inválido: {status}")
    if default_aliquot < 0 or default_aliquot > 100:
        raise TaxBookError("ALIQUOT_INVALID", "El porcentaje de IVA debe estar entre 0 y 100.")

    normalized_frequency = period_frequency
    if taxpayer_type == "SPE":
        if normalized_frequency is None:
            normalized_frequency = PERIOD_BIWEEKLY
        elif normalized_frequency != PERIOD_BIWEEKLY:
            raise TaxBookError(
                "SPE_REQUIRES_BIWEEKLY",
                "Un contribuyente especial debe declarar por quincena.",
            )

    profile = get_tax_profile(session, store_key)
    if profile is None:
        profile = TaxProfile(store_key=store_key, legal_name=legal_name, rif=rif)
    profile.legal_name = legal_name
    profile.rif = rif
    profile.taxpayer_type = taxpayer_type
    profile.period_frequency = normalized_frequency
    profile.tax_start_date = tax_start_date
    profile.spe_valid_until = spe_valid_until
    profile.default_aliquot = _rate(default_aliquot)
    profile.status = status
    profile.updated_at = _now_ve()
    session.add(profile)
    session.flush()
    return profile


def validate_period(profile: TaxProfile, start: date, end: date) -> str:
    """校验期间是否为该 profile 的完整期间；返回 period_kind。"""
    if profile.status != "ACTIVE":
        raise TaxBookError("TAX_PROFILE_INACTIVE", "La identidad fiscal está inactiva.")
    if start > end:
        raise TaxBookError("PERIOD_RANGE_INVALID", "El período termina antes de iniciar.")
    frequency = (profile.period_frequency or "").strip().upper()
    if frequency not in PERIOD_KINDS:
        raise TaxBookError(
            "TAX_PROFILE_PERIOD_MISSING",
            "Defina la frecuencia de declaración (mensual o quincenal).",
        )
    expected_start, expected_end = resolve_period(
        frequency, start, tax_start_date=profile.tax_start_date
    )
    if (start, end) != (expected_start, expected_end):
        raise TaxBookError(
            "PERIOD_NOT_ALIGNED",
            "El período no coincide con la frecuencia fiscal configurada.",
        )
    return frequency


def create_tax_book_run(
    session: Session,
    profile: TaxProfile,
    *,
    book: str,
    period_start: date,
    period_end: date,
    previous_run_id: Optional[int] = None,
) -> TaxBookRun:
    if book not in BOOKS:
        raise TaxBookError("BOOK_INVALID", f"Libro no soportado: {book}")
    period_kind = validate_period(profile, period_start, period_end)

    previous = session.get(TaxBookRun, previous_run_id) if previous_run_id else None
    if previous_run_id and previous is None:
        raise TaxBookError("PREVIOUS_RUN_NOT_FOUND", "No existe el run anterior.")
    if previous and (
        previous.tax_profile_id != profile.id
        or previous.book != book
        or previous.period_start != period_start
        or previous.period_end != period_end
    ):
        raise TaxBookError("PREVIOUS_RUN_MISMATCH", "El run anterior no pertenece a este período.")

    runs = session.exec(
        select(TaxBookRun)
        .where(
            TaxBookRun.tax_profile_id == profile.id,
            TaxBookRun.book == book,
            TaxBookRun.period_start == period_start,
            TaxBookRun.period_end == period_end,
        )
        .order_by(TaxBookRun.version.desc(), TaxBookRun.id.desc())
        .with_for_update()
    ).all()
    if any(run.status == RUN_DRAFT for run in runs) and previous is None:
        raise TaxBookError("RUN_DRAFT_EXISTS", "Ya existe un borrador para este período.")
    if runs and runs[0].status == RUN_LOCKED and previous is None:
        raise TaxBookError("RUN_ALREADY_LOCKED", "El período ya está bloqueado; use reemisión.")
    if previous and previous.status not in {RUN_LOCKED, RUN_REISSUED}:
        raise TaxBookError("PREVIOUS_RUN_NOT_LOCKED", "Solo se reemite un run bloqueado.")
    if previous and previous.status == RUN_REISSUED:
        raise TaxBookError("PREVIOUS_RUN_REISSUED", "El run anterior ya fue reemitido.")

    version = (runs[0].version + 1) if runs else 1
    if previous and version != previous.version + 1:
        version = previous.version + 1

    run = TaxBookRun(
        tax_profile_id=profile.id,
        book=book,
        period_start=period_start,
        period_end=period_end,
        period_kind=period_kind,
        version=version,
        status=RUN_DRAFT,
        previous_run_id=previous.id if previous else None,
    )
    session.add(run)
    session.flush()
    return run


def _entry_flags(*flags: Optional[str]) -> Optional[str]:
    clean = []
    seen = set()
    for flag in flags:
        if flag and flag not in seen:
            seen.add(flag)
            clean.append(flag)
    return json.dumps(clean, ensure_ascii=False) if clean else None


def _aliquot(base: Decimal, iva: Decimal) -> Decimal:
    if base == 0:
        return Decimal("0.0000")
    return (iva / base * Decimal("100")).quantize(Decimal("0.0001"), rounding=ROUND_HALF_UP)


def is_valid_rif(value: Optional[str]) -> bool:
    """SENIAT RIF：V/E/J/G，8–9 位数字，末位校验位可带横杠。"""
    return bool(RIF_PATTERN.match((value or "").strip()))


def _sales_withholding(
    doc: FiscalDocument,
    profile: TaxProfile,
) -> tuple[Decimal, Decimal, list[str]]:
    """销售侧 IVA 代扣：特殊客户 75%，形式要件缺失升 100%。"""
    client_type = (doc.client_tax_agent_type or "NONE").strip().upper()
    if client_type not in SPECIAL_WITHHOLDING_TYPES:
        return Decimal("0.0000"), ZERO, []

    base = _money(doc.base_total_bs)
    exempt = _money(doc.exempt_total_bs)
    iva = _money(doc.tax_total_bs)
    igtf = _money(doc.igtf_total_bs)
    total = _money(doc.total_bs)
    defects: list[str] = []

    if not is_valid_rif(doc.client_rif):
        defects.append("CLIENT_RIF_INVALID")
    if not is_valid_rif(profile.rif):
        defects.append("COMPANY_RIF_INVALID")
    if not (doc.fiscal_control_no or "").strip():
        defects.append("CONTROL_NO_MISSING")
    if not (doc.fiscal_invoice_no or "").strip():
        defects.append("INVOICE_NO_MISSING")
    if base > 0 and iva == 0:
        defects.append("IVA_NOT_BROKEN_OUT")
    if _rate(doc.bcv_rate) == 0:
        defects.append("RATE_MISSING")
    if base + exempt + iva + igtf != total:
        defects.append("TOTAL_MISMATCH")

    pct = SALES_WITHHOLDING_FULL if defects else SALES_WITHHOLDING_STANDARD
    amount = (iva * pct / Decimal("100")).quantize(CENT, rounding=ROUND_HALF_UP)
    flags = [f"RETENCION_{pct.to_integral_value():.0f}", *defects]
    if not defects:
        flags.append("RETENCION_STANDARD")
    else:
        flags.append("RETENCION_FORM_DEFECT")
    return _rate(pct), amount, flags


def _purchase_withholding(
    order: PurchaseOrder,
    profile: TaxProfile,
    *,
    base: Decimal,
    iva: Decimal,
    igtf: Decimal,
    total: Decimal,
    party_rif: Optional[str],
) -> tuple[Decimal, Decimal, list[str]]:
    """采购侧 IVA 代扣：只有本店明确为特殊纳税人时才计算。"""
    stored_pct = _rate(order.retencion_pct)
    stored_amount = _money(order.retencion_iva_bs)
    taxpayer_type = (profile.taxpayer_type or "UNKNOWN").strip().upper()
    flags: list[str] = []

    if taxpayer_type not in SPECIAL_WITHHOLDING_TYPES:
        pct, amount = Decimal("0.0000"), ZERO
        if taxpayer_type == "UNKNOWN":
            flags.append("PURCHASE_WITHHOLDING_IDENTITY_UNKNOWN")
    else:
        defects: list[str] = []
        if not is_valid_rif(party_rif):
            defects.append("SUPPLIER_RIF_INVALID")
        if not (order.supplier_invoice_no or "").strip():
            defects.append("INVOICE_NO_MISSING")
        if base > 0 and iva == 0:
            defects.append("IVA_NOT_BROKEN_OUT")
        if _rate(order.bcv_rate) == 0:
            defects.append("RATE_MISSING")
        if base + iva + igtf != total:
            defects.append("TOTAL_MISMATCH")
        pct = SALES_WITHHOLDING_FULL if defects else SALES_WITHHOLDING_STANDARD
        amount = (iva * pct / Decimal("100")).quantize(CENT, rounding=ROUND_HALF_UP)
        flags.extend([f"PURCHASE_RETENCION_{int(pct)}", *defects])
        flags.append(
            "PURCHASE_RETENCION_FORM_DEFECT"
            if defects
            else "PURCHASE_RETENCION_STANDARD"
        )

    if amount == ZERO and (stored_pct != 0 or stored_amount != 0):
        pct = stored_pct
        amount = stored_amount
        flags.append("RETENCION_STORED")
    elif stored_amount != 0 and stored_amount != amount:
        flags.append("RETENCION_STORED_MISMATCH")

    return pct, amount, flags


def _sales_withholding_for_entry(
    doc: FiscalDocument,
    profile: TaxProfile,
    parent: Optional[FiscalDocument],
) -> tuple[Decimal, Decimal, list[str]]:
    """返回账本行的代扣比例/金额；贷项单按原票反向冲回。"""
    stored_pct = _rate(doc.retencion_pct)
    stored_amount = _money(doc.retencion_iva_bs)

    if doc.document_type == FISCAL_DOC_CREDIT_NOTE:
        if parent is not None:
            pct, parent_amount, flags = _sales_withholding_for_entry(
                parent, profile, None
            )
            parent_iva = abs(_money(parent.tax_total_bs))
            credit_iva = abs(_money(doc.tax_total_bs))
            if parent_iva > 0:
                ratio = credit_iva / parent_iva
                amount = -(abs(parent_amount) * ratio).quantize(
                    CENT, rounding=ROUND_HALF_UP
                )
            else:
                amount = -abs(parent_amount)
            flags.append("RETENCION_REVERSED")
        else:
            pct, amount, flags = stored_pct, -abs(stored_amount), [
                "CREDIT_NOTE_PARENT_MISSING"
            ]
    else:
        pct, amount, flags = _sales_withholding(doc, profile)

    # 迁移/手工回填的历史单据可能只有快照字段，没有客户类型；保留已录入值。
    if amount == ZERO and (stored_pct != 0 or stored_amount != 0):
        pct = stored_pct
        amount = -abs(stored_amount) if doc.document_type == FISCAL_DOC_CREDIT_NOTE else stored_amount
        flags.append("RETENCION_STORED")
    elif stored_amount != 0 and stored_amount != amount:
        flags.append("RETENCION_STORED_MISMATCH")

    return pct, amount, flags


def _fiscal_entry(
    doc: FiscalDocument,
    *,
    profile: TaxProfile,
    parent: Optional[FiscalDocument] = None,
) -> TaxBookEntry:
    base = _money(doc.base_total_bs)
    exempt = _money(doc.exempt_total_bs)
    iva = _money(doc.tax_total_bs)
    igtf = _money(doc.igtf_total_bs)
    total = _money(doc.total_bs)
    flags = []
    if doc.fiscal_control_no in (None, "") and doc.document_type == FISCAL_DOC_INVOICE:
        flags.append("CONTROL_NO_MISSING")
    if base + exempt + iva + igtf != total:
        flags.append("TOTAL_MISMATCH")
    if _rate(doc.bcv_rate) == 0:
        flags.append("RATE_MISSING")
    if doc.document_type == FISCAL_DOC_CREDIT_NOTE:
        flags.append("CREDIT_NOTE")
        if doc.parent_document_id:
            flags.append(f"PARENT_DOCUMENT_ID:{doc.parent_document_id}")
    if exempt != 0:
        flags.append("EXEMPT")
        if base != 0 and iva != 0:
            flags.append("EXEMPT_WITH_IVA")

    retencion_pct, retencion, withholding_flags = _sales_withholding_for_entry(
        doc, profile, parent
    )
    flags.extend(withholding_flags)
    return TaxBookEntry(
        run_id=0,
        source_type="FISCAL_DOCUMENT",
        source_id=doc.id,
        source_order_id=doc.order_id,
        doc_no=doc.fiscal_invoice_no,
        control_no=doc.fiscal_control_no,
        party_name=(doc.client_name or "Cliente general").strip(),
        party_rif=(doc.client_rif or "").strip() or None,
        party_rif_source="SNAPSHOT" if doc.client_rif else "MISSING",
        base_bs=base,
        exempt_bs=exempt,
        iva_bs=iva,
        igtf_bs=igtf,
        total_bs=total,
        aliquot=_aliquot(base, iva),
        retencion_pct=retencion_pct,
        retencion_bs=retencion,
        retencion_role="WITHHELD_FROM_US" if retencion != 0 else "NONE",
        additional_iva_pct=_rate(doc.additional_iva_pct),
        additional_iva_bs=_money(doc.additional_iva_bs),
        bcv_rate_audit=_rate(doc.bcv_rate),
        row_flags=_entry_flags(*flags),
    )


def _filter_sales_docs_by_store(
    session: Session,
    docs: list[FiscalDocument],
    store_id: Optional[int],
) -> list[FiscalDocument]:
    """按门店过滤税控单据：订单归属门店优先，其次终端归属，最后回落默认门店。"""
    if store_id is None or not docs:
        return docs
    default_id = get_default_store_id(session)
    order_ids = {doc.order_id for doc in docs if doc.order_id}
    order_store = {}
    if order_ids:
        for oid, sid in session.exec(select(Order.id, Order.store_id).where(Order.id.in_(order_ids))).all():
            order_store[oid] = sid
    terminal_ids = {doc.terminal_id for doc in docs if doc.terminal_id}
    terminal_store = {}
    if terminal_ids:
        for tid, sid in session.exec(
            select(FiscalTerminal.id, FiscalTerminal.store_id).where(FiscalTerminal.id.in_(terminal_ids))
        ).all():
            terminal_store[tid] = sid
    out = []
    for doc in docs:
        sid = order_store.get(doc.order_id) if doc.order_id else None
        if sid is None and doc.terminal_id:
            sid = terminal_store.get(doc.terminal_id)
        if sid is None:
            sid = default_id
        if sid == store_id:
            out.append(doc)
    return out


def collect_sales_entries(
    session: Session,
    *,
    period_start: date,
    period_end: date,
    profile: TaxProfile,
    store_id: Optional[int] = None,
) -> list[TaxBookEntry]:
    """从税控发票/贷项单取快照；不读内部单，不重算金额。"""
    start_dt, end_dt = _fiscal_bounds(period_start, period_end)
    docs = session.exec(
        select(FiscalDocument)
        .where(
            FiscalDocument.status.in_((FISCAL_STATUS_ISSUED, FISCAL_STATUS_MANUAL_ENTERED)),
            or_(
                (FiscalDocument.fiscal_issued_at >= start_dt)
                & (FiscalDocument.fiscal_issued_at < end_dt),
                (FiscalDocument.fiscal_issued_at.is_(None))
                & (FiscalDocument.created_at >= start_dt)
                & (FiscalDocument.created_at < end_dt),
            ),
        )
        .order_by(FiscalDocument.fiscal_issued_at.asc(), FiscalDocument.id.asc())
    ).all()
    docs = [doc for doc in docs if period_start <= _fiscal_date(doc) <= period_end]
    docs = _filter_sales_docs_by_store(session, docs, store_id)
    parent_ids = {
        doc.parent_document_id
        for doc in docs
        if doc.document_type == FISCAL_DOC_CREDIT_NOTE and doc.parent_document_id
    }
    parents = {
        parent.id: parent
        for parent in (
            session.exec(
                select(FiscalDocument).where(FiscalDocument.id.in_(parent_ids))
            ).all()
            if parent_ids
            else []
        )
    }
    return [
        _fiscal_entry(
            doc,
            profile=profile,
            parent=parents.get(doc.parent_document_id) if doc.parent_document_id else None,
        )
        for doc in docs
    ]


def collect_voided_sales_documents(
    session: Session,
    *,
    period_start: date,
    period_end: date,
    store_id: Optional[int] = None,
) -> list[dict]:
    """返回期间内 VOIDED 税控票，只供内部 Anuladas 清单；不进入合计。"""
    start_dt, end_dt = _fiscal_bounds(period_start, period_end)
    docs = session.exec(
        select(FiscalDocument)
        .where(
            FiscalDocument.status == FISCAL_STATUS_VOIDED,
            or_(
                (FiscalDocument.fiscal_issued_at >= start_dt)
                & (FiscalDocument.fiscal_issued_at < end_dt),
                (FiscalDocument.fiscal_issued_at.is_(None))
                & (FiscalDocument.created_at >= start_dt)
                & (FiscalDocument.created_at < end_dt),
            ),
        )
        .order_by(FiscalDocument.fiscal_issued_at.asc(), FiscalDocument.id.asc())
    ).all()
    docs = [doc for doc in docs if period_start <= _fiscal_date(doc) <= period_end]
    docs = _filter_sales_docs_by_store(session, docs, store_id)
    return [
        {
            "source_type": "FISCAL_DOCUMENT",
            "source_id": doc.id,
            "document_type": doc.document_type,
            "doc_no": doc.fiscal_invoice_no,
            "control_no": doc.fiscal_control_no,
            "party_name": (doc.client_name or "Cliente general").strip(),
            "party_rif": (doc.client_rif or "").strip() or None,
            "total_bs": _money(doc.total_bs),
            "void_reason": (doc.manual_reason or doc.error_message or "").strip(),
            "parent_document_id": doc.parent_document_id,
        }
        for doc in docs
    ]


def _purchase_entry(
    order: PurchaseOrder,
    supplier: Optional[Supplier],
    *,
    profile: TaxProfile,
) -> TaxBookEntry:
    rate = _rate(order.bcv_rate)
    base_usd = _money(order.base_amount_usd)
    iva_usd = _money(order.iva_amount_usd)
    igtf_usd = _money(order.igtf_amount_usd)
    total_usd = _money(order.total_amount_usd)
    if base_usd == 0:
        base_usd = total_usd - iva_usd - igtf_usd
    if total_usd == 0:
        total_usd = base_usd + iva_usd + igtf_usd

    base = _money(base_usd * rate)
    iva = _money(iva_usd * rate)
    igtf = _money(igtf_usd * rate)
    total = _money(total_usd * rate)
    flags = []
    if not (order.supplier_rif_snapshot or (supplier and supplier.rif_or_cedula)):
        flags.append("RIF_MISSING")
    if rate == 0:
        flags.append("RATE_MISSING")
    if base + iva + igtf != total:
        flags.append("TOTAL_MISMATCH")
    snapshot_name = (order.supplier_name_snapshot or "").strip()
    snapshot_rif = (order.supplier_rif_snapshot or "").strip()
    party_name = snapshot_name or (supplier.name if supplier else "") or "Proveedor"
    party_rif = snapshot_rif or ((supplier.rif_or_cedula or "").strip() if supplier else "")
    retencion_pct, retencion, withholding_flags = _purchase_withholding(
        order,
        profile,
        base=base,
        iva=iva,
        igtf=igtf,
        total=total,
        party_rif=party_rif,
    )
    flags.extend(withholding_flags)
    return TaxBookEntry(
        run_id=0,
        source_type="PURCHASE_ORDER",
        source_id=order.id,
        source_order_id=None,
        doc_no=order.supplier_invoice_no,
        control_no=None,
        party_name=party_name,
        party_rif=party_rif or None,
        party_rif_source="SNAPSHOT" if snapshot_rif else ("CURRENT" if party_rif else "MISSING"),
        base_bs=base,
        exempt_bs=ZERO,
        iva_bs=iva,
        igtf_bs=igtf,
        total_bs=total,
        aliquot=_aliquot(base, iva),
        retencion_pct=retencion_pct,
        retencion_bs=retencion,
        retencion_role="WITHHELD_BY_US" if retencion != 0 else "NONE",
        additional_iva_pct=Decimal("0.0000"),
        additional_iva_bs=ZERO,
        bcv_rate_audit=rate,
        row_flags=_entry_flags(*flags),
    )


def collect_purchase_entries(
    session: Session,
    *,
    period_start: date,
    period_end: date,
    profile: TaxProfile,
    store_id: Optional[int] = None,
) -> list[TaxBookEntry]:
    """从已收货、已登记供应商发票的采购单取快照。"""
    start_utc, end_utc = _purchase_bounds_utc(period_start, period_end)
    orders = session.exec(
        select(PurchaseOrder)
        .where(
            PurchaseOrder.status.in_(("RECEIVED", "PARTIALLY_RECEIVED")),
            PurchaseOrder.supplier_invoice_no.is_not(None),
            PurchaseOrder.supplier_invoice_no != "",
            or_(
                (PurchaseOrder.received_at >= start_utc)
                & (PurchaseOrder.received_at < end_utc),
                (PurchaseOrder.received_at.is_(None))
                & (PurchaseOrder.created_at >= start_utc)
                & (PurchaseOrder.created_at < end_utc),
            ),
        )
        .order_by(PurchaseOrder.created_at.asc(), PurchaseOrder.id.asc())
    ).all()
    orders = [order for order in orders if period_start <= _purchase_date(order) <= period_end]
    if store_id is not None:
        default_id = get_default_store_id(session)
        orders = [
            order for order in orders
            if (order.store_id if order.store_id is not None else default_id) == store_id
        ]
    supplier_ids = {order.supplier_id for order in orders if order.supplier_id}
    suppliers = {
        supplier.id: supplier
        for supplier in (
            session.exec(select(Supplier).where(Supplier.id.in_(supplier_ids))).all()
            if supplier_ids
            else []
        )
    }
    return [
        _purchase_entry(order, suppliers.get(order.supplier_id), profile=profile)
        for order in orders
    ]


def collect_z_reports(
    session: Session,
    *,
    period_start: date,
    period_end: date,
    store_id: Optional[int] = None,
) -> list[FiscalZReport]:
    """取期间内 Z 报告（含 DIFF）；DIFF 由 reconcile_z 显式阻断锁版。

    以前把 DIFF 直接过滤掉，导致导入时支持的 CON_DIFERENCIA 既不在列表里
    出现、也不参与 can_lock；锁定可被静默绕过。
    """
    start_dt, end_dt = _fiscal_bounds(period_start, period_end)
    reports = session.exec(
        select(FiscalZReport)
        .where(
            FiscalZReport.status.in_(Z_REPORT_STATUSES),
            FiscalZReport.business_date >= start_dt,
            FiscalZReport.business_date < end_dt,
        )
        .order_by(FiscalZReport.business_date.asc(), FiscalZReport.id.asc())
    ).all()
    if store_id is None:
        return reports
    default_id = get_default_store_id(session)
    terminal_ids = {report.terminal_id for report in reports if report.terminal_id}
    terminal_store = {}
    if terminal_ids:
        for tid, sid in session.exec(
            select(FiscalTerminal.id, FiscalTerminal.store_id).where(FiscalTerminal.id.in_(terminal_ids))
        ).all():
            terminal_store[tid] = sid
    return [
        report
        for report in reports
        if (terminal_store.get(report.terminal_id) if terminal_store.get(report.terminal_id) is not None else default_id) == store_id
    ]


def reconcile_z(session: Session, run: TaxBookRun) -> dict:
    """Libro de Ventas 与同期 Z 报告按含 IVA/IGTF 的票面总额对账。"""
    libro_total = _money(run.total_bs)
    if run.book != BOOK_SALES:
        return {
            "book": run.book,
            "period_start": run.period_start.isoformat(),
            "period_end": run.period_end.isoformat(),
            "libro_total_bs": libro_total,
            "z_total_bs": ZERO,
            "z_diff_bs": ZERO,
            "z_report_count": 0,
            "z_report_ids": [],
            "status": "NOT_APPLICABLE",
            "can_lock": True,
        }
    profile = session.get(TaxProfile, run.tax_profile_id)
    reports = collect_z_reports(
        session,
        period_start=run.period_start,
        period_end=run.period_end,
        store_id=store_id_for_tax_profile(session, profile),
    )
    z_total = sum((_money(report.total_bs) for report in reports), ZERO)
    diff = (libro_total - z_total).quantize(CENT)
    diff_reports = [report for report in reports if report.status == Z_DIFF_STATUS]
    if not reports:
        status = "NO_Z_REPORT"
    elif diff_reports:
        status = "Z_DIFF_PRESENT" if diff == 0 else "MISMATCH"
    elif diff == 0:
        status = "MATCH"
    else:
        status = "MISMATCH"
    return {
        "book": run.book,
        "period_start": run.period_start.isoformat(),
        "period_end": run.period_end.isoformat(),
        "libro_total_bs": libro_total,
        "z_total_bs": z_total,
        "z_diff_bs": diff,
        "z_report_count": len(reports),
        "z_report_ids": [report.id for report in reports],
        "z_diff_report_ids": [report.id for report in diff_reports],
        "status": status,
        # Un período con movimientos no puede quedar sin Z (aunque el neto sea
        # 0). Un Z marcado DIFF tampoco puede quedar oculto: exige la excepción
        # explícita de lock_tax_book_run (allow_z_exception + motivo).
        "can_lock": (
            diff == 0
            and not diff_reports
            and (bool(reports) or run.is_empty)
        ),
    }


def validate_z_reconciliation(session: Session, run: TaxBookRun) -> dict:
    result = reconcile_z(session, run)
    if not result["can_lock"]:
        raise TaxBookError(
            "Z_RECONCILIATION_FAILED",
            "El Libro de Ventas no cuadra con los reportes Z: "
            f"libro {result['libro_total_bs']} / Z {result['z_total_bs']} "
            f"/ diferencia {result['z_diff_bs']}.",
        )
    return result


def add_entries(
    session: Session,
    run: TaxBookRun,
    entries: Iterable[TaxBookEntry],
) -> list[TaxBookEntry]:
    if run.status != RUN_DRAFT:
        raise TaxBookError("RUN_NOT_DRAFT", "Solo se pueden agregar líneas a un borrador.")
    saved = []
    for entry in entries:
        entry.run_id = run.id
        session.add(entry)
        saved.append(entry)
    session.flush()
    recalculate_run(session, run)
    return saved


def recalculate_run(session: Session, run: TaxBookRun) -> TaxBookRun:
    entries = session.exec(
        select(TaxBookEntry).where(TaxBookEntry.run_id == run.id)
    ).all()
    for field in ("base_bs", "exempt_bs", "iva_bs", "igtf_bs", "retencion_bs", "total_bs"):
        setattr(
            run,
            field,
            sum((getattr(entry, field) or ZERO for entry in entries), ZERO).quantize(CENT),
        )
    run.is_empty = len(entries) == 0
    run.updated_at = _now_ve()
    session.add(run)
    session.flush()
    return run


def _canonical_entry(entry: TaxBookEntry) -> dict:
    return {
        "source_type": entry.source_type,
        "source_id": entry.source_id,
        "source_order_id": entry.source_order_id or 0,
        "doc_no": entry.doc_no or "",
        "control_no": entry.control_no or "",
        "party_rif": entry.party_rif or "",
        "party_name": entry.party_name or "",
        "party_rif_source": entry.party_rif_source or "",
        "base_bs": str(entry.base_bs),
        "exempt_bs": str(entry.exempt_bs),
        "iva_bs": str(entry.iva_bs),
        "igtf_bs": str(entry.igtf_bs),
        "total_bs": str(entry.total_bs),
        "aliquot": str(entry.aliquot),
        "retencion_pct": str(entry.retencion_pct),
        "retencion_bs": str(entry.retencion_bs),
        "retencion_role": entry.retencion_role or "",
        "additional_iva_pct": str(entry.additional_iva_pct),
        "additional_iva_bs": str(entry.additional_iva_bs),
        "bcv_rate_audit": str(entry.bcv_rate_audit),
        "row_flags": entry.row_flags or "",
    }


def _legacy_canonical_entry(entry: TaxBookEntry) -> dict:
    """Hash v1 (pre-audit) payload: only fields the old canonicalizer covered.

    Los libros LOCKED anteriores al auditor tienen run_hash calculado con este
    payload. No se pueden invalidar al actualizar: se acepta también este hash
    (el nuevo sigue detectando cambios de los campos extra). Un run nuevo siempre
    usa _canonical_entry v2.
    """
    return {
        "source_type": entry.source_type,
        "source_id": entry.source_id,
        "doc_no": entry.doc_no or "",
        "control_no": entry.control_no or "",
        "party_rif": entry.party_rif or "",
        "party_name": entry.party_name or "",
        "base_bs": str(entry.base_bs),
        "exempt_bs": str(entry.exempt_bs),
        "iva_bs": str(entry.iva_bs),
        "igtf_bs": str(entry.igtf_bs),
        "total_bs": str(entry.total_bs),
        "retencion_bs": str(entry.retencion_bs),
        "row_flags": entry.row_flags or "",
    }


def _run_hash_with_canonical(session: Session, run: TaxBookRun, canonical) -> str:
    entries = session.exec(
        select(TaxBookEntry)
        .where(TaxBookEntry.run_id == run.id)
        .order_by(TaxBookEntry.source_type.asc(), TaxBookEntry.source_id.asc())
    ).all()
    payload = {
        "book": run.book,
        "period_start": run.period_start.isoformat(),
        "period_end": run.period_end.isoformat(),
        "version": run.version,
        "status_flag": run.status_flag or "",
        "notes": run.notes or "",
        "entries": [canonical(entry) for entry in entries],
    }
    raw = json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def compute_run_hash(session: Session, run: TaxBookRun) -> str:
    return _run_hash_with_canonical(session, run, _canonical_entry)


def compute_legacy_run_hash(session: Session, run: TaxBookRun) -> str:
    return _run_hash_with_canonical(session, run, _legacy_canonical_entry)


def run_hash_matches(session: Session, run: TaxBookRun) -> bool:
    """Acepta v2 y el v1 de libros ya bloqueados antes de esta auditoría."""
    if not run.run_hash:
        return True
    return run.run_hash in (
        compute_run_hash(session, run),
        compute_legacy_run_hash(session, run),
    )


def validate_run_balances(session: Session, run: TaxBookRun) -> None:
    entries = session.exec(
        select(TaxBookEntry).where(TaxBookEntry.run_id == run.id)
    ).all()
    for entry in entries:
        expected = (
            (entry.base_bs or ZERO)
            + (entry.exempt_bs or ZERO)
            + (entry.iva_bs or ZERO)
            + (entry.igtf_bs or ZERO)
        ).quantize(CENT)
        if expected != (entry.total_bs or ZERO).quantize(CENT):
            raise TaxBookError(
                "RUN_BALANCE_MISMATCH",
                f"La línea {entry.source_type}:{entry.source_id} no cuadra.",
            )


def _append_note(existing: Optional[str], note: str) -> str:
    current = (existing or "").strip()
    return f"{current}\n{note}" if current else note


def lock_tax_book_run(
    session: Session,
    run: TaxBookRun,
    *,
    actor: str,
    allow_z_exception: bool = False,
    z_exception_reason: Optional[str] = None,
) -> TaxBookRun:
    if run.id is not None:
        locked = session.exec(
            select(TaxBookRun).where(TaxBookRun.id == run.id).with_for_update()
        ).first()
        if locked is not None:
            run = locked
    if run.status != RUN_DRAFT:
        raise TaxBookError("RUN_NOT_DRAFT", "Solo se bloquea un borrador.")
    recalculate_run(session, run)
    validate_run_balances(session, run)
    z_result = reconcile_z(session, run)
    exception_reason = (z_exception_reason or "").strip()
    if not z_result["can_lock"]:
        if not allow_z_exception or not exception_reason:
            raise TaxBookError(
                "Z_RECONCILIATION_FAILED",
                "El Libro de Ventas no cuadra con los reportes Z: "
                f"libro {z_result['libro_total_bs']} / Z {z_result['z_total_bs']} "
                f"/ diferencia {z_result['z_diff_bs']}.",
            )
        run.status_flag = RUN_FLAG_Z_DIFF_EXCEPTION
        run.notes = _append_note(
            run.notes,
            "Excepción de diferencia Z aprobada "
            f"({run.period_start.isoformat()} / {run.period_end.isoformat()}): "
            f"libro {z_result['libro_total_bs']} / Z {z_result['z_total_bs']} "
            f"/ diferencia {z_result['z_diff_bs']}. Motivo: {exception_reason}",
        )
    else:
        run.status_flag = RUN_FLAG_NO_ACTIVITY if run.is_empty else RUN_FLAG_OK
    run.status = RUN_LOCKED
    run.run_hash = compute_run_hash(session, run)
    run.locked_at = _now_ve()
    run.locked_by = actor
    run.updated_at = _now_ve()
    session.add(run)
    session.flush()
    return run


def reissue_tax_book_run(
    session: Session,
    run: TaxBookRun,
    *,
    actor: str,
    reason: Optional[str] = None,
) -> TaxBookRun:
    if run.id is not None:
        locked = session.exec(
            select(TaxBookRun).where(TaxBookRun.id == run.id).with_for_update()
        ).first()
        if locked is not None:
            run = locked
    if run.status != RUN_LOCKED:
        raise TaxBookError("RUN_NOT_LOCKED", "Solo se reemite un run bloqueado.")
    profile = session.get(TaxProfile, run.tax_profile_id)
    if profile is None:
        raise TaxBookError("TAX_PROFILE_MISSING", "No existe la identidad fiscal del run.")
    new_run = create_tax_book_run(
        session,
        profile,
        book=run.book,
        period_start=run.period_start,
        period_end=run.period_end,
        previous_run_id=run.id,
    )
    new_run.generated_at = _now_ve()
    new_run.generated_by = actor
    new_run.notes = (reason or "").strip() or None
    populate_tax_book_run(session, new_run)
    run.status = RUN_REISSUED
    run.updated_at = _now_ve()
    session.add(run)
    session.flush()
    return new_run


def populate_tax_book_run(session: Session, run: TaxBookRun) -> list[TaxBookEntry]:
    """把当前源数据快照写入空草稿；用于首次生成和重出后的新版本。"""
    if run.status != RUN_DRAFT:
        raise TaxBookError("RUN_NOT_DRAFT", "Solo se llena un borrador.")
    existing = session.exec(
        select(TaxBookEntry.id).where(TaxBookEntry.run_id == run.id)
    ).first()
    if existing is not None:
        raise TaxBookError("RUN_NOT_EMPTY", "El borrador ya tiene líneas.")
    profile = session.get(TaxProfile, run.tax_profile_id)
    if profile is None:
        raise TaxBookError("TAX_PROFILE_MISSING", "No existe la identidad fiscal del run.")
    scope_store_id = store_id_for_tax_profile(session, profile)
    if run.book == BOOK_SALES:
        entries = collect_sales_entries(
            session,
            period_start=run.period_start,
            period_end=run.period_end,
            profile=profile,
            store_id=scope_store_id,
        )
    elif run.book == BOOK_PURCHASES:
        entries = collect_purchase_entries(
            session,
            period_start=run.period_start,
            period_end=run.period_end,
            profile=profile,
            store_id=scope_store_id,
        )
    else:
        raise TaxBookError("BOOK_NOT_READY", "Este libro no se llena automáticamente.")
    return add_entries(session, run, entries)


def generate_tax_book_run(
    session: Session,
    profile: TaxProfile,
    *,
    book: str,
    period_start: date,
    period_end: date,
    actor: Optional[str] = None,
) -> TaxBookRun:
    """生成头表和行；销售/采购自动取源，VAT 只留空骨架。"""
    if book not in {BOOK_SALES, BOOK_PURCHASES}:
        raise TaxBookError("BOOK_NOT_READY", "Este libro todavía no genera líneas automáticamente.")
    run = create_tax_book_run(
        session,
        profile,
        book=book,
        period_start=period_start,
        period_end=period_end,
    )
    run.generated_at = _now_ve()
    run.generated_by = actor
    populate_tax_book_run(session, run)
    return run
