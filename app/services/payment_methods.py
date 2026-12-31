"""支付方式级配置：名称、币种、IGTF、启用与排序。

默认种子与历史硬编码保持一致（IGTF 只对现金美元计征）；
管理员可通过 PUT /api/payment-methods/{code} 调整，收银端只读。
"""

from __future__ import annotations

from datetime import datetime
from typing import Optional

from sqlmodel import Session, select

from app.models import PaymentMethodConfig, _VENEZUELA_TZ

# (code, name, currency, igtf_enabled, sort_order)
DEFAULT_METHODS = [
    ("CASH_USD", "Efectivo USD", "USD", True, 10),
    ("CASH_BS", "Efectivo Bs", "BS", False, 20),
    ("CARD_POS", "Tarjeta Bs", "BS", False, 30),
    ("BIOPAGO", "Biopago", "BS", False, 40),
    ("PAGO_MOVIL", "Pago Móvil", "BS", False, 50),
    ("TRANSFER_BS", "Transferencia Bs", "BS", False, 60),
    ("ZELLE", "Zelle", "USD", False, 70),
    ("USDT", "USDT", "USD", False, 80),
]

ALLOWED_CURRENCIES = ("USD", "BS")


def _now_str() -> str:
    return datetime.now(_VENEZUELA_TZ).strftime("%Y-%m-%d %H:%M:%S")


def ensure_defaults(session: Session) -> None:
    """补齐缺失的默认支付方式（幂等，可在任意读取前调用）。"""
    existing = {row.code for row in session.exec(select(PaymentMethodConfig)).all()}
    created = False
    for code, name, currency, igtf, sort_order in DEFAULT_METHODS:
        if code in existing:
            continue
        session.add(
            PaymentMethodConfig(
                code=code,
                name=name,
                currency=currency,
                igtf_enabled=igtf,
                enabled=True,
                sort_order=sort_order,
                updated_at=_now_str(),
            )
        )
        created = True
    if created:
        session.commit()


def list_methods(session: Session) -> list[PaymentMethodConfig]:
    ensure_defaults(session)
    rows = session.exec(
        select(PaymentMethodConfig).order_by(PaymentMethodConfig.sort_order)
    ).all()
    return list(rows)


def get_method(session: Session, code: str) -> Optional[PaymentMethodConfig]:
    ensure_defaults(session)
    return session.exec(
        select(PaymentMethodConfig).where(
            PaymentMethodConfig.code == (code or "").strip().upper()
        )
    ).first()


def update_method(session: Session, code: str, changes: dict) -> PaymentMethodConfig:
    method = get_method(session, code)
    if method is None:
        raise KeyError(code)
    if "name" in changes and changes["name"] is not None:
        method.name = str(changes["name"]).strip()[:100]
    if "currency" in changes and changes["currency"] is not None:
        currency = str(changes["currency"]).strip().upper()
        if currency not in ALLOWED_CURRENCIES:
            raise ValueError("currency")
        method.currency = currency
    if "igtf_enabled" in changes and changes["igtf_enabled"] is not None:
        method.igtf_enabled = bool(changes["igtf_enabled"])
    if "enabled" in changes and changes["enabled"] is not None:
        method.enabled = bool(changes["enabled"])
    if "sort_order" in changes and changes["sort_order"] is not None:
        method.sort_order = int(changes["sort_order"])
    method.updated_at = _now_str()
    session.add(method)
    session.commit()
    session.refresh(method)
    return method


def cash_usd_igtf_enabled(session: Session) -> bool:
    """现金美元渠道是否计 IGTF（默认 true，与历史口径一致）。

    配置表尚未迁移或不可读时按历史口径（计征）放行，不阻断结账。
    """
    try:
        method = get_method(session, "CASH_USD")
    except Exception:
        session.rollback()
        return True
    return bool(method.igtf_enabled) if method is not None else True


def serialize(method: PaymentMethodConfig) -> dict:
    return {
        "code": method.code,
        "name": method.name,
        "currency": method.currency,
        "igtf_enabled": bool(method.igtf_enabled),
        "enabled": bool(method.enabled),
        "sort_order": int(method.sort_order or 0),
        "updated_at": method.updated_at or "",
    }