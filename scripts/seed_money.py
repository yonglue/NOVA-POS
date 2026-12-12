"""seed 脚本统一的金额/汇率量化。

与 app/services/money.py 同一舍入规则（ROUND_HALF_UP），区别是这里面向脚本：
批量生成几十万行时对外仍返回 float 以省内存，内部用 Decimal 保证舍入一致。
"""

from __future__ import annotations

from decimal import Decimal, ROUND_HALF_UP

CENT = Decimal("0.01")
RATE = Decimal("0.0001")


def to_decimal(value) -> Decimal:
    return Decimal(str(value))


def q2(value) -> float:
    """金额：四舍五入到分。"""
    return float(to_decimal(value).quantize(CENT, rounding=ROUND_HALF_UP))


def q4(value) -> float:
    """汇率/四位精度：四舍五入到 0.0001。"""
    return float(to_decimal(value).quantize(RATE, rounding=ROUND_HALF_UP))
