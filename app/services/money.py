"""金额写入口径：所有 Float 金额列在入库前统一到 4 位小数。

审计遗留：历史金额列仍是数据库 Float。全表迁移到 Numeric 成本高，先在 ORM
层保证写入值已定点化，并提供 `scripts/audit_money_precision.py` 做存量对账。
"""

from __future__ import annotations

import re
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from typing import Any

MONEY_QUANT = Decimal("0.0001")
CHANGE_USD_QUANT = Decimal("0.000001")
CENT = Decimal("0.01")
RATE_QUANT = Decimal("0.0001")
ZERO = Decimal("0.00")

# 这些字段是比率、百分比、数量或工期，不做金额定点化。
_NON_MONEY_MARKERS = (
    "rate",
    "percent",
    "pct",
    "quantity",
    "qty",
    "days",
    "years",
    "value",
    "margin",
)

# 名字恰好撞上黑名单词、但确实是金额的列，显式豁免（审计批次1 F11）：
# 例如 PriceAdjustmentLog.adjustment_value 是调价金额，此前被 "value" 误跳过。
_MONEY_COLUMN_OVERRIDES = frozenset({"adjustment_value"})


def is_money_column(name: str) -> bool:
    lowered = name.lower()
    if lowered in _MONEY_COLUMN_OVERRIDES:
        return True
    # 按下划线/空格切词后做全词匹配，避免 "days" 误伤 "holidays_pay" 之类
    # 的金额列；只有独立成词的 marker 才算非金额。
    tokens = re.split(r"[_\s]+", lowered)
    return not any(marker in tokens for marker in _NON_MONEY_MARKERS)


def quantize_money(value: object) -> float:
    """Decimal 四舍五入到 4 位，再转 float 写回 Float 列。"""
    return float(Decimal(str(value)).quantize(MONEY_QUANT, rounding=ROUND_HALF_UP))


def quantize_change_usd(value: object) -> float:
    """找零 USD 保留 6 位，避免 Bs 找零乘回汇率时出现分位偏差。"""
    return float(Decimal(str(value)).quantize(CHANGE_USD_QUANT, rounding=ROUND_HALF_UP))


def quantize_decimal(
    value: object,
    *,
    quantum: Decimal = CENT,
    default: Decimal | None = None,
) -> Decimal:
    """把任意常见数值统一量化为 Decimal。

    金额默认使用两位小数，汇率和精度字段可传四位量子。
    传入 default 时仅替代 None、空字符串和已识别的空值文案。
    """
    if value is None:
        if default is not None:
            return default
        raise ValueError("amount is required")
    text = str(value).strip()
    if text == "" or text.lower() in {"-", "—", "n/a", "na", "null", "none"}:
        if default is not None:
            return default
        raise ValueError("amount is required")
    try:
        result = Decimal(text)
        if not result.is_finite():
            raise InvalidOperation
        return result.quantize(quantum, rounding=ROUND_HALF_UP)
    except (InvalidOperation, ValueError) as exc:
        if default is not None:
            return default
        raise ValueError(f"invalid amount: {value!r}") from exc


def amount_or_zero(value: object) -> Decimal:
    """容忍空值/脏值的金额归一到分；默认 0.00，替代各服务自带的 `_money`。"""
    return quantize_cent(value, default=ZERO)


def require_amount(
    value: Any,
    *,
    field_name: str,
    error_type: type[Exception],
    code: str,
    default: Decimal | None = None,
) -> Decimal | None:
    """解析金额；失败时抛领域错误，消息口径统一为「字段 no es un monto válido: repr」。"""
    try:
        return parse_decimal_amount(value, default=default)
    except ValueError as exc:
        raise error_type(code, f"{field_name} no es un monto válido: {value!r}.") from exc


def quantize_cent(value: object, *, default: Decimal | None = None) -> Decimal:
    return quantize_decimal(value, quantum=CENT, default=default)


def quantize_rate(value: object, *, default: Decimal | None = None) -> Decimal:
    return quantize_decimal(value, quantum=RATE_QUANT, default=default)


def parse_decimal_amount(value: Any, *, default: Decimal | None = None) -> Decimal | None:
    """解析常见千分位/小数点金额格式，并统一量化到分。"""
    if value is None or value == "":
        if default is not None:
            return default
        return None

    if isinstance(value, Decimal):
        return quantize_cent(value, default=default)
    if isinstance(value, (int, float)):
        return quantize_cent(value, default=default)

    raw = str(value).strip().replace("\u00a0", " ")
    if raw.lower() in {"-", "—", "n/a", "na", "null", "none"}:
        if default is not None:
            return default
        return None

    negative = raw.startswith("(") and raw.endswith(")")
    if negative:
        raw = raw[1:-1]
    raw = re.sub(r"[^\d,.\-+]", "", raw)
    if raw in {"", "-", "+", ".", ","}:
        if default is not None:
            return default
        return None

    if "," in raw and "." in raw:
        if raw.rfind(",") > raw.rfind("."):
            raw = raw.replace(".", "").replace(",", ".")
        else:
            raw = raw.replace(",", "")
    elif "," in raw:
        parts = raw.split(",")
        if len(parts) == 2 and 0 < len(parts[1]) <= 2:
            raw = raw.replace(",", ".")
        else:
            raw = raw.replace(",", "")
    elif raw.count(".") == 1:
        left, right = raw.split(".", 1)
        if len(right) == 3 and 1 <= len(left) <= 3 and left.isdigit():
            raw = left + right
    elif raw.count(".") > 1:
        parts = raw.split(".")
        if all(len(part) == 3 for part in parts[1:]):
            raw = "".join(parts)
        else:
            raw = "".join(parts[:-1]) + "." + parts[-1]

    try:
        result = Decimal(raw)
        if not result.is_finite():
            raise InvalidOperation
        if negative:
            result = -result
        return result.quantize(CENT, rounding=ROUND_HALF_UP)
    except (InvalidOperation, ValueError) as exc:
        raise ValueError(f"invalid amount: {value!r}") from exc
