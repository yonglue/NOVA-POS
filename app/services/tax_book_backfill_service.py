"""PR6 一次性历史账本回填：按完整期间生成 FIRST / REISSUE 草稿。

设计约束：
- 只处理已结束的期间，当前未结束期间不自动生成。
- 默认只补“没有 run”的期间；已锁版/已重出的期间默认跳过，除非显式
  `reissue_existing=True`，才生成新版本。
- 只生成 DRAFT，不自动锁版。历史数据是否有 Z 报告、是否可申报，必须人工复核。
- 审计日志 `TAX_BOOK_HISTORY_BACKFILL` 作为一次性开关：存在即拒绝再次执行。
- 本模块不 commit；CLI 负责备份、事务和提交。
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, timedelta
from typing import Iterable, Optional

from sqlmodel import Session, select

from app.fiscal.models import TaxBookRun, TaxProfile
from app.models import AuditLog
from app.services.audit import audit_detail, log_action
from app.services.tax_book_service import (
    BOOK_PURCHASES,
    BOOK_SALES,
    PERIOD_KINDS,
    RUN_DRAFT,
    RUN_LOCKED,
    RUN_REISSUED,
    TaxBookError,
    generate_tax_book_run,
    reissue_tax_book_run,
    resolve_period,
    today_ve,
)

HISTORY_BACKFILL_ACTION = "TAX_BOOK_HISTORY_BACKFILL"
HISTORY_BACKFILL_MARKER = "CARGA_HISTORICA_PR6"
HISTORY_BACKFILL_BOOKS = (BOOK_SALES, BOOK_PURCHASES)


@dataclass
class HistoryBackfillPlan:
    items: list[dict] = field(default_factory=list)
    skipped: list[dict] = field(default_factory=list)
    period_from: Optional[date] = None
    period_to: Optional[date] = None
    already_applied: bool = False

    @property
    def actionable(self) -> int:
        return len(self.items)

    def summary(self) -> dict:
        counts: dict[str, int] = {}
        for item in self.items:
            counts[item["kind"]] = counts.get(item["kind"], 0) + 1
        return {
            "period_from": self.period_from.isoformat() if self.period_from else None,
            "period_to": self.period_to.isoformat() if self.period_to else None,
            "actionable": self.actionable,
            "by_kind": counts,
            "skipped": len(self.skipped),
            "already_applied": self.already_applied,
            "marker": HISTORY_BACKFILL_MARKER,
        }

    def preview(self, limit: int = 30) -> dict:
        return {
            "summary": self.summary(),
            "items": self.items[:limit],
            "skipped": self.skipped[:limit],
        }


def history_backfill_already_applied(session: Session) -> bool:
    return (
        session.exec(
            select(AuditLog.id).where(AuditLog.action == HISTORY_BACKFILL_ACTION)
        ).first()
        is not None
    )


def _completed_periods(
    profile: TaxProfile, *, today: date
) -> list[tuple[date, date, str]]:
    frequency = (profile.period_frequency or "").strip().upper()
    if frequency not in PERIOD_KINDS:
        raise TaxBookError(
            "PERIOD_FREQUENCY_MISSING",
            "Configure la frecuencia fiscal (mensual o quincenal) primero.",
        )
    if not profile.tax_start_date:
        raise TaxBookError(
            "TAX_START_DATE_MISSING",
            "Configure la fecha de inicio fiscal antes de cargar el histórico.",
        )
    start, end = resolve_period(
        frequency,
        profile.tax_start_date,
        tax_start_date=profile.tax_start_date,
    )
    periods: list[tuple[date, date, str]] = []
    while end < today:
        label = (
            f"{start.year:04d}-{start.month:02d}"
            if frequency == "MONTHLY"
            else f"{start.year:04d}-{start.month:02d}-Q{1 if start.day == 1 else 2}"
        )
        periods.append((start, end, label))
        next_start, next_end = resolve_period(
            frequency,
            end + timedelta(days=1),
            tax_start_date=profile.tax_start_date,
        )
        if next_start <= start:
            break
        start, end = next_start, next_end
    return periods


def build_history_backfill_plan(
    session: Session,
    profile: TaxProfile,
    *,
    books: Iterable[str] = HISTORY_BACKFILL_BOOKS,
    reissue_existing: bool = False,
    today: Optional[date] = None,
) -> HistoryBackfillPlan:
    """只读预检：列出待生成/待重出的完整期间。"""
    book_list = tuple(books)
    invalid = [book for book in book_list if book not in HISTORY_BACKFILL_BOOKS]
    if invalid:
        raise TaxBookError("BOOK_INVALID", f"Libro no soportado: {invalid[0]}")

    cutoff = today or today_ve()
    periods = _completed_periods(profile, today=cutoff)
    plan = HistoryBackfillPlan(
        period_from=periods[0][0] if periods else None,
        period_to=periods[-1][1] if periods else None,
        already_applied=history_backfill_already_applied(session),
    )

    for period_start, period_end, label in periods:
        for book in book_list:
            latest = session.exec(
                select(TaxBookRun)
                .where(
                    TaxBookRun.tax_profile_id == profile.id,
                    TaxBookRun.book == book,
                    TaxBookRun.period_start == period_start,
                    TaxBookRun.period_end == period_end,
                )
                .order_by(TaxBookRun.version.desc(), TaxBookRun.id.desc())
            ).first()
            if latest is None:
                plan.items.append(
                    {
                        "book": book,
                        "period_start": period_start.isoformat(),
                        "period_end": period_end.isoformat(),
                        "period_label": label,
                        "kind": "FIRST",
                        "version": 1,
                    }
                )
                continue
            if latest.status == RUN_DRAFT:
                plan.skipped.append(
                    {
                        "book": book,
                        "period_label": label,
                        "reason": "DRAFT_EXISTS",
                        "run_id": latest.id,
                    }
                )
                continue
            if latest.status in {RUN_LOCKED, RUN_REISSUED}:
                if reissue_existing and latest.status == RUN_LOCKED:
                    plan.items.append(
                        {
                            "book": book,
                            "period_start": period_start.isoformat(),
                            "period_end": period_end.isoformat(),
                            "period_label": label,
                            "kind": "REISSUE",
                            "version": latest.version + 1,
                            "previous_run_id": latest.id,
                        }
                    )
                else:
                    plan.skipped.append(
                        {
                            "book": book,
                            "period_label": label,
                            "reason": "LOCKED_EXISTS",
                            "run_id": latest.id,
                        }
                    )
    return plan


def apply_history_backfill_plan(
    session: Session,
    plan: HistoryBackfillPlan,
    profile: TaxProfile,
    *,
    actor: str,
) -> dict:
    """执行预检清单；生成 DRAFT，不锁版，不 commit。"""
    if history_backfill_already_applied(session):
        raise TaxBookError(
            "BACKFILL_ALREADY_APPLIED",
            "La carga histórica ya fue ejecutada; no se puede repetir.",
        )
    if not plan.items:
        return {
            "generated_first": 0,
            "generated_reissue": 0,
            "rows": [],
            "marker": HISTORY_BACKFILL_MARKER,
        }

    first = 0
    reissue = 0
    rows: list[dict] = []
    for item in plan.items:
        start = date.fromisoformat(item["period_start"])
        end = date.fromisoformat(item["period_end"])
        if item["kind"] == "FIRST":
            run = generate_tax_book_run(
                session,
                profile,
                book=item["book"],
                period_start=start,
                period_end=end,
                actor=actor,
            )
            first += 1
        elif item["kind"] == "REISSUE":
            previous = session.get(TaxBookRun, item["previous_run_id"])
            if previous is None:
                raise TaxBookError(
                    "PREVIOUS_RUN_NOT_FOUND",
                    f"No existe el run {item['previous_run_id']}.",
                )
            run = reissue_tax_book_run(
                session,
                previous,
                actor=actor,
                reason=(
                    "Carga histórica PR6: reemisión solicitada para revisión. "
                    "No usar como declaración sin validar Z y comprobantes."
                ),
            )
            reissue += 1
        else:
            raise TaxBookError("BACKFILL_KIND_INVALID", item["kind"])
        marker_note = (
            f"{HISTORY_BACKFILL_MARKER}: carga histórica generada por {actor}. "
            "Borrador para revisión; no bloqueado automáticamente."
        )
        run.notes = (
            f"{run.notes.strip()}\n{marker_note}" if (run.notes or "").strip() else marker_note
        )
        session.add(run)
        rows.append(
            {
                "run_id": run.id,
                "book": run.book,
                "period_label": item["period_label"],
                "kind": item["kind"],
                "version": run.version,
                "status": run.status,
                "is_empty": run.is_empty,
            }
        )
    session.flush()

    log_action(
        session=session,
        username=actor,
        role="system",
        action=HISTORY_BACKFILL_ACTION,
        details=(
            audit_detail(
                'Carga histórica PR6: FIRST {first} 个，REISSUE {reissue} 个；期间 {period_from}..{period_to}；只生成 DRAFT，未锁版。',
                first=first,
                reissue=reissue,
                period_from=plan.period_from,
                period_to=plan.period_to,
            )
        ),
    )
    return {
        "generated_first": first,
        "generated_reissue": reissue,
        "rows": rows,
        "marker": HISTORY_BACKFILL_MARKER,
    }
