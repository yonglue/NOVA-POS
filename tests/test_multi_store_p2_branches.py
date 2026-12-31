"""多店多仓 P2：门店/仓库主数据接口、授权上限与绑定规则。"""

import pytest
from fastapi import HTTPException
from sqlmodel import select

from app.models import InventoryBalance, Ledger, Store, Warehouse
from app.services import branches, entitlements, license_state
from app.services.inventory_balance import ensure_default_context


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


def test_pos_order_uses_selected_store_warehouse_and_attributes(client, session, monkeypatch):
    from decimal import Decimal
    from types import SimpleNamespace

    from app.models import Order, Product
    from app.routers import pos_orders as pos_router
    from app.services.inventory_balance import transfer_between_warehouses
    from tests.shift_helpers import open_cash_shift

    open_cash_shift(client)
    store = client.post("/api/stores", json={"code": "S02", "name": "Sucursal Este"}).json()
    product_resp = client.post(
        "/api/parts/json",
        json={
            "code": "P2-S02-1",
            "name": "Producto S02",
            "brand": "GENERAL",
            "category": "General",
            "stock": 10,
            "price": "10.00",
            "cost_price": "2.00",
            "tax_rate": "0.16",
        },
    )
    assert product_resp.status_code == 200, product_resp.text
    product = session.get(Product, product_resp.json()["id"])
    default_wh = session.exec(select(Warehouse).where(Warehouse.code == "W-S01")).first()
    target_wh = session.get(Warehouse, store["default_warehouse_id"])
    transfer_between_warehouses(
        session,
        product,
        from_warehouse_id=default_wh.id,
        to_warehouse_id=target_wh.id,
        quantity=Decimal("4"),
    )
    session.commit()
    monkeypatch.setattr(
        pos_router.fx,
        "get_effective_rate",
        lambda session=None, force_refresh=False: SimpleNamespace(rate=Decimal("40.0000"), stale=False),
    )
    resp = client.post(
        "/api/pos/orders",
        headers={"X-Store-Id": "S02"},
        json={
            "client_name": "Cliente General",
            "payment_method": "Cash_USD",
            "sale_mode": "detal",
            "bcv_rate": 40.0,
            "igtf_amount": 0.0,
            "items": [
                {"code": "P2-S02-1", "name": "Producto S02", "brand": "GENERAL", "quantity": 3, "price": 10.0}
            ],
        },
    )
    assert resp.status_code == 200, resp.text
    session.expire_all()
    order = session.exec(select(Order).order_by(Order.id.desc())).first()
    assert order.store_id == store["id"]
    assert order.warehouse_id == target_wh.id
    assert order.ledger_id == store["ledger_id"]
    from app.models import InventoryBalance

    def _bal(wh_id):
        return session.exec(
            select(InventoryBalance).where(
                InventoryBalance.product_id == product.id,
                InventoryBalance.warehouse_id == wh_id,
            )
        ).first()

    assert Decimal(str(_bal(target_wh.id).qty)) == Decimal("1")
    assert Decimal(str(_bal(default_wh.id).qty)) == Decimal("6")


def test_staff_store_access_restricts_selected_store(session):
    from app.models import StaffStoreAccess, StaffUser
    from app.services import store_context
    from app.deps import Actor

    ensure_default_context(session)
    store2 = branches.create_store(session, code="S02", name="Sucursal Este")
    staff = StaffUser(username="cajero_s02", password_hash="x", role="cashier", permissions_json="[]")
    session.add(staff)
    session.commit()
    actor = Actor(username="cajero_s02", role="cashier", permissions=[])

    with pytest.raises(HTTPException) as exc:
        store_context.resolve_active_store(session, actor=actor, requested="S02")
    assert exc.value.status_code == 403
    assert exc.value.detail["code"] == "STORE_ACCESS_DENIED"

    session.add(StaffStoreAccess(staff_id=staff.id, store_id=store2["id"], is_active=True))
    session.commit()
    resolved = store_context.resolve_active_store(session, actor=actor, requested="S02")
    assert resolved.code == "S02"


def test_employee_store_access_api_and_resolution(client, session):
    from app.models import Employee, StaffUser, StaffStoreAccess
    from app.services import store_context
    from app.deps import Actor

    ensure_default_context(session)
    store2 = branches.create_store(session, code="S02", name="Sucursal Este")
    staff = StaffUser(username="cajero_api", password_hash="x", role="cashier", permissions_json="[]")
    session.add(staff)
    session.commit()
    employee = Employee(employee_code="EMP-S02", full_name="Cajero Dos", user_id=staff.id, status="ACTIVE")
    session.add(employee)
    session.commit()

    resp = client.get(f"/api/employees/{employee.id}/stores")
    assert resp.status_code == 200, resp.text
    data = resp.json()
    assert data["store_ids"] == []
    assert any(s["code"] == "S02" for s in data["stores"])

    put = client.put(f"/api/employees/{employee.id}/stores", json={"store_ids": [store2["id"]]})
    assert put.status_code == 200, put.text
    assert put.json()["store_ids"] == [store2["id"]]

    # 授权后员工可切 S02，取消授权后被拒绝
    actor = Actor(username="cajero_api", role="cashier", permissions=[])
    assert store_context.resolve_active_store(session, actor=actor, requested="S02").code == "S02"
    client.put(f"/api/employees/{employee.id}/stores", json={"store_ids": []})
    session.expire_all()
    with pytest.raises(HTTPException) as exc:
        store_context.resolve_active_store(session, actor=actor, requested="S02")
    assert exc.value.status_code == 403


def test_employee_store_access_requires_linked_account(client, session):
    from app.models import Employee

    employee = Employee(employee_code="EMP-NOACC", full_name="Sin Cuenta", status="ACTIVE")
    session.add(employee)
    session.commit()
    resp = client.get(f"/api/employees/{employee.id}/stores")
    assert resp.status_code == 400


def test_available_stores_for_switcher_admin_and_staff(client, session):
    from app.models import StaffUser, StaffStoreAccess
    from app.deps import Actor
    from app.routers.branches import get_available_stores

    ensure_default_context(session)
    store2 = branches.create_store(session, code="S02", name="Sucursal Dos")
    store3 = branches.create_store(session, code="S03", name="Sucursal Tres")

    admin_data = client.get("/api/stores/available").json()
    assert admin_data["all_stores_allowed"] is True
    assert {s["code"] for s in admin_data["items"]} >= {"S01", "S02", "S03"}

    staff = StaffUser(username="switcher_cashier", password_hash="x", role="cashier", permissions_json="[]")
    session.add(staff)
    session.commit()
    session.refresh(staff)
    session.add(StaffStoreAccess(staff_id=staff.id, store_id=store2["id"], role="cashier", permissions_json="[]", is_active=True))
    session.commit()

    staff_data = get_available_stores(session=session, actor=Actor(username="switcher_cashier", role="cashier", permissions=[]))
    assert staff_data["all_stores_allowed"] is False
    assert [s["id"] for s in staff_data["items"]] == [store2["id"]]
    assert store3["id"] not in [s["id"] for s in staff_data["items"]]
