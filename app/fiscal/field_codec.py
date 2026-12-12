"""PP9/HKA80 共用的税控字段编解码。

品牌差异保留在各驱动；金额、数量、溢出、负数和四舍五入规则只在这里实现。
"""

from __future__ import annotations

from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from typing import Any


def fixed_digits(
    value: Any,
    *,
    width: int,
    decimals: int,
    label: str,
    brand: str,
    max_value: Decimal | None = None,
) -> str:
    try:
        amount = Decimal(str(value)).quantize(
            Decimal(1).scaleb(-decimals),
            rounding=ROUND_HALF_UP,
        )
        if not amount.is_finite():
            raise ValueError(f"{brand}: {label} inválido: {value!r}")
    except (InvalidOperation, ValueError, TypeError) as exc:
        raise ValueError(f"{brand}: {label} inválido: {value!r}") from exc
    if amount < 0:
        raise ValueError(f"{brand}: {label} no puede ser negativo: {amount}")
    if max_value is not None and amount > max_value:
        raise ValueError(
            f"{brand}: {label} excede el máximo permitido ({max_value}): {amount}"
        )
    scaled = int(amount * (10**decimals))
    if scaled >= 10**width:
        raise ValueError(f"{brand}: {label} no cabe en {width} dígitos: {amount}")
    return f"{scaled:0{width}d}"
