"""供应商付款纯规则：凭证、币种折算、欠款上限与核销模式。"""

from decimal import Decimal

import pytest
from fastapi import HTTPException

from app.services.supplier_payment import (
    normalize_allocation_mode,
    require_attachment,
    resolve_payment_amount,
    validate_payment_amount,
    validate_request_id,
)


def test_attachment_is_required_and_must_live_under_uploads():
    with pytest.raises(HTTPException):
        require_attachment("")
    with pytest.raises(HTTPException):
        require_attachment("https://example.com/x.jpg")
    assert require_attachment(" /uploads/a.jpg ") == "/uploads/a.jpg"


def test_request_id_validation():
    assert validate_request_id("  ") is None
    assert validate_request_id("abc-123_ok") == "abc-123_ok"
    with pytest.raises(HTTPException):
        validate_request_id("bad id")
    with pytest.raises(HTTPException):
        validate_request_id("x" * 65)


def test_cny_requires_rate_and_divides():
    with pytest.raises(HTTPException):
        resolve_payment_amount(currency="CNY", amount_paid=100)

    resolved = resolve_payment_amount(currency="CNY", amount_paid=700, exchange_rate=7)
    assert resolved.amount_usd == Decimal("100.00")
    assert resolved.effective_rate == Decimal("7")


def test_bs_with_manual_rate_divides():
    resolved = resolve_payment_amount(currency="VES", amount_paid=3650, exchange_rate=36.5)
    assert resolved.amount_usd == Decimal("100.00")


def test_manual_rate_is_ignored_for_usd():
    resolved = resolve_payment_amount(currency="USD", amount_paid=100, exchange_rate=99)
    assert resolved.amount_usd == Decimal("100.00")
    assert resolved.effective_rate == Decimal("1")


def test_payment_must_be_positive_and_within_debt():
    with pytest.raises(HTTPException):
        validate_payment_amount(Decimal("0"), Decimal("100"))

    assert validate_payment_amount(Decimal("30"), Decimal("100.00")) == Decimal("100.00")

    with pytest.raises(HTTPException):
        validate_payment_amount(Decimal("120"), Decimal("100.00"))


def test_allocation_mode_defaults_and_requires_rows_for_manual():
    assert normalize_allocation_mode(None, []) == "AUTO"
    with pytest.raises(HTTPException):
        normalize_allocation_mode("manual", [])
    with pytest.raises(HTTPException):
        normalize_allocation_mode("weird", [])
    assert normalize_allocation_mode("manual", [{"purchase_order_id": 1}]) == "MANUAL"
