"""库存数量精度与单位小数规则。

所有库存/销售/采购/盘点数量统一走这里，避免各路由自己 `int()` 或
`float()` 造成静默截断。
"""
from __future__ import annotations

from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from typing import Any

from fastapi import HTTPException
from sqlalchemy import func
from sqlmodel import Session, select

from app.models import Unit

QTY_QUANTUM = Decimal("0.0001")
QTY_ZERO = Decimal("0.0000")


def qty(value: Any, *, field: str = "quantity") -> Decimal:
    """把入参转成 4 位小数的 Decimal；非法值直接 400，不落库。"""
    if isinstance(value, bool):
        raise HTTPException(status_code=400, detail=f"{field} inválida")
    try:
        parsed = Decimal(str(value))
    except (InvalidOperation, TypeError, ValueError):
        raise HTTPException(status_code=400, detail=f"{field} inválida")
    if not parsed.is_finite():
        raise HTTPException(status_code=400, detail=f"{field} inválida")
    return parsed.quantize(QTY_QUANTUM, rounding=ROUND_HALF_UP)


def qty_is_integral(value: Any) -> bool:
    parsed = qty(value)
    return parsed == parsed.to_integral_value()


def unit_allows_decimal_map(session: Session) -> dict[str, bool]:
    """单位名（小写）→ 是否允许小数；列表页一次查询即可复用。"""
    units = session.exec(select(Unit)).all()
    return {
        (unit.name or "").strip().casefold(): bool(unit.allows_decimal)
        for unit in units
        if unit.name
    }


def unit_allows_decimal(
    session: Session, unit_name: str | None, *, unit_map: dict[str, bool] | None = None
) -> bool:
    name = (unit_name or "").strip().casefold()
    if not name:
        return False
    if unit_map is not None:
        return bool(unit_map.get(name, False))
    return bool(
        session.exec(
            select(Unit.allows_decimal)
            .where(func.lower(Unit.name) == name)
            .limit(1)
        ).first()
        or False
    )


def assert_qty_for_unit(
    session: Session,
    value: Any,
    unit_name: str | None,
    *,
    field: str = "quantity",
    allow_zero: bool = False,
    unit_map: dict[str, bool] | None = None,
) -> Decimal:
    """校验数量符合单位规则：小数单位可 4 位小数，整数单位必须整数。"""
    parsed = qty(value, field=field)
    if parsed < 0 or (not allow_zero and parsed == 0):
        raise HTTPException(status_code=400, detail=f"{field} debe ser mayor que cero")
    if not unit_allows_decimal(session, unit_name, unit_map=unit_map):
        if not qty_is_integral(parsed):
            raise HTTPException(
                status_code=422,
                detail={
                    "code": "QTY_DECIMAL_NOT_ALLOWED",
                    "message": (
                        f"La unidad «{unit_name or 'Unidad'}» solo admite "
                        "cantidades enteras."
                    ),
                    "unit": unit_name or "Unidad",
                    "quantity": format_qty(parsed),
                },
            )
    return parsed


def format_qty(value: Any, *, max_decimals: int = 3) -> str:
    """界面/审计用：去掉末尾 0，最多保留 max_decimals 位。"""
    parsed = qty(value)
    if max_decimals < 4:
        parsed = parsed.quantize(
            Decimal(1).scaleb(-max_decimals), rounding=ROUND_HALF_UP
        )
    text = format(parsed, "f")
    if "." in text:
        text = text.rstrip("0").rstrip(".")
    return text or "0"
