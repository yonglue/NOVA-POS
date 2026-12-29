"""门店抬头覆盖：打印单据时优先用门店 RIF/地址/电话/Logo，空字段回退系统公司设置。"""

from __future__ import annotations

from typing import Optional


def store_company_overrides(
    settings=None, store=None
) -> dict:
    """返回门店抬头发票字段；store 为空时全部回退系统设置。"""
    def _s(obj, attr: str) -> str:
        return str(getattr(obj, attr, "") or "").strip() if obj is not None else ""

    store = store
    name = _s(store, "name") or _s(settings, "company_name")
    rif = _s(store, "rif") or _s(settings, "rif")
    address = _s(store, "address") or _s(settings, "address")
    phone = _s(store, "phone") or _s(settings, "phone")
    logo = _s(store, "logo") or _s(settings, "logo_url")
    return {
        "name": name,
        "rif": rif,
        "address": address,
        "phone": phone,
        "logo_url": logo,
    }


def apply_store_header(company: dict, settings=None, store=None) -> dict:
    if store is None:
        return company
    overrides = store_company_overrides(settings=settings, store=store)
    updated = dict(company or {})
    updated.update({k: v for k, v in overrides.items() if v})
    meta_parts = [
        f"RIF: {updated['rif']}" if updated.get("rif") else "",
        updated.get("address", ""),
        updated.get("phone", ""),
        updated.get("email", ""),
    ]
    updated["meta"] = " · ".join(p for p in meta_parts if p)
    return updated
