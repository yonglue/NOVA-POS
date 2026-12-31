"""内置 Cashea 支付渠道（非现金 Bs 渠道）。

- 五个内置渠道保持在代码内固定；
- Cashea 作为固定内置渠道，由代码自动确保存在，不再由管理员在后台配置；
- 订单 payment_splits 使用 `custom_<id>` 键，结算时按 Bs 计入实收；
- 结账时把渠道名称快照写入 Order.custom_payment_labels，便于历史小票回显。
"""

from __future__ import annotations

import re
from datetime import datetime
from typing import Optional

from fastapi import HTTPException
from sqlalchemy import func, or_
from sqlalchemy.dialects import postgresql as pg_dialect
from sqlalchemy.dialects import sqlite as sqlite_dialect
from sqlmodel import Session, select

from app.i18n import t
from app.models import PaymentChannel, _VENEZUELA_TZ

CUSTOM_SPLIT_RE = re.compile(r"^custom_(\d+)$")
BUILTIN_CASHEA_NAME = "Cashea"
BUILTIN_CASHEA_KEY = "cashea"
BUILTIN_CASHEA_SPEC = {
    "name": BUILTIN_CASHEA_NAME,
    "builtin_key": BUILTIN_CASHEA_KEY,
    "currency": "Bs",
    "requires_reference": True,
    "is_active": True,
    "sort_order": 0,
}


def ensure_builtin_cashea_channel(
    session: Session, *, commit: bool = False
) -> PaymentChannel:
    """确保固定内置的 Cashea 渠道存在，并把规则收敛到代码口径。

    迁移会预置该记录；这里兜底覆盖旧库、测试库以及曾被后台停用/改名的场景。
    """
    def _query_row() -> Optional[PaymentChannel]:
        return session.exec(
            select(PaymentChannel)
            .where(
                or_(
                    PaymentChannel.builtin_key == BUILTIN_CASHEA_KEY,
                    func.lower(PaymentChannel.name) == BUILTIN_CASHEA_NAME.lower(),
                )
            )
            .order_by(PaymentChannel.id.asc())
        ).first()

    row = _query_row()
    now = datetime.now(_VENEZUELA_TZ).replace(tzinfo=None)
    if row is None:
        values = {
            **BUILTIN_CASHEA_SPEC,
            "created_at": now,
            "updated_at": now,
        }
        table = PaymentChannel.__table__
        dialect = session.get_bind().dialect.name
        if dialect == "postgresql":
            stmt = (
                pg_dialect.insert(table)
                .values(**values)
                .on_conflict_do_nothing(index_elements=["builtin_key"])
            )
            session.execute(stmt)
            session.flush()
        elif dialect == "sqlite":
            stmt = (
                sqlite_dialect.insert(table)
                .values(**values)
                .on_conflict_do_nothing(index_elements=["builtin_key"])
            )
            session.execute(stmt)
            session.flush()
        else:
            session.add(PaymentChannel(**values))
            session.flush()
        row = _query_row()
        if row is None:
            raise RuntimeError("No se pudo inicializar el canal integrado Cashea")
    else:
        changed = False
        for key, value in BUILTIN_CASHEA_SPEC.items():
            if getattr(row, key) != value:
                setattr(row, key, value)
                changed = True
        if changed:
            row.updated_at = now
            session.add(row)
            session.flush()
    if commit:
        session.commit()
        session.refresh(row)
    return row


def custom_split_key(channel_id: int) -> str:
    return f"custom_{int(channel_id)}"


def parse_custom_split_key(key: object) -> Optional[int]:
    match = CUSTOM_SPLIT_RE.match(str(key or ""))
    if not match:
        return None
    try:
        return int(match.group(1))
    except (TypeError, ValueError):
        return None


def custom_split_keys(splits: Optional[dict]) -> list[str]:
    """返回 splits 里所有自定义渠道键（保持调用方顺序）。"""
    if not isinstance(splits, dict):
        return []
    return [str(key) for key in splits.keys() if parse_custom_split_key(key) is not None]


def _positive_amount(value) -> bool:
    try:
        return float(value or 0) > 0.004
    except (TypeError, ValueError):
        return False


def resolve_custom_payment_channels(
    session: Session, splits: Optional[dict]
) -> tuple[dict[str, str], bool]:
    """校验自定义渠道键并返回 (key→成交时名称, 是否有渠道要求参考号)。

    - 未知渠道 id（比如客户端伪造 custom_999）直接 400；
    - 已停用但真实存在的渠道仍允许提交（离线排队后管理员停用的场景），
      名称快照照常保存；
    - 只有金额 > 0 的渠道才参与参考号必填判断。
    """
    keys = [key for key in custom_split_keys(splits) if _positive_amount(splits.get(key))]
    if not keys:
        return {}, False
    ensure_builtin_cashea_channel(session)
    ids = [parse_custom_split_key(key) for key in keys]
    ids = [channel_id for channel_id in ids if channel_id is not None]
    rows = session.exec(select(PaymentChannel).where(PaymentChannel.id.in_(ids))).all()
    by_id = {row.id: row for row in rows}
    labels: dict[str, str] = {}
    requires_reference = False
    for key, channel_id in zip(keys, ids):
        row = by_id.get(channel_id)
        if row is None:
            raise HTTPException(
                status_code=400,
                detail={
                    "code": "PAYMENT_CHANNEL_NOT_FOUND",
                    "message": t("PAYMENT_CHANNEL_NOT_FOUND"),
                },
            )
        labels[key] = row.name
        if row.requires_reference:
            requires_reference = True
    return labels, requires_reference
