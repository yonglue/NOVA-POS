"""多门店 P2：费用/采购/班次/日结归属 store_id / ledger_id。"""

from sqlmodel import select

from app.deps import Actor, get_current_actor
from app.models import AdminUser, Expense, Store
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
