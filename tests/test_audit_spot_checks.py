"""审计随机抽查：随机样本、结果留痕、快照与权限口径。"""

import json
from sqlmodel import select

from app.models import AuditLog, AuditSpotCheck, Order, Product


def test_spot_check_shift_flow(client, session):
    r = client.post(
        "/api/pos/shifts/open",
        json={"opening_float_usd": "10"},
        headers={"X-Terminal-Id": "CAJA-A"},
    )
    assert r.status_code == 200, r.text
    shift_id = r.json()["shift"]["id"]

    sample = client.get(
        "/api/audit/spot-checks/sample",
        params={"target_type": "SHIFT", "count": 5, "days": 30},
    )
    assert sample.status_code == 200, sample.text
    body = sample.json()
    assert body["target_type"] == "SHIFT"
    assert body["count"] == 1
    item = body["items"][0]
    assert item["id"] == shift_id
    assert item["order_no"] == f"T-{shift_id}"
    assert "OPEN" in item["flags"]

    # 发现问题但不写说明：拒绝
    bad = client.post(
        "/api/audit/spot-checks",
        json={"target_type": "SHIFT", "target_id": shift_id, "result": "ISSUE"},
    )
    assert bad.status_code == 400, bad.text

    ok = client.post(
        "/api/audit/spot-checks",
        json={
            "target_type": "SHIFT",
            "target_id": shift_id,
            "result": "ISSUE",
            "notes": "Falta firma de autorización",
        },
    )
    assert ok.status_code == 200, ok.text
    check = ok.json()
    assert check["target_no"] == f"T-{shift_id}"
    assert check["created_by"] == "test_bot"
    assert check["result"] == "ISSUE"

    session.expire_all()
    row = session.get(AuditSpotCheck, check["id"])
    snap = json.loads(row.snapshot_json)
    assert snap["target_type"] == "SHIFT" and snap["id"] == shift_id
    assert "OPEN" in snap["flags"]

    listed = client.get("/api/audit/spot-checks").json()
    assert listed["total"] == 1
    assert listed["items"][0]["id"] == check["id"]

    logs = session.exec(
        select(AuditLog).where(AuditLog.action == "AUDIT_SPOT_CHECK")
    ).all()
    assert len(logs) == 1
    assert "Falta firma de autorización" in logs[0].details


def test_spot_check_order_sample_and_missing_target(client, session):
    product = Product(
        code="TEST-SPOT-001",
        name="Producto spot",
        brand="GENERAL",
        stock=10,
        price=10.0,
        cost_price=1.0,
        tax_rate=0.0,
    )
    session.add(product)
    session.commit()
    client.post(
        "/api/pos/shifts/open",
        json={"opening_float_usd": "10"},
        headers={"X-Terminal-Id": "CAJA-A"},
    )
    order = client.post(
        "/api/pos/orders",
        json={
            "client_name": "Cliente General",
            "payment_method": "Efectivo_USD",
            "sale_mode": "detal",
            "payment_splits": {"cashUsd": 10},
            "items": [
                {
                    "code": "TEST-SPOT-001",
                    "name": "Producto spot",
                    "brand": "GENERAL",
                    "quantity": 1,
                    "price": 10.0,
                }
            ],
        },
    )
    assert order.status_code == 200, order.text
    session.expire_all()
    order_row = session.exec(select(Order)).one()
    order_id = order_row.id
    order_no = order_row.order_no

    sample = client.get(
        "/api/audit/spot-checks/sample",
        params={"target_type": "ORDER", "count": 5, "days": 30},
    )
    assert sample.status_code == 200, sample.text
    items = sample.json()["items"]
    assert len(items) == 1
    assert items[0]["id"] == order_id
    assert items[0]["order_no"] == order_no
    assert items[0]["target_type"] == "ORDER"

    saved = client.post(
        "/api/audit/spot-checks",
        json={"target_type": "ORDER", "target_id": order_id, "result": "OK"},
    )
    assert saved.status_code == 200, saved.text
    assert saved.json()["notes"] == ""

    missing = client.post(
        "/api/audit/spot-checks",
        json={"target_type": "ORDER", "target_id": 999999, "result": "OK"},
    )
    assert missing.status_code == 404
