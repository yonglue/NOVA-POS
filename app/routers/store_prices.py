"""分店独立价目接口（多店多仓 P2）。"""

from __future__ import annotations

from typing import List, Optional

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, Field
from sqlmodel import Session

from app.database import get_session
from app.deps import Actor, RequirePermission, get_current_actor
from app.services import store_prices
from app.services.audit import audit_detail, log_action

router = APIRouter(tags=["store-prices"])


class StorePriceItem(BaseModel):
    product_id: int
    price: Optional[float] = None
    mayorista_price: Optional[float] = None
    mayor2_price: Optional[float] = None
    mayor3_price: Optional[float] = None


class StorePricesPayload(BaseModel):
    items: List[StorePriceItem] = Field(default_factory=list)


class CopyStorePricesPayload(BaseModel):
    source_store_id: int
    only_missing: bool = False


@router.get("/api/stores/{store_id}/prices")
def get_store_prices(
    store_id: int,
    search: str = Query(default=""),
    limit: int = Query(default=200, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
    session: Session = Depends(get_session),
    _actor: Actor = Depends(get_current_actor),
):
    return store_prices.list_store_prices(
        session, store_id, search=search, limit=limit, offset=offset
    )


@router.put("/api/stores/{store_id}/prices")
def put_store_prices(
    store_id: int,
    payload: StorePricesPayload,
    session: Session = Depends(get_session),
    actor: Actor = Depends(RequirePermission("parts:manage")),
):
    result = store_prices.upsert_store_prices(
        session, store_id, [item.model_dump() for item in payload.items]
    )
    log_action(
        session,
        username=actor.username,
        role=actor.role,
        action="STORE_PRICES_UPDATE",
        details=audit_detail(
            "Precios de tienda actualizados: tienda={store_id}, productos={count}",
            store_id=store_id,
            count=result["updated"],
        ),
    )
    session.commit()
    return result


@router.post("/api/stores/{store_id}/prices/copy")
def post_copy_store_prices(
    store_id: int,
    payload: CopyStorePricesPayload,
    session: Session = Depends(get_session),
    actor: Actor = Depends(RequirePermission("parts:manage")),
):
    result = store_prices.copy_store_prices(
        session,
        store_id,
        payload.source_store_id,
        only_missing=payload.only_missing,
    )
    log_action(
        session,
        username=actor.username,
        role=actor.role,
        action="STORE_PRICES_COPY",
        details=audit_detail(
            "Precios copiados: origen={source}, destino={target}, count={count}",
            source=payload.source_store_id,
            target=store_id,
            count=result["copied"],
        ),
    )
    session.commit()
    return result
