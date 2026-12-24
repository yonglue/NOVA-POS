"""盘点页修复（审计 4.12）的可证伪测试：0 差异可提交、差异必须给理由、理由来源。"""
from sqlmodel import Session, select

from app.models import InventoryTransaction, Product


def _mk_part(session, code, stock=7, price=10.0, cost=5.0):
    p = Product(code=code, name=code, brand="GENERAL", stock=stock,
                price=price, cost_price=cost, tax_rate=0.0)
    session.add(p)
    session.commit()
    session.refresh(p)
    return p


def test_audit_zero_diff_submission_accepted(client, session):
    p = _mk_part(session, "AUD-0DIFF", stock=7)
    r = client.post("/api/inventory/audit", json={
        "items": [{"part_id": p.id, "expected_stock": 7, "actual_stock": 7, "reason": ""}],
        "reason": "",
    })
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["unchanged_count"] == 1
    assert body["changed_count"] == 0
    session.expire_all()
    assert session.get(Product, p.id).stock == 7
    assert not session.exec(select(InventoryTransaction).where(
        InventoryTransaction.part_id == p.id)).all()


def test_audit_difference_requires_reason(client, session):
    p = _mk_part(session, "AUD-REQ", stock=10)
    r = client.post("/api/inventory/audit", json={
        "items": [{"part_id": p.id, "expected_stock": 10, "actual_stock": 8, "reason": ""}],
        "reason": "",
    })
    assert r.status_code == 400
    assert "AUDIT_REASON_REQUIRED" in r.text
    session.expire_all()
    assert session.get(Product, p.id).stock == 10  # 未落账
    assert not session.exec(select(InventoryTransaction).where(
        InventoryTransaction.part_id == p.id)).all()


def test_audit_batch_reason_satisfies_requirement(client, session):
    p = _mk_part(session, "AUD-BATCH", stock=10)
    r = client.post("/api/inventory/audit", json={
        "items": [{"part_id": p.id, "expected_stock": 10, "actual_stock": 8, "reason": ""}],
        "reason": "Conteo mensual",
    })
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["changed_count"] == 1
    session.expire_all()
    assert session.get(Product, p.id).stock == 8
    tx = session.exec(select(InventoryTransaction).where(
        InventoryTransaction.part_id == p.id)).one()
    assert tx.reason == "Conteo mensual"
    assert tx.batch_no and tx.batch_no.startswith("AUDIT-")


def test_audit_item_reason_wins_over_batch(client, session):
    p = _mk_part(session, "AUD-ITEM", stock=10)
    r = client.post("/api/inventory/audit", json={
        "items": [{"part_id": p.id, "expected_stock": 10, "actual_stock": 9, "reason": "Dañado"}],
        "reason": "Conteo mensual",
    })
    assert r.status_code == 200, r.text
    session.expire_all()
    tx = session.exec(select(InventoryTransaction).where(
        InventoryTransaction.part_id == p.id)).one()
    assert tx.reason == "Dañado"
