"""P3 回归：幂等键长度上限与工资期数据库唯一约束。"""

import pytest
from sqlalchemy.exc import IntegrityError

from app.models import PayrollPeriod, Product
from app.services.idempotency import operation_key
from app.services.money import quantize_money


def test_money_writes_are_quantized_to_four_decimals(session):
    product = Product(oem="P3-MONEY", name="precision", price=12.3456789)
    session.add(product)
    session.commit()
    session.refresh(product)
    assert product.price == 12.3457
    assert quantize_money(1.00005) == 1.0001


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
