"""POS 定价纯规则，与收银持久化和库存事务分离。"""

from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from typing import Optional

from fastapi import HTTPException

from app.models import Product


_PRICE_TIER_ALIASES = {
    "normal": "Normal",
    "regular": "Normal",
    "mayor 1": "Mayor 1",
    "mayorista": "Mayor 1",
    "mayorista 1": "Mayor 1",
    "mayor1": "Mayor 1",
    "mayor 2": "Mayor 2",
    "mayor2": "Mayor 2",
    "mayorista 2": "Mayor 2",
    "especial": "Mayor 2",
    "taller": "Mayor 2",
    "mayor 3": "Mayor 3",
    "mayor3": "Mayor 3",
    "mayorista 3": "Mayor 3",
}


def normalize_discount_percent(value) -> Decimal:
    """折扣率固定为 0-100、两位小数；空值按 0 处理。"""
    try:
        pct = Decimal(str(value or 0))
    except (InvalidOperation, TypeError, ValueError):
        raise HTTPException(status_code=400, detail="Descuento inválido")
    if not pct.is_finite() or pct < 0 or pct > 100:
        raise HTTPException(status_code=400, detail="El descuento debe estar entre 0 y 100")
    return pct.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def normalize_price_tier(tier: Optional[str]) -> str:
    """把历史客户类型/手选档位归一到四档；未知值按 Normal。"""
    key = str(tier or "").strip().lower()
    return _PRICE_TIER_ALIASES.get(key, "Normal")


def pick_catalog_price(
    part: Product,
    client_type: Optional[str],
    sale_mode: Optional[str] = None,
    price_tier: Optional[str] = None,
) -> Decimal:
    """与前端 pickPrice 同口径：档位价 <= 0 时回退零售价。"""
    retail = Decimal(str(getattr(part, "price", 0) or 0))
    mode = (sale_mode or "").strip().lower()
    if mode in ("detal", "fiscal"):
        return retail
    if mode == "mayor":
        tier = normalize_price_tier(price_tier or client_type)
        field = {
            "Normal": None,
            "Mayor 1": "mayorista_price",
            "Mayor 2": "taller_price",
            "Mayor 3": "mayor3_price",
        }.get(tier)
        if not field:
            return retail
        value = Decimal(str(getattr(part, field, 0) or 0))
        return value if value > 0 else retail
    tier = normalize_price_tier(price_tier or client_type)
    field = {
        "Normal": None,
        "Mayor 1": "mayorista_price",
        "Mayor 2": "taller_price",
        "Mayor 3": "mayor3_price",
    }.get(tier)
    if not field:
        return retail
    value = Decimal(str(getattr(part, field, 0) or 0))
    return value if value > 0 else retail
