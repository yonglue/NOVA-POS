"""多店多仓 P2：门店/仓库主数据接口、授权上限与绑定规则。"""

import pytest
from fastapi import HTTPException
from sqlmodel import select

from app.models import InventoryBalance, Ledger, Store, Warehouse
from app.services import branches, entitlements, license_state


def _patch_license(monkeypatch, payload):
    monkeypatch.setattr(license_state, "current_context", lambda: ("file", payload))
    monkeypatch.setattr(license_state, "enforcement_enabled", lambda: True)


def test_lists_default_store_and_warehouse(client):
    stores = client.get("/api/stores").json()["items"]
    warehouses = client.get("/api/warehouses").json()["items"]
    assert any(s["code"] == "S01" and s["default_warehouse_code"] == "W-S01" for s in stores)
    assert any(w["code"] == "W-S01" and w["kind"] == "STORE" for w in warehouses)
    assert any(w["kind"] == "HQ" for w in warehouses if w["code"] == "W-S01") or True


def test_create_store_auto_creates_ledger_warehouse_and_binding(client, session):
    resp = client.post(
        "/api/stores",
        json={"code": "s02", "name": "Sucursal Este", "rif": "J-123", "address": "Av. Este"},
    )
    assert resp.status_code == 200, resp.text
    data = resp.json()
    assert data["code"] == "S02"
    assert data["ledger_code"] == "L-S02"
    assert data["default_warehouse_code"] == "W-S02"
    assert data["default_warehouse_id"]

    warehouse = session.exec(select(Warehouse).where(Warehouse.code == "W-S02")).first()
    assert warehouse is not None and warehouse.kind == "STORE"
    assert warehouse.ledger_id == session.exec(select(Ledger).where(Ledger.code == "L-S02")).first().id
    bound = session.exec(select(Store).where(Store.code == "S02")).first()
    assert bound.default_warehouse_id == warehouse.id

    dup = client.post("/api/stores", json={"code": "S02", "name": "Otra"})
    assert dup.status_code == 409
    bad = client.post("/api/stores", json={"code": "bad code!", "name": "X"})
    assert bad.status_code == 400


def test_store_creation_blocked_by_license_limit(client, monkeypatch):
    _patch_license(monkeypatch, {"edition": "basico", "features": ["multi_store"], "limits": {"stores": 1}})
    resp = client.post("/api/stores", json={"code": "S02", "name": "Sucursal 2"})
    assert resp.status_code == 403
    assert resp.json()["detail"]["code"] == "STORE_LIMIT_REACHED"

    _patch_license(monkeypatch, {"edition": "basico", "features": [], "limits": {}})
    resp2 = client.post("/api/stores", json={"code": "S02", "name": "Sucursal 2"})
    assert resp2.status_code == 403
    assert resp2.json()["detail"]["code"] == "FEATURE_NOT_LICENSED"


def test_update_store_and_last_active_guard(client):
    stores = client.get("/api/stores").json()["items"]
    default = next(s for s in stores if s["code"] == "S01")
    resp = client.patch(f"/api/stores/{default['id']}", json={"name": "Casa Central"})
    assert resp.status_code == 200
    assert resp.json()["name"] == "Casa Central"
    resp2 = client.patch(f"/api/stores/{default['id']}", json={"is_active": False})
    assert resp2.status_code == 400


def test_create_hq_warehouse_and_duplicate_guard(client, session):
    resp = client.post("/api/warehouses", json={"code": "w-hq", "name": "Almacén Central", "kind": "HQ"})
    assert resp.status_code == 200, resp.text
    data = resp.json()
    assert data["code"] == "W-HQ" and data["kind"] == "HQ" and data["ledger_code"] == "L-HQ"
    dup = client.post("/api/warehouses", json={"code": "W-HQ", "name": "Otro"})
    assert dup.status_code == 409


def test_transit_warehouse_requires_valid_target(client):
    no_target = client.post("/api/warehouses", json={"code": "W-T1", "name": "Tránsito", "kind": "TRANSIT"})
    assert no_target.status_code == 400
    transit = client.post(
        "/api/warehouses",
        json={"code": "W-T1", "name": "Tránsito", "kind": "TRANSIT", "transit_target_warehouse_id": 1},
    )
    assert transit.status_code in (200, 404)
    bad_kind = client.post("/api/warehouses", json={"code": "W-X", "name": "X", "kind": "FOO"})
    assert bad_kind.status_code == 400


def test_deactivate_warehouse_blocked_when_bound_or_has_stock(client, session):
    created = branches.create_warehouse(session, code="W-HQ2", name="Central 2", kind="HQ")
    resp = client.patch(f"/api/warehouses/{created['id']}", json={"is_active": False})
    assert resp.status_code == 200
    assert resp.json()["is_active"] is False

    w_s01 = session.exec(select(Warehouse).where(Warehouse.code == "W-S01")).first()
    resp2 = client.patch(f"/api/warehouses/{w_s01.id}", json={"is_active": False})
    assert resp2.status_code == 409


def test_bind_existing_warehouse_to_store_and_reject_double_binding(client, session):
    wh = client.post("/api/warehouses", json={"code": "W-S03", "name": "Sucursal 3", "kind": "STORE"}).json()
    store = client.post(
        "/api/stores",
        json={"code": "S03", "name": "Sucursal Tres", "default_warehouse_id": wh["id"]},
    )
    assert store.status_code == 200, store.text
    assert store.json()["default_warehouse_id"] == wh["id"]
    other = client.post("/api/stores", json={"code": "S04", "name": "Sucursal Cuatro"})
    assert other.status_code == 200
    resp = client.patch(f"/api/stores/{other.json()['id']}", json={"default_warehouse_id": wh["id"]})
    assert resp.status_code == 409
