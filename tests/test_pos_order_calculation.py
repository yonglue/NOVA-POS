"""POS 下单纯计算的边界条件：拆分、IGTF、挂账门禁与残差。"""

from decimal import Decimal
from types import SimpleNamespace

import pytest
from fastapi import HTTPException

from app.services.pos_order_calculation import (
    DOCUMENT_KIND_FISCAL,
    compute_order_totals,
)


def _client(**overrides):
    base = {"debt": 0, "credit_limit": 0, "payment_terms": None}
    base.update(overrides)
    return SimpleNamespace(**base)


def _compute(**overrides):
    params = {
        "sale_mode": "detal",
        "client": None,
        "client_name": "Cliente",
        "bcv_rate": Decimal("100"),
        "goods_total": Decimal("10.00"),
        "payment_method": "Cash_USD",
        "payment_splits": None,
        "document_kind": "INTERNAL_SALE",
        "declared_igtf": Decimal("0"),
        "payment_terms_days": None,
    }
    params.update(overrides)
    return compute_order_totals(**params)


def test_full_cash_payment_is_paid_without_debt():
    totals = _compute()

    assert totals.total_usd == Decimal("10.00")
    assert totals.collected_usd == totals.total_usd
    assert totals.debt_amount == Decimal("0.00")
    assert totals.payment_status == "PAID"
    assert totals.igtf_amount == Decimal("0.00")


def test_detal_rejects_unpaid_balance():
    with pytest.raises(HTTPException) as exc:
        _compute(payment_splits={"cashUsd": 5})

    assert exc.value.status_code == 400


def test_mayor_with_terms_allows_partial_credit():
    totals = _compute(
        sale_mode="mayor",
        client=_client(credit_limit=1000, payment_terms=30),
        payment_splits={"cashUsd": 5},
    )

    assert totals.debt_amount == Decimal("5.00")
    assert totals.payment_status == "PARTIAL"
    assert totals.terms_days == 30


def test_mayor_credit_without_terms_has_no_due_date():
    totals = _compute(
        sale_mode="mayor",
        client=_client(credit_limit=1000, payment_terms=None),
        payment_splits={"cashUsd": 5},
    )

    assert totals.debt_amount == Decimal("5.00")
    assert totals.payment_status == "PARTIAL"
    assert totals.terms_days is None


def test_credit_limit_zero_means_unlimited():
    totals = _compute(
        sale_mode="mayor",
        client=_client(debt=5000, credit_limit=0, payment_terms=30),
        payment_splits={"cashUsd": 5},
    )

    assert totals.debt_amount == Decimal("5.00")
    assert totals.payment_status == "PARTIAL"


def test_credit_limit_enforced_unless_switch_off():
    with pytest.raises(HTTPException) as exc:
        _compute(
            sale_mode="mayor",
            client=_client(debt=96, credit_limit=100, payment_terms=30),
            payment_splits={"cashUsd": 5},
        )

    assert exc.value.status_code == 400
    assert "100.00" in str(exc.value.detail)

    totals = _compute(
        sale_mode="mayor",
        client=_client(debt=96, credit_limit=100, payment_terms=30),
        payment_splits={"cashUsd": 5},
        credit_control_enabled=False,
    )

    assert totals.debt_amount == Decimal("5.00")
    assert totals.payment_status == "PARTIAL"


def test_legacy_fiado_is_zero_collected_and_unpaid():
    totals = _compute(
        sale_mode="mayor",
        client=_client(credit_limit=1000, payment_terms=30),
        payment_method="Fiado",
        payment_splits={"cashUsd": 10},
    )

    assert totals.collected_usd == Decimal("0.00")
    assert totals.debt_amount == totals.total_usd
    assert totals.payment_status == "UNPAID"


def test_fiscal_rejects_credit_before_detal_error():
    with pytest.raises(HTTPException) as exc:
        _compute(
            document_kind=DOCUMENT_KIND_FISCAL,
            sale_mode="detal",
            payment_splits={"cashUsd": 5},
        )

    assert exc.value.status_code == 400
    assert exc.value.detail["code"] == "FISCAL_CREDIT_NOT_ALLOWED"


def test_fiscal_cash_declaration_requires_cash_in_split():
    with pytest.raises(HTTPException) as exc:
        _compute(
            document_kind=DOCUMENT_KIND_FISCAL,
            payment_method="Cash_USD",
            payment_splits={"cardPos": 10},
        )

    assert exc.value.status_code == 400
    assert exc.value.detail["code"] == "IGTF_CASH_CHANNEL_MISMATCH"


def test_fiscal_igtf_is_recomputed_server_side(monkeypatch):
    from app import config as app_config

    monkeypatch.setattr(app_config, "IGTF_RATE", 0.03)

    with pytest.raises(HTTPException) as exc:
        _compute(
            document_kind=DOCUMENT_KIND_FISCAL,
            declared_igtf=Decimal("0.00"),
            payment_splits={"cashUsd": 10},
        )

    assert exc.value.status_code == 400
