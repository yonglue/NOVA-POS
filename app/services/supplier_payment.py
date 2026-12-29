"""供应商付款的纯规则：凭证、币种折算、欠款校验与核销模式。

从 `purchase_orders.py` 的路由里抽出来，便于单测覆盖汇率分支与边界，
路由只保留事务编排（加锁、建记录、核销、审计）。
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from typing import Any, Optional

from fastapi import HTTPException

from app.utils.formatting import format_money_ve

from app.i18n import t
from app.services.fx import to_usd

CENT = Decimal("0.01")
ALLOCATION_MODES = {"AUTO", "MANUAL"}


@dataclass(frozen=True)
class ResolvedPayment:
    amount_usd: Decimal
    original_amount: Decimal
    currency: str
    effective_rate: Decimal
    rate_snapshot: Optional[Any]


def require_attachment(attachment_url: Optional[str]) -> str:
    """付款凭证必传，且必须落在 /uploads/ 下。"""
    url = (attachment_url or "").strip()
    if not url:
        raise HTTPException(status_code=400, detail="El comprobante de pago es obligatorio")
    if not url.startswith("/uploads/"):
        raise HTTPException(status_code=400, detail="Comprobante inválido")
    return url


def validate_request_id(request_id: Optional[str]) -> Optional[str]:
    value = (request_id or "").strip() or None
    if value and (
        len(value) > 64 or not value.replace("-", "").replace("_", "").isalnum()
    ):
        raise HTTPException(status_code=400, detail="INVALID_REQUEST_ID")
    return value


def resolve_payment_amount(
    *,
    currency: Optional[str],
    amount_paid: Any,
    exchange_rate: Any = None,
) -> ResolvedPayment:
    """按币种把实付折算成美元。

    - CNY：必须给 CNY/USD 汇率，直接除；
    - BS/VES 且带汇率：按给定汇率除（手工锁汇）；
    - 其余：走 `fx.to_usd`，返回汇率快照供落库。
    """
    code = (currency or "USD").strip().upper()
    try:
        original_amount = Decimal(str(amount_paid))
    except (InvalidOperation, TypeError, ValueError):
        raise HTTPException(status_code=400, detail=t("PO_PAYMENT_POSITIVE"))
    if not original_amount.is_finite() or original_amount <= 0:
        raise HTTPException(status_code=400, detail=t("PO_PAYMENT_POSITIVE"))

    manual_rate_currencies = {"CNY", "BS", "VES"}
    effective_rate: Optional[Decimal] = None
    if exchange_rate:
        try:
            effective_rate = Decimal(str(exchange_rate))
        except (InvalidOperation, TypeError, ValueError):
            if code in manual_rate_currencies:
                raise HTTPException(status_code=400, detail=t("RATE_POSITIVE"))
            effective_rate = None
        if (
            effective_rate is not None
            and code in manual_rate_currencies
            and (not effective_rate.is_finite() or effective_rate <= 0)
        ):
            raise HTTPException(status_code=400, detail=t("RATE_POSITIVE"))

    if code == "CNY":
        if effective_rate is None:
            raise HTTPException(status_code=400, detail="La tasa CNY/USD es obligatoria")
        amount_usd = (original_amount / effective_rate).quantize(
            CENT, rounding=ROUND_HALF_UP
        )
        return ResolvedPayment(amount_usd, original_amount, code, effective_rate, None)

    if effective_rate is not None and code in {"BS", "VES"}:
        amount_usd = (original_amount / effective_rate).quantize(
            CENT, rounding=ROUND_HALF_UP
        )
        return ResolvedPayment(amount_usd, original_amount, code, effective_rate, None)

    try:
        amount_usd, rate_snapshot = to_usd(original_amount, code)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))

    effective_rate = Decimal(str(rate_snapshot.rate)) if rate_snapshot else Decimal("1")
    return ResolvedPayment(
        amount_usd, original_amount, code, effective_rate, rate_snapshot
    )


def validate_payment_amount(amount_usd: Decimal, debt_usd: Any) -> Decimal:
    """付款必须为正，且不能超过供应商当前欠款。返回当前欠款（分）。"""
    if not amount_usd.is_finite() or amount_usd <= 0:
        raise HTTPException(status_code=400, detail=t("PO_PAYMENT_POSITIVE"))

    current_debt = Decimal(str(debt_usd or 0)).quantize(CENT, rounding=ROUND_HALF_UP)
    if amount_usd > current_debt:
        raise HTTPException(
            status_code=400,
            detail=t(
                "PO_PAYMENT_EXCEEDED",
                amount=format_money_ve(amount_usd),
                debt=format_money_ve(current_debt),
            ),
        )
    return current_debt


def normalize_allocation_mode(mode: Optional[str], manual: list) -> str:
    normalized = (mode or "AUTO").strip().upper()
    if normalized not in ALLOCATION_MODES:
        raise HTTPException(
            status_code=400, detail="allocation_mode must be AUTO or MANUAL"
        )
    if normalized == "MANUAL" and not manual:
        raise HTTPException(
            status_code=400, detail="Seleccione al menos una orden de compra"
        )
    return normalized
