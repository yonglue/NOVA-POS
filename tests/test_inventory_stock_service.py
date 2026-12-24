"""D1：批量、手工、盘点三条写路径共用 stock service 的契约测试。"""

from fastapi.testclient import TestClient
from sqlmodel import Session, select

from app.models import InventoryTransaction, Product


def _part(session: Session, code: str = "D1-1", stock: int = 10, cost: float = 2.0) -> Product:
    part = Product(
        code=code,
        name=f"Producto {code}",
        brand="GENERAL",
        stock=stock,
        price=10.0,
        cost_price=cost,
    )
    session.add(part)
    session.commit()
    session.refresh(part)
    return part


def _tx_by_batch(session: Session, batch_no: str) -> InventoryTransaction:
    session.expire_all()
    return session.exec(
        select(InventoryTransaction).where(InventoryTransaction.batch_no == batch_no)
    ).one()


def test_three_write_paths_share_transaction_contract(client: TestClient, session: Session):
    part = _part(session, "D1-CONTRACT", 10)

    manual = client.post(
        "/api/transactions",
        json={
            "type": "IN",
            "part_code": part.code,
            "part_name": part.name,
            "quantity": 2,
            "unit_price": 2.0,
            "customer_or_supplier": "Manual",
        },
    )
    assert manual.status_code == 200, manual.text
    manual_body = manual.json()
    assert manual_body["batch_no"].startswith("MANUAL-")
    assert manual_body["kind"] == "in"
    assert manual_body["balance_after"] == 12
    assert manual_body["operator"] == "test_bot"
    session.expire_all()
    manual_tx = session.get(InventoryTransaction, manual_body["id"])

    batch = client.post(
        "/api/inventory/batch-movements",
        json={
            "direction": "OUT",
            "reason": "DAMAGE",
            "reference": "Lote prueba",
            "items": [{"part_id": part.id, "quantity": 1, "unit_price": 2.0}],
        },
    )
    assert batch.status_code == 200, batch.text
    batch_body = batch.json()
    batch_tx = _tx_by_batch(session, batch_body["batch_no"])

    audit = client.post(
        "/api/inventory/audit",
        json={
            "items": [
                {"part_id": part.id, "expected_stock": 11, "actual_stock": 7, "reason": "Conteo"}
            ],
            "reason": "Conteo mensual",
        },
    )
    assert audit.status_code == 200, audit.text
    audit_tx = _tx_by_batch(session, audit.json()["batch_no"])

    rows = [manual_tx, batch_tx, audit_tx]
    for row in rows:
        assert row.part_id == part.id
        assert row.part_code == part.code
        assert row.part_name == part.name
        assert row.balance_after is not None
        assert row.operator == "test_bot"
        assert row.batch_no
        assert row.kind in {"in", "out", "adjust"}
        assert row.unit_price >= 0
        assert row.total_amount >= 0

    assert batch_tx.kind == "out"
    assert batch_tx.balance_after == 11
    assert audit_tx.kind == "adjust"
    assert audit_tx.balance_after == 7
    assert audit_tx.quantity == 4

    session.expire_all()
    assert session.get(Product, part.id).stock == 7


def test_all_three_paths_reject_negative_stock_without_writes(
    client: TestClient, session: Session
):
    part = _part(session, "D1-NEGATIVE", 5)

    manual = client.post(
        "/api/transactions",
        json={
            "type": "OUT",
            "part_code": part.code,
            "part_name": part.name,
            "quantity": 6,
            "unit_price": 1.0,
            "customer_or_supplier": "Manual",
        },
    )
    assert manual.status_code == 400
    assert "Stock insuficiente" in manual.json()["detail"]

    batch = client.post(
        "/api/inventory/batch-movements",
        json={
            "direction": "OUT",
            "reason": "DAMAGE",
            "items": [
                {"part_id": part.id, "quantity": 3, "unit_price": 1.0},
                {"part_id": part.id, "quantity": 3, "unit_price": 1.0},
            ],
        },
    )
    assert batch.status_code == 400

    audit = client.post(
        "/api/inventory/audit",
        json={
            "items": [
                {"part_id": part.id, "expected_stock": 5, "actual_stock": -1}
            ]
        },
    )
    assert audit.status_code == 422

    session.expire_all()
    assert session.get(Product, part.id).stock == 5
    assert session.exec(
        select(InventoryTransaction).where(InventoryTransaction.part_id == part.id)
    ).all() == []


def test_manual_batch_can_still_be_anulled(client: TestClient, session: Session):
    part = _part(session, "D1-ANULAR", 10)

    created = client.post(
        "/api/transactions",
        json={
            "type": "OUT",
            "part_code": part.code,
            "part_name": part.name,
            "quantity": 2,
            "unit_price": 1.0,
            "customer_or_supplier": "Cliente",
        },
    )
    assert created.status_code == 200, created.text
    tx = created.json()
    assert tx["batch_no"].startswith("MANUAL-")

    deleted = client.delete(f"/api/transactions/{tx['id']}")
    assert deleted.status_code == 200, deleted.text

    session.expire_all()
    assert session.get(Product, part.id).stock == 10
    reversal = session.exec(
        select(InventoryTransaction)
        .where(InventoryTransaction.part_id == part.id)
        .order_by(InventoryTransaction.id.desc())
    ).first()
    assert reversal.customer_or_supplier.startswith("REVERSAL")
    assert reversal.balance_after == 10
