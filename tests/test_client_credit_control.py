"""客户账期与信用额度总开关（client_credit_control_enabled）测试。"""

from decimal import Decimal
from types import SimpleNamespace

import pytest
from fastapi import HTTPException

from app.fiscal.constants import DOCUMENT_KIND_FISCAL
from app.services.config_service import get_client_credit_control_enabled
from app.services.pos_order_calculation import compute_order_totals


def _client(*, debt=0.0, credit_limit=0.0, payment_terms=0, name="Cliente Test"):
    return SimpleNamespace(
        id=1,
        name=name,
        debt=debt,
        credit_limit=credit_limit,
        payment_terms=payment_terms,
    )


def _unpaid_splits():
    return {
        "cashUsd": 0,
        "cardPos": 0,
        "biopago": 0,
        "pagoMovil": 0,
        "cashBs": 0,
    }


def test_switch_on_allows_zero_payment_terms_without_due_date():
    totals = compute_order_totals(
        sale_mode="mayor",
        client=_client(debt=0.0, credit_limit=0.0, payment_terms=0),
        client_name="Cliente Test",
        bcv_rate=Decimal("40.00"),
        goods_total=Decimal("100.00"),
        payment_method="Fiado",
        payment_splits=_unpaid_splits(),
        document_kind="INTERNAL_SALE",
        declared_igtf=0,
        payment_terms_days=None,
        credit_control_enabled=True,
    )
    assert totals.debt_amount == Decimal("100.00")
    assert totals.terms_days is None
    assert totals.payment_status == "UNPAID"


def test_switch_on_keeps_positive_payment_terms():
    totals = compute_order_totals(
        sale_mode="mayor",
        client=_client(debt=0.0, credit_limit=500.0, payment_terms=30),
        client_name="Cliente Test",
        bcv_rate=Decimal("40.00"),
        goods_total=Decimal("100.00"),
        payment_method="Fiado",
        payment_splits=_unpaid_splits(),
        document_kind="INTERNAL_SALE",
        declared_igtf=0,
        payment_terms_days=None,
        credit_control_enabled=True,
    )
    assert totals.debt_amount == Decimal("100.00")
    assert totals.terms_days == 30


def test_switch_on_zero_credit_limit_is_unlimited():
    totals = compute_order_totals(
        sale_mode="mayor",
        client=_client(debt=9999.0, credit_limit=0.0, payment_terms=15),
        client_name="Cliente Test",
        bcv_rate=Decimal("40.00"),
        goods_total=Decimal("500.00"),
        payment_method="Fiado",
        payment_splits=_unpaid_splits(),
        document_kind="INTERNAL_SALE",
        declared_igtf=0,
        payment_terms_days=None,
        credit_control_enabled=True,
    )
    assert totals.debt_amount == Decimal("500.00")
    assert totals.terms_days == 15


def test_switch_on_rejects_exceeding_positive_credit_limit():
    with pytest.raises(HTTPException) as exc:
        compute_order_totals(
            sale_mode="mayor",
            client=_client(debt=420.0, credit_limit=500.0, payment_terms=30),
            client_name="Cliente Test",
            bcv_rate=Decimal("40.00"),
            goods_total=Decimal("100.00"),
            payment_method="Fiado",
            payment_splits=_unpaid_splits(),
            document_kind="INTERNAL_SALE",
            declared_igtf=0,
            payment_terms_days=None,
            credit_control_enabled=True,
        )
    assert exc.value.status_code == 400
    assert "500.00" in str(exc.value.detail)


def test_switch_off_skips_credit_limit_and_terms():
    totals = compute_order_totals(
        sale_mode="mayor",
        client=_client(debt=490.0, credit_limit=500.0, payment_terms=30),
        client_name="Cliente Test",
        bcv_rate=Decimal("40.00"),
        goods_total=Decimal("200.00"),
        payment_method="Fiado",
        payment_splits=_unpaid_splits(),
        document_kind="INTERNAL_SALE",
        declared_igtf=0,
        payment_terms_days=15,
        credit_control_enabled=False,
    )
    assert totals.debt_amount == Decimal("200.00")
    assert totals.terms_days is None


def test_detal_and_fiscal_still_reject_credit_when_switch_off():
    with pytest.raises(HTTPException) as detal_exc:
        compute_order_totals(
            sale_mode="detal",
            client=_client(debt=0.0, credit_limit=0.0, payment_terms=0),
            client_name="Cliente Test",
            bcv_rate=Decimal("40.00"),
            goods_total=Decimal("100.00"),
            payment_method="Fiado",
            payment_splits=_unpaid_splits(),
            document_kind="INTERNAL_SALE",
            declared_igtf=0,
            payment_terms_days=None,
            credit_control_enabled=False,
        )
    assert detal_exc.value.status_code == 400

    with pytest.raises(HTTPException) as fiscal_exc:
        compute_order_totals(
            sale_mode="detal",
            client=_client(debt=0.0, credit_limit=0.0, payment_terms=0),
            client_name="Cliente Test",
            bcv_rate=Decimal("40.00"),
            goods_total=Decimal("100.00"),
            payment_method="Fiado",
            payment_splits=_unpaid_splits(),
            document_kind=DOCUMENT_KIND_FISCAL,
            declared_igtf=0,
            payment_terms_days=None,
            credit_control_enabled=False,
        )
    assert fiscal_exc.value.status_code == 400
    assert fiscal_exc.value.detail["code"] == "FISCAL_CREDIT_NOT_ALLOWED"


def test_config_service_defaults_true_on_missing_or_error():
    class EmptySession:
        def get(self, model, pk):
            return None

    class BrokenSession:
        def get(self, model, pk):
            raise RuntimeError("boom")

    assert get_client_credit_control_enabled(EmptySession()) is True
    assert get_client_credit_control_enabled(BrokenSession()) is True
