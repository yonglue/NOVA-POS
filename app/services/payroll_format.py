"""工资路由的纯枚举、日期和金额格式规则。"""

from datetime import datetime
from decimal import Decimal
import re
from typing import Optional

from fastapi import HTTPException

from app.services.money import quantize_cent
from app.utils.timezone import VENEZUELA_TZ


DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def normalize_payment_method(value: str | None, currency: str) -> str:
    method = (value or "").strip().upper()
    if not method:
        return ""
    if method in ("EFECTIVO", "CASH", "CASH_USD", "CASH_BS"):
        return "CASH_BS" if (currency or "USD").upper() == "VES" else "CASH_USD"
    aliases = {
        "TRANSFERENCIA": "TRANSFER",
        "TRANSFER": "TRANSFER",
        "PAGO MOVIL": "PAGO_MOVIL",
        "PAGO_MOVIL": "PAGO_MOVIL",
        "PAGOMOVIL": "PAGO_MOVIL",
        "TARJETA": "CARD",
        "CARD": "CARD",
        "PUNTO": "CARD",
        "ZELLE": "ZELLE",
        "USDT": "USDT",
    }
    return aliases.get(method, method)


def validate_dates(period_start: str, period_end: str) -> None:
    if not DATE_RE.match(period_start or "") or not DATE_RE.match(period_end or ""):
        raise HTTPException(status_code=400, detail="Formato de fecha inválido (YYYY-MM-DD)")
    if period_start > period_end:
        raise HTTPException(status_code=400, detail="El inicio no puede ser posterior al fin")


def optional_date(value: Optional[str], field: str) -> Optional[str]:
    value = (value or "").strip()
    if not value:
        return None
    if not DATE_RE.match(value):
        raise HTTPException(status_code=400, detail=f"Formato de fecha inválido en {field}")
    return value


def money(value: float, field: str) -> float:
    try:
        amount = quantize_cent(value, default=Decimal("0.00"))
    except ValueError:
        raise HTTPException(status_code=400, detail=f"Valor inválido en {field}")
    if amount < 0:
        raise HTTPException(status_code=400, detail=f"{field} no puede ser negativo")
    return float(amount)


def now_label() -> str:
    """VE 本地时间的 `YYYY-MM-DD HH:MM` 标签，工资档案/参数/期间共用。"""
    return datetime.now(VENEZUELA_TZ).strftime("%Y-%m-%d %H:%M")


def text(value: Optional[str], max_length: int) -> Optional[str]:
    value = (value or "").strip()
    if not value:
        return None
    if len(value) > max_length:
        raise HTTPException(status_code=400, detail=f"Texto demasiado largo (máx. {max_length})")
    return value


def validate_currency(value: str) -> str:
    currency = (value or "").strip().upper()
    if currency not in {"VES", "USD"}:
        raise HTTPException(status_code=400, detail="Moneda inválida")
    return currency


def validate_profile_enum(value: str, allowed: set[str], field: str) -> str:
    normalized = (value or "").strip().upper()
    if normalized not in allowed:
        raise HTTPException(status_code=400, detail=f"{field} inválido")
    return normalized


def money_in_usd(amount: float, currency: str, rate: float) -> float:
    amount = float(amount or 0)
    if (currency or "USD").upper() == "VES":
        amount = amount / rate if rate else 0.0
    return float(quantize_cent(amount, default=Decimal("0.00")))
