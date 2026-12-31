"""内置支付渠道（固定 Cashea，只读接口）。"""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from sqlmodel import Session

from app.database import get_session
from app.deps import Actor, RequireAnyPermission
from app.models import PaymentChannel
from app.services.payment_channels import (
    custom_split_key,
    ensure_builtin_cashea_channel,
)

router = APIRouter(tags=["POS 收银"])


def _channel_dict(row: PaymentChannel) -> dict:
    return {
        "id": row.id,
        "name": row.name,
        "currency": row.currency or "Bs",
        "requires_reference": bool(row.requires_reference),
        "is_active": bool(row.is_active),
        "sort_order": int(row.sort_order or 0),
        "split_key": custom_split_key(row.id),
    }


@router.get("/api/payment-channels")
def list_payment_channels(
    include_inactive: bool = Query(False),  # 兼容旧前端调用；内置渠道固定启用
    session: Session = Depends(get_session),
    actor: Actor = Depends(
        RequireAnyPermission("pos:access", "pos:checkout", "settings:manage")
    ),
):
    """收银台读取固定内置渠道：只有 Cashea，不接受后台增删改。"""
    row = ensure_builtin_cashea_channel(session, commit=True)
    return {"items": [_channel_dict(row)]}
