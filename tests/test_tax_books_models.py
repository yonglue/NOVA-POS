"""PR1 税务账本数据层的最小约束回归。

这里不测业务规则（期间、代扣方向、锁版），只钉数据层：
默认值、唯一键、金额列可以落库。
"""

from datetime import date
from decimal import Decimal

import pytest
from sqlalchemy.exc import IntegrityError
from sqlmodel import Session

from app.fiscal.models import (
    TaxBookEntry,
    TaxBookRun,
    TaxProfile,
    TaxWithholdingRecord,
)


def test_tax_book_defaults_and_money_columns(session: Session):
    profile = TaxProfile(legal_name="Demo C.A.", rif="J-12345678-9")
    session.add(profile)
    session.commit()
    session.refresh(profile)
    assert profile.taxpayer_type == "UNKNOWN"
    assert profile.period_frequency is None
    assert profile.default_aliquot == Decimal("16.0000")
    assert profile.status == "ACTIVE"

    run = TaxBookRun(
        tax_profile_id=profile.id,
        book="SALES",
        period_start=date(2026, 12, 1),
        period_end=date(2026, 12, 31),
        period_kind="MONTHLY",
    )
    session.add(run)
    session.commit()
    session.refresh(run)
    assert run.version == 1
    assert run.status == "DRAFT"
    assert run.is_empty is False
    assert run.generated_at is None
    assert run.generated_by is None
    assert run.notes is None
    assert run.base_bs == Decimal("0.00")
    assert run.total_bs == Decimal("0.00")

    entry = TaxBookEntry(
        run_id=run.id,
        source_type="FISCAL_DOCUMENT",
        source_id=10,
        party_name="Cliente Demo",
        base_bs=Decimal("100.00"),
        iva_bs=Decimal("16.00"),
        total_bs=Decimal("116.00"),
    )
    session.add(entry)
    session.commit()
    session.refresh(entry)
    assert entry.retencion_role == "NONE"
    assert entry.total_bs == Decimal("116.00")

    cert = TaxWithholdingRecord(
        direction="SALES",
        source_type="FISCAL_DOCUMENT",
        source_id=10,
        agent_rif="J-87654321-0",
        subject_rif="J-12345678-9",
        base_bs=Decimal("100.00"),
        iva_bs=Decimal("16.00"),
        certificate_no="RET-0001",
        period_start=date(2026, 12, 1),
        period_end=date(2026, 12, 31),
    )
    session.add(cert)
    session.commit()
    session.refresh(cert)
    assert cert.source_channel == "MANUAL"
    assert cert.status == "PENDING"


def test_tax_book_entry_source_is_unique_per_run(session: Session):
    profile = TaxProfile(legal_name="Demo C.A.", rif="J-12345678-9")
    session.add(profile)
    session.commit()
    session.refresh(profile)

    run = TaxBookRun(
        tax_profile_id=profile.id,
        book="SALES",
        period_start=date(2026, 12, 1),
        period_end=date(2026, 12, 31),
        period_kind="MONTHLY",
    )
    session.add(run)
    session.commit()
    session.refresh(run)

    first = TaxBookEntry(
        run_id=run.id,
        source_type="FISCAL_DOCUMENT",
        source_id=10,
        party_name="Cliente Demo",
    )
    session.add(first)
    session.commit()

    session.add(
        TaxBookEntry(
            run_id=run.id,
            source_type="FISCAL_DOCUMENT",
            source_id=10,
            party_name="Cliente duplicado",
        )
    )
    with pytest.raises(IntegrityError):
        session.commit()
    session.rollback()


def test_withholding_certificate_is_idempotent_by_number_and_parties(session: Session):
    cert = TaxWithholdingRecord(
        direction="PURCHASES",
        source_type="PURCHASE_ORDER",
        source_id=20,
        agent_rif="J-12345678-9",
        subject_rif="J-87654321-0",
        certificate_no="RET-0002",
        period_start=date(2026, 12, 1),
        period_end=date(2026, 12, 31),
    )
    session.add(cert)
    session.commit()

    session.add(
        TaxWithholdingRecord(
            direction="PURCHASES",
            source_type="PURCHASE_ORDER",
            source_id=21,
            agent_rif="J-12345678-9",
            subject_rif="J-87654321-0",
            certificate_no="RET-0002",
            period_start=date(2026, 12, 1),
            period_end=date(2026, 12, 31),
        )
    )
    with pytest.raises(IntegrityError):
        session.commit()
    session.rollback()
