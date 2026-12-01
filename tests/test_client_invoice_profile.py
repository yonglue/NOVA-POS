from app.deps import Actor, get_current_actor
from app.main import app
from app.models import Client


def _act_as(actor: Actor) -> None:
    app.dependency_overrides[get_current_actor] = lambda: actor


def test_invoice_profile_only_for_pos_or_pii(client, session):
    target = Client(name="Cliente Factura", phone="0414-1234567", address="Calle 1", rif_or_cedula="J-123")
    session.add(target)
    session.commit()
    session.refresh(target)

    _act_as(Actor(username="viewer", role="staff", permissions=["clients:view"]))
    denied = client.get(f"/api/clients/{target.id}/invoice-profile")
    assert denied.status_code == 403

    _act_as(Actor(username="cashier", role="staff", permissions=["pos:access"]))
    allowed = client.get(f"/api/clients/{target.id}/invoice-profile")
    assert allowed.status_code == 200
    data = allowed.json()
    assert set(data) == {"id", "name", "store_name", "rif_or_cedula"}
    assert data["rif_or_cedula"] == "J-123"
    assert "phone" not in data and "address" not in data
    assert allowed.headers["cache-control"] == "no-store, private"

    _act_as(Actor(username="manager", role="manager", permissions=["clients:pii"]))
    assert client.get(f"/api/clients/{target.id}/invoice-profile").status_code == 200


def test_client_lookup_contact_for_pos_but_not_view_only(client, session):
    target = Client(
        name="Cliente Duplicado",
        phone="0414-1234567",
        address="Calle 1",
        rif_or_cedula="J-12345678",
    )
    session.add(target)
    session.commit()
    session.refresh(target)

    _act_as(Actor(username="cashier", role="cashier", permissions=["pos:access"]))
    for query in ("Cliente Duplicado", "0414-1234567", "J-12345678"):
        res = client.get("/api/clients/lookup", params={"q": query})
        assert res.status_code == 200
        row = next(item for item in res.json()["items"] if item["id"] == target.id)
        assert row["phone"] == "0414-1234567"
        assert row["rif_or_cedula"] == "J-12345678"

    _act_as(Actor(username="viewer", role="staff", permissions=["clients:view"]))
    res = client.get("/api/clients/lookup", params={"q": "J-12345678"})
    assert res.status_code == 200
    row = next(item for item in res.json()["items"] if item["id"] == target.id)
    assert "phone" not in row
    assert "rif_or_cedula" not in row
