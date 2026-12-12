"""商品期初库存：查询与独立修正单。

原始 INIT 流水不动，修正只记净差额；修正必须带幂等号与原因。
"""

from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlmodel import Session

from app.database import get_session
from app.deps import Actor, RequirePermission
from app.i18n import t
from app.models import Product
from app.schemas import QuantityType
from app.services.idempotency import commit_idempotent, operation_key, replay_or_conflict
from app.services.initial_stock import correct_initial_stock, get_initial_stock_info
import logging

logger = logging.getLogger(__name__)

router = APIRouter(tags=["配件"])


class InitialStockCorrectionPayload(BaseModel):
    new_quantity: QuantityType = Field(le=10_000_000)
    reason: str = Field(min_length=1, max_length=200)
    request_id: Optional[str] = Field(default=None, max_length=64)


@router.get("/api/parts/{part_id}/initial-stock")
def get_part_initial_stock(
    part_id: int,
    session: Session = Depends(get_session),
    actor: Actor = Depends(RequirePermission("parts:view")),
):
    """商品详情用：返回建档期初和当前库存，不暴露修改入口权限。"""
    part = session.get(Product, part_id)
    if part is None:
        raise HTTPException(status_code=404, detail=t("PART_NOT_FOUND"))
    return get_initial_stock_info(session, part)


@router.post("/api/parts/{part_id}/initial-stock/correction")
def correct_part_initial_stock(
    part_id: int,
    payload: InitialStockCorrectionPayload,
    session: Session = Depends(get_session),
    actor: Actor = Depends(RequirePermission("parts:stock_adjust")),
):
    """独立期初修正单：原始 INIT 流水不动，账本只记净差额。"""
    idem_key = operation_key("initial_stock_correction", payload.request_id)
    replayed = replay_or_conflict(
        session, idem_key, "initial_stock_correction", payload
    )
    if replayed is not None:
        return replayed

    part = session.get(Product, part_id)
    if part is None:
        raise HTTPException(status_code=404, detail=t("PART_NOT_FOUND"))

    try:
        result = correct_initial_stock(
            session,
            part=part,
            new_quantity=payload.new_quantity,
            reason=payload.reason,
            actor=actor,
        )
        result, replayed = commit_idempotent(
            session, idem_key, "initial_stock_correction", payload, result
        )
        if replayed:
            return result
        return result
    except HTTPException:
        session.rollback()
        raise
    except Exception:
        session.rollback()
        logger.exception("Initial stock correction failed; transaction rolled back")
        raise
