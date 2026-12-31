"""P5 税务分店：门店 <-> TaxProfile.store_key 与默认门店解析。"""

from __future__ import annotations

from typing import Optional

from sqlmodel import Session, select

from app.fiscal.models import TaxProfile
from app.models import Store


def get_default_store_id(session: Session) -> Optional[int]:
    """默认门店：优先 code=S01，其次按 code 排序第一家门店。"""
    store = session.exec(select(Store).where(Store.code == "S01")).first()
    if store is None:
        store = session.exec(select(Store).order_by(Store.code.asc())).first()
    return store.id if store is not None else None


def store_key_for_store_id(session: Session, store_id: Optional[int]) -> str:
    """接口传 store_id -> TaxProfile.store_key；S01/空沿用历史 default。"""
    if store_id is None:
        return "default"
    store = session.get(Store, int(store_id))
    if store is None:
        from fastapi import HTTPException

        raise HTTPException(status_code=404, detail="STORE_NOT_FOUND")
    if (store.code or "").upper() == "S01":
        return "default"
    return f"store:{store.id}"


def store_id_for_tax_profile(session: Session, profile: Optional[TaxProfile]) -> Optional[int]:
    """TaxProfile -> 过滤用的门店 id；default 视为默认门店 S01。"""
    key = (profile.store_key if profile is not None else "default") or "default"
    if key.startswith("store:"):
        try:
            sid = int(key.split(":", 1)[1])
        except ValueError:
            return None
        if session.get(Store, sid) is not None:
            return sid
        return None
    return get_default_store_id(session)
