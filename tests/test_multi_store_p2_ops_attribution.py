"""多门店 P2：费用/采购/班次/日结归属 store_id / ledger_id。"""

from sqlmodel import select

from app.deps import Actor, get_current_actor
import json

import json

from app.models import (
    AdminUser,
    Employee,
    Expense,
    InventoryTransaction,
    Product,
    PurchaseOrder,
    StaffStoreAccess,
    StaffUser,
    Store,
    Supplier,
    Warehouse,
)
from app.security import create_access_token
from app.services.inventory_balance import ensure_default_context


def test_expense_uses_store_header_and_filters_by_store(client, session):
    default_store, _wh, default_ledger = ensure_default_context(session)
    session.add(AdminUser(username="test_bot", password_hash="x", role="super_admin"))
    store2 = Store(code="S02", name="Sucursal Dos", is_active=True)
    session.add(store2)
    session.commit()
    session.refresh(store2)

    resp = client.post(
        "/api/expenses",
        headers={"X-Store-Id": "S02"},
        json={"category": "Servicios", "amount": 15.0, "description": "Gasto sede 2"},
    )
    assert resp.status_code == 200, resp.text
    data = resp.json()["data"]
    assert data["store_id"] == store2.id
    # S02 未单独建账套时回退默认账套，保证费用不会没有账套归属
    assert data["ledger_id"] == default_ledger.id

    resp2 = client.post(
        "/api/expenses",
        json={"category": "Servicios", "amount": 9.0, "description": "Gasto matriz"},
    )
    assert resp2.status_code == 200, resp2.text
    assert resp2.json()["data"]["store_id"] == default_store.id

    rows = client.get("/api/expenses", params={"store_id": store2.id}).json()
    assert [r["description"] for r in rows] == ["Gasto sede 2"]
    session.expire_all()
    assert len(session.exec(select(Expense)).all()) == 2


def test_purchase_receive_uses_selected_warehouse_and_ledger(client, session):
    default_store, _wh, default_ledger = ensure_default_context(session)
    hq_ledger = default_ledger
    hq_wh = Warehouse(code="W-HQ-T", name="Almacén Central", kind="HQ", ledger_id=hq_ledger.id, is_active=True)
    transit = Warehouse(code="W-TR-T", name="Tránsito", kind="TRANSIT", ledger_id=hq_ledger.id, is_active=True)
    supplier = Supplier(name="Proveedor Multi")
    part = Product(code="PO-MULTI-1", name="Artículo multi", brand="GENERAL", stock=0, cost_price=0, price=0)
    session.add_all([hq_wh, transit, supplier, part])
    session.commit()
    for obj in (hq_wh, transit, supplier, part):
        session.refresh(obj)
    items = [{"code": part.code, "brand": "GENERAL", "name": part.name, "quantity": 4, "unit_price": 2.5}]
    po = PurchaseOrder(po_no="PO-MULTI-1", supplier_id=supplier.id, items_json=json.dumps(items), store_id=default_store.id)
    session.add(po)
    session.commit()
    session.refresh(po)

    bad = client.post(f"/api/purchase-orders/{po.id}/receive", json={"warehouse_id": transit.id, "confirm_price_anomaly": True})
    assert bad.status_code == 400

    resp = client.post(
        f"/api/purchase-orders/{po.id}/receive",
        json={"warehouse_id": hq_wh.id, "confirm_price_anomaly": True},
    )
    assert resp.status_code == 200, resp.text
    session.expire_all()
    po_db = session.get(PurchaseOrder, po.id)
    assert po_db.warehouse_id == hq_wh.id
    assert po_db.ledger_id == hq_ledger.id
    tx = session.exec(select(InventoryTransaction).where(InventoryTransaction.part_code == part.code)).first()
    assert tx is not None and tx.warehouse_id == hq_wh.id


def test_staff_store_permissions_override_by_store(real_auth_client, session):
    default_store, _wh, _ledger = ensure_default_context(session)
    store2 = Store(code="S02", name="Sucursal Dos", is_active=True)
    staff = StaffUser(
        username="cajero_multi",
        password_hash="x",
        role="cashier",
        permissions_json=json.dumps(["pos:checkout"]),
    )
    session.add_all([store2, staff])
    session.commit()
    session.refresh(store2)
    session.refresh(staff)
    session.add_all([
        StaffStoreAccess(
            staff_id=staff.id,
            store_id=default_store.id,
            role="manager",
            permissions_json=json.dumps(["financial:view"]),
            is_active=True,
        ),
        StaffStoreAccess(
            staff_id=staff.id,
            store_id=store2.id,
            role="cashier",
            permissions_json=json.dumps(["pos:checkout"]),
            is_active=True,
        ),
    ])
    session.commit()
    token = create_access_token("cajero_multi", "cashier", token_version=0)

    ok = real_auth_client.get("/api/expenses", headers={"Authorization": f"Bearer {token}"})
    assert ok.status_code == 200, ok.text
    denied = real_auth_client.get(
        "/api/expenses",
        headers={"Authorization": f"Bearer {token}", "X-Store-Id": "S02"},
    )
    assert denied.status_code == 403

    resp = real_auth_client.get(
        f"/api/expenses?store_id={store2.id}",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert resp.status_code == 200


def test_put_employee_stores_supports_per_store_role_permissions(client, session):
    default_store, _wh, _ledger = ensure_default_context(session)
    store2 = Store(code="S02", name="Sucursal Dos", is_active=True)
    staff = StaffUser(username="emp_multi", password_hash="x", role="cashier", permissions_json='["pos:checkout"]')
    session.add_all([store2, staff])
    session.commit()
    session.refresh(store2)
    session.refresh(staff)
    emp = Employee(employee_code="EMP-M1", full_name="Multi Store", user_id=staff.id)
    session.add(emp)
    session.commit()
    session.refresh(emp)

    resp = client.put(
        f"/api/employees/{emp.id}/stores",
        json={
            "stores": [
                {"store_id": default_store.id, "role": "manager", "permissions": ["financial:view"]},
                {"store_id": store2.id, "role": "cashier", "permissions": ["pos:checkout"]},
            ]
        },
    )
    assert resp.status_code == 200, resp.text
    data = resp.json()
    by_id = {row["id"]: row for row in data["stores"]}
    assert by_id[default_store.id]["role"] == "manager"
    assert by_id[default_store.id]["permissions"] == ["financial:view"]
    assert by_id[store2.id]["role"] == "cashier"
    assert by_id[store2.id]["permissions"] == ["pos:checkout"]
