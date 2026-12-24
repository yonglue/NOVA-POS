"""商品保存时零售价低于成本：允许保存，但必须留专项审计。"""
from fastapi.testclient import TestClient
from sqlmodel import Session, select

from app.models import AuditLog


def _payload(**overrides):
    body = {
        "code": "LOW-MARGIN-1",
        "name": "Producto margen bajo",
        "brand": "GENERAL",
        "category": "General",
        "stock": 0,
        "price": "5.00",
        "cost_price": "10.00",
        "tax_rate": "0.16",
    }
    body.update(overrides)
    return body


def _low_margin_logs(session: Session):
    session.expire_all()
    return session.exec(
        select(AuditLog).where(AuditLog.action == "LOW_MARGIN_PRICE")
    ).all()


def test_create_low_margin_part_writes_audit(client: TestClient, session: Session):
    response = client.post("/api/parts/json", json=_payload())

    assert response.status_code == 200, response.text
    logs = _low_margin_logs(session)
    assert logs
    assert "LOW-MARGIN-1" in logs[-1].details
    assert "margen" in logs[-1].details.lower()


def test_update_low_margin_part_writes_audit(client: TestClient, session: Session):
    created = client.post(
        "/api/parts/json",
        json=_payload(code="LOW-MARGIN-2", price="20.00", cost_price="10.00"),
    )
    assert created.status_code == 200, created.text

    response = client.put(
        f"/api/parts/{created.json()['id']}/json",
        json=_payload(code="LOW-MARGIN-2", price="5.00", cost_price="10.00"),
    )

    assert response.status_code == 200, response.text
    logs = _low_margin_logs(session)
    assert any("LOW-MARGIN-2" in log.details for log in logs)
