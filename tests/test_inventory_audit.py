"""移动端批次盘点：一次提交、差异汇总与审计日志。"""

from fastapi.testclient import TestClient
from sqlmodel import Session, select

from app.models import AuditLog, InventoryTransaction, Product


def _make_part(session: Session, code: str, stock: int) -> Product:
    part = Product(
        code=code,
        name=f"Producto {code}",
        brand="GENERAL",
        stock=stock,
        price=10.0,
        cost_price=6.0,
    )
    session.add(part)
    session.commit()
    session.refresh(part)
    return part


def test_batch_audit_adjusts_once_and_logs_summary(client: TestClient, session: Session):
    changed = _make_part(session, "AUDIT-CHANGED", 10)
    unchanged = _make_part(session, "AUDIT-SAME", 7)

    res = client.post(
        "/api/inventory/audit",
        json={
            "items": [
                {"part_id": changed.id, "expected_stock": 10, "actual_stock": 8, "reason": "Mercancía dañada"},
                {"part_id": unchanged.id, "expected_stock": 7, "actual_stock": 7, "reason": ""},
            ],
            "reason": "Conteo mensual",
        },
    )
    assert res.status_code == 200, res.text
    payload = res.json()
    assert payload["counted_count"] == 2
    assert payload["changed_count"] == 1
    assert payload["unchanged_count"] == 1
    assert payload["batch_no"].startswith("AUDIT-")

    session.expire_all()
    assert session.get(Product, changed.id).stock == 8
    assert session.get(Product, unchanged.id).stock == 7

    tx = session.exec(
        select(InventoryTransaction).where(InventoryTransaction.part_id == changed.id)
    ).first()
    assert tx is not None
    assert tx.quantity == 2
    assert tx.balance_after == 8
    assert "AUDIT-" in tx.customer_or_supplier

    summary = session.exec(
        select(AuditLog).where(AuditLog.action == "STOCK_AUDIT")
    ).first()
    assert summary is not None
    assert "2 contados" in summary.details
    assert "1 ajustados" in summary.details
    assert "Conteo mensual" in summary.details


def test_batch_audit_without_difference_still_records_count(
    client: TestClient, session: Session
):
    part = _make_part(session, "AUDIT-OK", 4)

    res = client.post(
        "/api/inventory/audit",
        json={
            "items": [{"part_id": part.id, "expected_stock": 4, "actual_stock": 4, "reason": ""}],
            "reason": "Sin diferencias",
        },
    )
    assert res.status_code == 200, res.text
    assert res.json()["changed_count"] == 0
    assert res.json()["unchanged_count"] == 1

    summary = session.exec(
        select(AuditLog).where(AuditLog.action == "STOCK_AUDIT")
    ).first()
    assert summary is not None
    assert "0 ajustados" in summary.details


def test_batch_audit_rejects_duplicate_and_empty(client: TestClient, session: Session):
    part = _make_part(session, "AUDIT-DUP", 3)

    empty = client.post("/api/inventory/audit", json={"items": []})
    assert empty.status_code == 400

    duplicate = client.post(
        "/api/inventory/audit",
        json={
            "items": [
                {"part_id": part.id, "expected_stock": 3, "actual_stock": 2},
                {"part_id": part.id, "expected_stock": 3, "actual_stock": 1},
            ],
            "reason": "Duplicado",
        },
    )
    assert duplicate.status_code == 400
    session.expire_all()
    assert session.get(Product, part.id).stock == 3


def test_batch_audit_is_idempotent_with_request_id(client: TestClient, session: Session):
    part = _make_part(session, "AUDIT-IDEMPOTENT", 10)
    body = {
        "items": [{"part_id": part.id, "expected_stock": 10, "actual_stock": 8, "reason": "Conteo"}],
        "reason": "Conteo mensual",
        "request_id": "audit-req-001",
    }
    first = client.post("/api/inventory/audit", json=body)
    second = client.post("/api/inventory/audit", json=body)
    assert first.status_code == 200, first.text
    assert second.status_code == 200, second.text
    assert first.json()["batch_no"] == second.json()["batch_no"]

    session.expire_all()
    assert session.get(Product, part.id).stock == 8
    txs = session.exec(
        select(InventoryTransaction).where(
            InventoryTransaction.batch_no == first.json()["batch_no"]
        )
    ).all()
    assert len(txs) == 1


def test_batch_audit_rejects_same_request_id_with_different_payload(client: TestClient, session: Session):
    part = _make_part(session, "AUDIT-CONFLICT", 10)
    base = {"items": [{"part_id": part.id, "expected_stock": 10, "actual_stock": 8}], "reason": "Conteo"}
    assert client.post("/api/inventory/audit", json={**base, "request_id": "audit-req-002"}).status_code == 200
    res = client.post(
        "/api/inventory/audit",
        json={**base, "items": [{"part_id": part.id, "expected_stock": 10, "actual_stock": 9}], "request_id": "audit-req-002"},
    )
    assert res.status_code == 409


def test_batch_audit_rejects_stock_changed_since_count(client: TestClient, session: Session):
    part = _make_part(session, "AUDIT-STALE", 10)
    part.stock = 11
    session.add(part)
    session.commit()

    res = client.post(
        "/api/inventory/audit",
        json={
            "items": [{"part_id": part.id, "expected_stock": 10, "actual_stock": 9}],
            "reason": "Conteo con venta concurrente",
        },
    )
    assert res.status_code == 409, res.text
    detail = res.json()["detail"]
    assert detail["code"] == "AUDIT_STOCK_CONFLICT"
    assert detail["conflicts"][0]["current_stock"] == 11
    assert detail["conflicts"][0]["expected_stock"] == 10

    session.expire_all()
    assert session.get(Product, part.id).stock == 11
    assert session.exec(
        select(InventoryTransaction).where(InventoryTransaction.part_id == part.id)
    ).first() is None


def test_batch_audit_requires_expected_stock(client: TestClient, session: Session):
    part = _make_part(session, "AUDIT-NO-BASELINE", 5)
    res = client.post(
        "/api/inventory/audit",
        json={"items": [{"part_id": part.id, "actual_stock": 4}]},
    )
    assert res.status_code == 422
