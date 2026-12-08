"""PR6 历史账本一次性回填：期间、single-use 开关、FIRST/REISSUE。"""

from datetime import date

import pytest
from sqlmodel import Session, select

from app.fiscal.models import TaxBookRun, TaxProfile
from app.models import AuditLog
from app.services.tax_book_backfill_service import (
    HISTORY_BACKFILL_ACTION,
    HISTORY_BACKFILL_MARKER,
    apply_history_backfill_plan,
    build_history_backfill_plan,
    history_backfill_already_applied,
)
from app.services.tax_book_service import BOOK_PURCHASES, BOOK_SALES, TaxBookError


def _profile(session: Session, *, start: date = date(2026, 1, 1)) -> TaxProfile:
    profile = TaxProfile(
        store_key="default",
        legal_name="NOVA POS C.A.",
        rif="J-12345678-9",
        taxpayer_type="ORDINARY",
        period_frequency="MONTHLY",
        tax_start_date=start,
        status="ACTIVE",
    )
    session.add(profile)
    session.commit()
    session.refresh(profile)
    return profile


def test_plan_only_completed_periods_and_both_books(session: Session):
    profile = _profile(session)
    plan = build_history_backfill_plan(
        session, profile, today=date(2026, 3, 1)
    )
    assert plan.period_from == date(2026, 1, 1)
    assert plan.period_to == date(2026, 2, 28)
    assert plan.actionable == 4
    assert [item["period_label"] for item in plan.items] == [
        "2026-01",
        "2026-01",
        "2026-02",
        "2026-02",
    ]
    assert [item["book"] for item in plan.items] == [
        BOOK_SALES,
        BOOK_PURCHASES,
        BOOK_SALES,
        BOOK_PURCHASES,
    ]
    assert all(item["kind"] == "FIRST" for item in plan.items)
    assert not plan.already_applied


def test_apply_generates_drafts_and_blocks_second_run(session: Session):
    profile = _profile(session)
    plan = build_history_backfill_plan(session, profile, today=date(2026, 3, 1))
    result = apply_history_backfill_plan(session, plan, profile, actor="tester")
    session.commit()

    assert result["generated_first"] == 4
    assert result["generated_reissue"] == 0
    runs = session.exec(select(TaxBookRun).order_by(TaxBookRun.id)).all()
    assert len(runs) == 4
    assert all(run.status == "DRAFT" for run in runs)
    assert all(run.version == 1 for run in runs)
    assert all(run.generated_by == "tester" for run in runs)
    assert all(HISTORY_BACKFILL_MARKER in (run.notes or "") for run in runs)
    assert all(run.is_empty for run in runs)

    audit = session.exec(
        select(AuditLog).where(AuditLog.action == HISTORY_BACKFILL_ACTION)
    ).one()
    assert "FIRST 4" in audit.details
    assert history_backfill_already_applied(session)

    again = build_history_backfill_plan(session, profile, today=date(2026, 3, 1))
    assert again.already_applied
    with pytest.raises(TaxBookError) as exc:
        apply_history_backfill_plan(session, again, profile, actor="tester")
    assert exc.value.code == "BACKFILL_ALREADY_APPLIED"


def test_existing_draft_skipped_and_locked_reissued(session: Session):
    profile = _profile(session)
    draft = TaxBookRun(
        tax_profile_id=profile.id,
        book=BOOK_SALES,
        period_start=date(2026, 1, 1),
        period_end=date(2026, 1, 31),
        period_kind="MONTHLY",
        version=1,
        status="DRAFT",
    )
    locked = TaxBookRun(
        tax_profile_id=profile.id,
        book=BOOK_PURCHASES,
        period_start=date(2026, 1, 1),
        period_end=date(2026, 1, 31),
        period_kind="MONTHLY",
        version=1,
        status="LOCKED",
    )
    session.add(draft)
    session.add(locked)
    session.commit()

    plan = build_history_backfill_plan(session, profile, today=date(2026, 3, 1))
    # Jan sales 已有草稿，Jan purchases 已锁；Feb 两个都要新建。
    assert plan.actionable == 2
    assert {item["period_label"] for item in plan.items} == {"2026-02"}
    assert {item["book"] for item in plan.items} == {BOOK_SALES, BOOK_PURCHASES}
    reasons = {item["reason"] for item in plan.skipped}
    assert reasons == {"DRAFT_EXISTS", "LOCKED_EXISTS"}

    reissue_plan = build_history_backfill_plan(
        session,
        profile,
        today=date(2026, 3, 1),
        reissue_existing=True,
    )
    reissue_items = [item for item in reissue_plan.items if item["kind"] == "REISSUE"]
    assert len(reissue_items) == 1
    assert reissue_items[0]["book"] == BOOK_PURCHASES
    assert reissue_items[0]["previous_run_id"] == locked.id

    result = apply_history_backfill_plan(session, reissue_plan, profile, actor="tester")
    session.commit()
    assert result["generated_reissue"] == 1
    session.refresh(locked)
    assert locked.status == "REISSUED"
    new_run = session.exec(
        select(TaxBookRun).where(
            TaxBookRun.book == BOOK_PURCHASES,
            TaxBookRun.period_start == date(2026, 1, 1),
            TaxBookRun.version == 2,
        )
    ).one()
    assert new_run.previous_run_id == locked.id
    assert new_run.status == "DRAFT"


def test_missing_frequency_or_start_date_is_rejected(session: Session):
    profile = _profile(session)
    profile.period_frequency = None
    session.add(profile)
    session.commit()
    with pytest.raises(TaxBookError) as exc:
        build_history_backfill_plan(session, profile, today=date(2026, 3, 1))
    assert exc.value.code == "PERIOD_FREQUENCY_MISSING"

    profile.period_frequency = "MONTHLY"
    profile.tax_start_date = None
    session.add(profile)
    session.commit()
    with pytest.raises(TaxBookError) as exc:
        build_history_backfill_plan(session, profile, today=date(2026, 3, 1))
    assert exc.value.code == "TAX_START_DATE_MISSING"
