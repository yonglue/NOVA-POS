from fastapi.testclient import TestClient
from sqlmodel import Session, select

from app.database import get_session
from app.main import app
from app.models import AdminUser, InventoryTransaction, Product


def test_delete_inbound_transaction_rejects_negative_stock(client, session):
    part = Product(code="DEL-IN-1", name="Delete inbound", stock=2)
    session.add(part)
    session.commit()
    session.refresh(part)
    tx = InventoryTransaction(
        part_id=part.id,
        part_code=part.code,
        part_name=part.name,
        type="IN",
        quantity=5,
        unit_price=1.0,
        total_amount=5.0,
        customer_or_supplier="test",
    )
    session.add(tx)
    session.commit()
    session.refresh(tx)

    res = client.delete(f"/api/transactions/{tx.id}")

    assert res.status_code == 409, res.text
    session.expire_all()
    assert session.get(Product, part.id).stock == 2
    assert session.get(InventoryTransaction, tx.id) is not None


def _local_client(session):
    app.dependency_overrides[get_session] = lambda: session
    return TestClient(app, client=("127.0.0.1", 50000))


def test_setup_allows_local_request(session):
    local = _local_client(session)
    try:
        res = local.post(
            "/api/auth/setup",
            json={"username": "localadmin", "password": "strong-pass-123"},
        )
    finally:
        app.dependency_overrides.clear()

    assert res.status_code == 200, res.text
    assert session.exec(select(AdminUser)).first().username == "localadmin"


def test_setup_rejects_forwarded_remote_request(session):
    local = _local_client(session)
    try:
        res = local.post(
            "/api/auth/setup",
            json={"username": "attacker", "password": "strong-pass-123"},
            headers={"x-forwarded-for": "203.0.113.9"},
        )
    finally:
        app.dependency_overrides.clear()

    assert res.status_code == 403, res.text
    assert session.exec(select(AdminUser)).first() is None


def test_setup_rejects_direct_remote_request(session):
    app.dependency_overrides[get_session] = lambda: session
    remote = TestClient(app, client=("203.0.113.9", 50000))
    try:
        res = remote.post(
            "/api/auth/setup",
            json={"username": "attacker", "password": "strong-pass-123"},
        )
    finally:
        app.dependency_overrides.clear()

    assert res.status_code == 403, res.text
