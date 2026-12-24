"""移动端盘点记录接口：批次摘要、调整流水关联与权限。"""
import json

from app.models import Product, StaffUser
from app.security import hash_password


def _staff(session, username, perms, role="staff"):
    staff = StaffUser(
        username=username,
        password_hash=hash_password("StaffPass123"),
        role=role,
        permissions_json=json.dumps(perms),
    )
    session.add(staff)
    session.commit()
    session.refresh(staff)
    return staff


def _login(client, username):
    r = client.post("/api/auth/login", json={"username": username, "password": "StaffPass123"})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


def test_inventory_audits_returns_parsed_batches_and_lines(real_auth_client, session):
    _staff(session, "auditor_mobile", ["parts:stock_adjust", "parts:view"])
    part = Product(code="AUD-1", name="Filtro", brand="GENERAL", stock=10, price=10.0, cost_price=5.0, tax_rate=0.0)
    session.add(part)
    session.commit()
    session.refresh(part)
    headers = _login(real_auth_client, "auditor_mobile")

    r = real_auth_client.post(
        "/api/inventory/audit",
        headers=headers,
        json={
            "items": [{"part_id": part.id, "expected_stock": 10, "actual_stock": 7, "reason": "Conteo físico"}],
            "note": "Revisión matutina",
            "request_id": "audit-mobile-test-1",
        },
    )
    assert r.status_code == 200, r.text
    batch_no = r.json()["batch_no"]

    # 0 差异盘点也要出现在记录里
    r = real_auth_client.post(
        "/api/inventory/audit",
        headers=headers,
        json={
            "items": [{"part_id": part.id, "expected_stock": 7, "actual_stock": 7, "reason": ""}],
            "request_id": "audit-mobile-test-2",
        },
    )
    assert r.status_code == 200, r.text

    res = real_auth_client.get("/api/inventory/audits", headers=headers)
    assert res.status_code == 200, res.text
    body = res.json()
    assert body["total"] == 2
    unchanged, changed = body["items"]
    assert unchanged["changed_count"] == 0
    assert unchanged["unchanged_count"] == 1
    assert unchanged["items"] == []

    assert changed["batch_no"] == batch_no
    assert changed["username"] == "auditor_mobile"
    assert changed["counted_count"] == 1
    assert changed["changed_count"] == 1
    assert changed["unchanged_count"] == 0
    assert changed["reason"] == "No especificado"  # batch reason defaults; line reason lives on the movement
    assert changed["notes"] == "Revisión matutina"
    assert len(changed["items"]) == 1
    line = changed["items"][0]
    assert line["code"] == "AUD-1"
    assert line["type"] == "OUT"
    assert float(line["quantity"]) == 3.0
    assert float(line["balance_after"]) == 7.0
    assert line["reason"] == "Conteo físico"

    # 日期过滤：今天能查到，未来日期查不到
    from datetime import date, timedelta
    today = date.today().isoformat()
    tomorrow = (date.today() + timedelta(days=1)).isoformat()
    assert real_auth_client.get(f"/api/inventory/audits?start_date={today}&end_date={today}", headers=headers).json()["total"] == 2
    assert real_auth_client.get(f"/api/inventory/audits?start_date={tomorrow}", headers=headers).json()["total"] == 0
    assert real_auth_client.get("/api/inventory/audits?start_date=bad", headers=headers).status_code == 400


def test_inventory_audits_requires_history_or_adjust_permission(real_auth_client, session):
    _staff(session, "viewer_mobile", ["parts:view"])
    headers = _login(real_auth_client, "viewer_mobile")
    res = real_auth_client.get("/api/inventory/audits", headers=headers)
    assert res.status_code == 403
