"""seed 脚本金额量化：与后端 money.py 同一舍入口径。"""

from decimal import Decimal

from app.services.money import quantize_cent
from scripts.seed_money import q2, q4, to_decimal


def test_q2_rounds_half_up_to_cent():
    assert q2("1.005") == 1.01
    assert q2(2.344) == 2.34
    assert q2(-1.005) == -1.01


def test_q4_keeps_four_decimals_for_rates():
    assert q4("1.00005") == 1.0001
    assert q4("36.5") == 36.5
    assert q4(0) == 0.0


def test_to_decimal_takes_str_path_to_avoid_float_noise():
    assert to_decimal(0.1 + 0.2) == Decimal("0.30000000000000004")


def test_seed_q2_matches_backend_quantize_cent():
    for value in ["0.005", "12.345", "-3.335", "100"]:
        assert q2(value) == float(quantize_cent(value, default=Decimal("0.00")))
