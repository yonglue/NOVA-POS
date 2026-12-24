"""P3 回归：幂等键长度上限与工资期数据库唯一约束。"""

import pytest
from sqlalchemy.exc import IntegrityError
from decimal import Decimal

from app.models import Order, PayrollPeriod, Product
from app.services.idempotency import operation_key
from app.services.money import (
    parse_decimal_amount,
    quantize_cent,
    quantize_change_usd,
    quantize_money,
    quantize_rate,
)


def test_money_writes_are_quantized_to_four_decimals(session):
    product = Product(code="P3-MONEY", name="precision", price=12.3456789)
    session.add(product)
    session.commit()
    session.refresh(product)
    assert product.price == 12.3457
    assert quantize_money(1.00005) == 1.0001


def test_change_usd_keeps_six_decimals_in_db(session):
    order = Order(order_no="T-CHANGE-6DP", client_name="Prueba", operator="admin", total_usd=18.25, total_bs=17146.94, bcv_rate=939.5581, payment_method="Cash_BS", change_usd=3.036603)
    session.add(order)
    session.commit()
    session.refresh(order)
    assert order.change_usd == 3.036603
    assert quantize_change_usd(3.036603) == 3.036603


def test_public_money_helpers_use_explicit_quantum():
    assert quantize_cent("1.005") == Decimal("1.01")
    assert quantize_cent("NaN", default=Decimal("0.00")) == Decimal("0.00")
    assert quantize_rate("16.12345") == Decimal("16.1235")


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("1.234,56", Decimal("1234.56")),
        ("1,234.56", Decimal("1234.56")),
        ("1 234,56", Decimal("1234.56")),
        ("(12.50)", Decimal("-12.50")),
        ("-0.005", Decimal("-0.01")),
    ],
)
def test_parse_decimal_amount_locale_variants(raw, expected):
    assert parse_decimal_amount(raw) == expected


def test_operation_key_stays_within_column_limit():
    request_id = "r" * 64
    operation = "x" * 48
    key = operation_key(operation, request_id)
    assert key is not None
    assert len(key) <= 96
    assert key == operation_key(operation, request_id)


def test_operation_key_distinguishes_long_request_ids():
    operation = "x" * 48
    first = operation_key(operation, "a" * 64)
    second = operation_key(operation, "b" * 64)
    assert first != second


def test_payroll_period_range_and_type_is_unique(session):
    session.add(
        PayrollPeriod(
            period_start="2026-12-01",
            period_end="2026-12-15",
            period_type="REGULAR",
        )
    )
    session.commit()
    session.add(
        PayrollPeriod(
            period_start="2026-12-01",
            period_end="2026-12-15",
            period_type="REGULAR",
        )
    )
    with pytest.raises(IntegrityError):
        session.commit()
    session.rollback()
