"""支付方式级配置：名称、币种、IGTF、启用与排序。

默认种子与历史硬编码保持一致（IGTF 只对现金美元计征）；
管理员可通过 PUT /api/payment-methods/{code} 调整，收银端只读。
"""

from __future__ import annotations

from datetime import datetime
from typing import Optional

from sqlalchemy.dialects import postgresql as pg_dialect
from sqlalchemy.dialects import sqlite as sqlite_dialect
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


def _insert_default_method(
    session: Session,
    *,
    code: str,
    name: str,
    currency: str,
    igtf_enabled: bool,
    sort_order: int,
) -> None:
    """按 code 幂等插入默认支付方式，不提交当前事务。"""
    values = {
        "code": code,
        "name": name,
        "currency": currency,
        "igtf_enabled": igtf_enabled,
        "enabled": True,
        "sort_order": sort_order,
        "updated_at": _now_str(),
    }
    table = PaymentMethodConfig.__table__
    dialect = session.get_bind().dialect.name
    if dialect == "postgresql":
        stmt = pg_dialect.insert(table).values(**values).on_conflict_do_nothing(
            index_elements=["code"]
        )
    elif dialect == "sqlite":
        stmt = sqlite_dialect.insert(table).values(**values).on_conflict_do_nothing(
            index_elements=["code"]
        )
    else:
        if session.exec(
            select(PaymentMethodConfig).where(PaymentMethodConfig.code == code)
        ).first() is None:
            session.add(PaymentMethodConfig(**values))
        session.flush()
        return
    session.execute(stmt)
    session.flush()


def ensure_defaults(session: Session) -> None:
    """补齐缺失的默认支付方式（幂等，可在任意读取/业务事务前调用）。

    不在这里 commit：由调用方决定事务边界，避免收银结账等业务事务
    因首次初始化支付方式而提前释放行锁。
    """
    existing = {row.code for row in session.exec(select(PaymentMethodConfig)).all()}
    for code, name, currency, igtf, sort_order in DEFAULT_METHODS:
        if code in existing:
            continue
        _insert_default_method(
            session,
            code=code,
            name=name,
            currency=currency,
            igtf_enabled=igtf,
            sort_order=sort_order,
        )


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
        with session.begin_nested():
            method = get_method(session, "CASH_USD")
            enabled = bool(method.igtf_enabled) if method is not None else True
    except Exception:
        # 只回滚当前 savepoint；不能 rollback 外层收银/订单事务。
        return True
    return enabled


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