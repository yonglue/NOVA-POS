"""金额共享入口：amount_or_zero / require_amount 的语义。

各税务服务原先各自实现 `_money`：两处是 quantize_cent(default=0.00)，
两处是带领域错误的解析包装。这里锁定合并后的口径。
"""

from decimal import Decimal

import pytest

from app.services import money
from app.services.money import ZERO, amount_or_zero, require_amount


class _DomainError(Exception):
    def __init__(self, code, message):
        super().__init__(message)
        self.code = code


def test_amount_or_zero_quantizes_numeric_values():
    assert amount_or_zero(None) == ZERO
    assert amount_or_zero(Decimal("12.345")) == Decimal("12.35")
    assert amount_or_zero(-3.005) == Decimal("-3.01")
    assert amount_or_zero("") == ZERO


def test_amount_or_zero_falls_back_to_zero_for_garbage():
    # 带千分位的展示字符串不在这里解析（用 parse_decimal_amount），与历史 _money 一致。
    assert amount_or_zero("1,234.56") == ZERO
    assert amount_or_zero(object()) == ZERO


def test_require_amount_uses_default_for_empty_values():
    assert require_amount("", field_name="Monto", error_type=_DomainError, code="X") is None
    assert (
        require_amount(None, field_name="Monto", error_type=_DomainError, code="X", default=ZERO)
        == ZERO
    )


def test_require_amount_wraps_parse_failures(monkeypatch):
    def boom(value, *, default=None):
        raise ValueError("bad")

    monkeypatch.setattr(money, "parse_decimal_amount", boom)

    with pytest.raises(_DomainError) as exc:
        require_amount("x", field_name="Base", error_type=_DomainError, code="WITHHOLDING_AMOUNT_INVALID")

    assert exc.value.code == "WITHHOLDING_AMOUNT_INVALID"
    assert "Base" in str(exc.value)
