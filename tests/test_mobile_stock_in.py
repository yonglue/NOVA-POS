from sqlmodel import Session, select

from app.models import InventoryTransaction, Product


def _part(session: Session, code="MOBILE-IN-1", stock=4, cost=2.0):
    part = Product(code=code, name=f"Part {code}", brand="GENERAL", stock=stock, cost_price=cost, price=10.0)
    session.add(part)
    session.commit()
    session.refresh(part)
    return part


def test_mobile_stock_in_balances_match_committed_stock(client, session):
    part = _part(session)
    res = client.post(
        "/api/inventory/stock-in",
        json={"items": [{"part_id": part.id, "quantity": 5}, {"part_id": part.id, "quantity": 5}], "request_id": "mobile-1"},
    )
    assert res.status_code == 200, res.text
    assert res.json()["processed_count"] == 2

    session.expire_all()
    assert session.get(Product, part.id).stock == 14
    txs = session.exec(
        select(InventoryTransaction)
        .where(InventoryTransaction.part_id == part.id)
        .order_by(InventoryTransaction.id)
    ).all()
    assert [tx.balance_after for tx in txs] == [9, 14]


def test_mobile_stock_in_is_idempotent(client, session):
    part = _part(session, code="MOBILE-IN-2")
    body = {"items": [{"part_id": part.id, "quantity": 3}], "request_id": "mobile-2"}
    first = client.post("/api/inventory/stock-in", json=body)
    second = client.post("/api/inventory/stock-in", json=body)
    assert first.status_code == 200, first.text
    assert second.status_code == 200, second.text
    assert first.json()["batch_no"] == second.json()["batch_no"]

    session.expire_all()
    assert session.get(Product, part.id).stock == 7
    assert len(session.exec(select(InventoryTransaction).where(InventoryTransaction.part_id == part.id)).all()) == 1


def test_mobile_stock_in_rejects_same_request_id_with_different_body(client, session):
    part = _part(session, code="MOBILE-IN-3")
    body = {"items": [{"part_id": part.id, "quantity": 3}], "request_id": "mobile-3"}
    assert client.post("/api/inventory/stock-in", json=body).status_code == 200
    res = client.post(
        "/api/inventory/stock-in",
        json={"items": [{"part_id": part.id, "quantity": 4}], "request_id": "mobile-3"},
    )
    assert res.status_code == 409
