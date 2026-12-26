"""手机回款：老板现金不进钱箱、FIFO 冲单、幂等与超额拒绝。"""

from __future__ import annotations

from sqlmodel import select

from app.models import Client, ClientPaymentRecord, Order


def _seed(session, *, debt=100.0, total=100.0, suffix="A"):
    client = Client(name=f"Mobile Client {suffix}", debt=debt, credit_limit=10000)
    session.add(client)
    session.commit()
    session.refresh(client)
    order = Order(
        order_no=f"M-{suffix}",
        client_name=client.name,
        client_id=client.id,
        operator="test_bot",
        total_usd=total,
        total_bs=total * 900,
        bcv_rate=900.0,
        payment_method="Fiado",
        status="COMPLETED",
        payment_status="UNPAID",
    )
    session.add(order)
    session.commit()
    session.refresh(order)
    return client, order


def test_mobile_cash_payment_applies_without_open_shift(client, session, tmp_path, monkeypatch):
    monkeypatch.setenv("TK_MOBILE_DB_PATH", str(tmp_path / "mobile.db"))
    customer, order = _seed(session)

    resp = client.post(
        "/api/mobile/payments",
        json={
            "client_id": customer.id,
            "amount": 40,
            "currency": "USD",
            "payment_method": "EFECTIVO_USD",
            "reference_no": "CAJA-BOLSILLO",
            "request_id": "mobile-test-cash-0001",
        },
    )
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["status"] == "APPLIED"
    assert body["receipt_no"].startswith("MOV-")

    session.expire_all()
    customer = session.get(Client, customer.id)
    order = session.get(Order, order.id)
    assert customer.debt == 60.0
    assert order.paid_amount_usd == 40.0

    payment = session.exec(
        select(ClientPaymentRecord).where(
            ClientPaymentRecord.request_id == "mobile:mobile-test-cash-0001"
        )
    ).one()
    assert payment.shift_id is None
    assert payment.payment_method == "CASH_OWNER_USD"
    assert payment.operator == "test_bot"

    # 重放同一个 request_id 不得再扣一次。
    again = client.post(
        "/api/mobile/payments",
        json={
            "client_id": customer.id,
            "amount": 40,
            "currency": "USD",
            "payment_method": "EFECTIVO_USD",
            "request_id": "mobile-test-cash-0001",
        },
    )
    assert again.status_code == 200
    assert again.json()["duplicate"] is True
    session.expire_all()
    assert session.get(Client, customer.id).debt == 60.0


def test_mobile_bs_payment_uses_manual_rate(client, session, tmp_path, monkeypatch):
    monkeypatch.setenv("TK_MOBILE_DB_PATH", str(tmp_path / "mobile.db"))
    customer, order = _seed(session, debt=50, total=50, suffix="B")

    resp = client.post(
        "/api/mobile/payments",
        json={
            "client_id": customer.id,
            "amount": 9000,
            "currency": "BS",
            "payment_method": "PAGO_MOVIL",
            "bcv_rate": 900,
            "reference_no": "PM-123",
            "request_id": "mobile-test-bs-0001",
        },
    )
    assert resp.status_code == 200, resp.text
    assert resp.json()["amount_usd"] == 10.0
    session.expire_all()
    assert session.get(Client, customer.id).debt == 40.0


def test_mobile_payment_rejects_over_debt(client, session, tmp_path, monkeypatch):
    monkeypatch.setenv("TK_MOBILE_DB_PATH", str(tmp_path / "mobile.db"))
    customer, _ = _seed(session, debt=20, total=20, suffix="C")

    resp = client.post(
        "/api/mobile/payments",
        json={
            "client_id": customer.id,
            "amount": 25,
            "currency": "USD",
            "payment_method": "EFECTIVO_USD",
            "request_id": "mobile-test-over-0001",
        },
    )
    assert resp.status_code == 400
    session.expire_all()
    assert session.get(Client, customer.id).debt == 20.0


def test_mobile_payment_targets_selected_order_first(client, session, tmp_path, monkeypatch):
    monkeypatch.setenv("TK_MOBILE_DB_PATH", str(tmp_path / "mobile.db"))
    customer = Client(name="Mobile Target", debt=150, credit_limit=10000)
    session.add(customer)
    session.commit()
    session.refresh(customer)
    first = Order(
        order_no="M-T1", client_name=customer.name, client_id=customer.id,
        operator="test_bot", total_usd=50, total_bs=45000, bcv_rate=900,
        payment_method="Fiado", payment_status="UNPAID",
    )
    second = Order(
        order_no="M-T2", client_name=customer.name, client_id=customer.id,
        operator="test_bot", total_usd=100, total_bs=90000, bcv_rate=900,
        payment_method="Fiado", payment_status="UNPAID",
    )
    session.add_all([first, second])
    session.commit()
    session.refresh(first)
    session.refresh(second)

    resp = client.post(
        "/api/mobile/payments",
        json={
            "client_id": customer.id,
            "amount": 70,
            "currency": "USD",
            "payment_method": "ZELLE",
            "target_order_id": second.id,
            "request_id": "mobile-test-target-0001",
        },
    )
    assert resp.status_code == 200, resp.text
    session.expire_all()
    assert session.get(Order, second.id).paid_amount_usd == 70.0
    assert session.get(Order, first.id).paid_amount_usd == 0.0


def test_mobile_cash_ledger_separates_usd_and_bs(client, session, tmp_path, monkeypatch):
    monkeypatch.setenv("TK_MOBILE_DB_PATH", str(tmp_path / "mobile.db"))
    customer, _ = _seed(session, debt=100, total=100, suffix="D")

    for request_id, amount, currency, method, rate in (
        ("mobile-ledger-usd-01", 10, "USD", "EFECTIVO_USD", None),
        ("mobile-ledger-bs-01", 9000, "BS", "EFECTIVO_BS", 900),
    ):
        resp = client.post(
            "/api/mobile/payments",
            json={
                "client_id": customer.id,
                "amount": amount,
                "currency": currency,
                "payment_method": method,
                "bcv_rate": rate,
                "request_id": request_id,
            },
        )
        assert resp.status_code == 200, resp.text

    ledger = client.get("/api/mobile/payments/cash-ledger")
    assert ledger.status_code == 200, ledger.text
    data = ledger.json()
    assert data["usd_total"] == 10.0
    assert data["bs_total"] == 9000.0
    assert len(data["entries"]) == 2


def test_mobile_payment_access_allows_owner_and_manager(client, monkeypatch):
    # 默认测试主账号是 super_admin，可以写。
    resp = client.get("/api/mobile/payments/access")
    assert resp.status_code == 200
    assert resp.json()["can_write"] is True

    from app.routers import mobile_payments

    # 店长账户不再依赖环境变量白名单，直接开放手机回款。
    monkeypatch.delenv("TK_MOBILE_PAYMENT_USERS", raising=False)
    from app.deps import Actor

    assert mobile_payments.can_write_mobile_payment(
        Actor(username="gerente", role="manager", permissions=[])
    ) is True
    assert mobile_payments.can_write_mobile_payment(
        Actor(username="cajero", role="cashier", permissions=[])
    ) is False

    # 环境变量仍可作为额外白名单指定非管理员账号。
    monkeypatch.setenv("TK_MOBILE_PAYMENT_USERS", "elias")
    assert mobile_payments.can_write_mobile_payment(
        Actor(username="elias", role="cashier", permissions=[])
    ) is True


def test_manager_without_granular_permissions_can_use_mobile_collection(client):
    from app.deps import Actor, get_current_actor
    from app.main import app

    app.dependency_overrides[get_current_actor] = lambda: Actor(
        username="gerente",
        role="manager",
        permissions=[],
    )
    access = client.get("/api/mobile/payments/access")
    assert access.status_code == 200, access.text
    assert access.json()["can_write"] is True

    # 手机回款选客户走移动端专用分页接口，店长同样放行。
    clients = client.get("/api/clients/paginated?page=1&page_size=5&status=DEBT")
    assert clients.status_code == 200, clients.text


def test_cloud_inbox_pending_then_store_applies(client, session, tmp_path, monkeypatch):
    """云端只收件，门店同步端点再入账；整个过程不依赖钱箱。"""
    monkeypatch.setenv("TK_MOBILE_DB_PATH", str(tmp_path / "mobile.db"))
    monkeypatch.setenv("TK_MOBILE_SYNC_TOKEN", "test-sync-token")
    customer, order = _seed(session, debt=80, total=80, suffix="E")

    from app.routers import mobile_payments

    from app.main import app
    from app.deps import Actor, get_current_actor

    app.dependency_overrides[get_current_actor] = lambda: Actor(
        username="elias", role="admin", permissions=["*"]
    )

    monkeypatch.setattr(mobile_payments, "IS_MIRROR", True)
    cloud = client.post(
        "/api/mobile/payments",
        json={
            "client_id": customer.id,
            "amount": 30,
            "currency": "USD",
            "payment_method": "EFECTIVO_USD",
            "request_id": "mobile-cloud-0001",
            "created_by": "elias",
        },
    )
    assert cloud.status_code == 200, cloud.text
    assert cloud.json()["status"] == "PENDING"
    session.expire_all()
    assert session.get(Client, customer.id).debt == 80.0

    pending = client.get(
        "/api/mobile/payments/pending",
        headers={"X-Mobile-Sync-Token": "test-sync-token"},
    )
    assert pending.status_code == 200, pending.text
    assert pending.json()["count"] == 1

    monkeypatch.setattr(mobile_payments, "IS_MIRROR", False)
    applied = client.post(
        "/api/mobile/payments/apply",
        headers={"X-Mobile-Sync-Token": "test-sync-token"},
        json={
            "client_id": customer.id,
            "amount": 30,
            "currency": "USD",
            "payment_method": "CASH_OWNER_USD",
            "request_id": "mobile-cloud-0001",
            "created_by": "elias",
        },
    )
    assert applied.status_code == 200, applied.text
    assert applied.json()["status"] == "APPLIED"
    session.expire_all()
    assert session.get(Client, customer.id).debt == 50.0
    payment = session.exec(
        select(ClientPaymentRecord).where(
            ClientPaymentRecord.request_id == "mobile:mobile-cloud-0001"
        )
    ).one()
    assert payment.operator == "elias"
    assert payment.shift_id is None

    monkeypatch.setattr(mobile_payments, "IS_MIRROR", True)
    ack = client.post(
        "/api/mobile/payments/mobile-cloud-0001/ack",
        headers={"X-Mobile-Sync-Token": "test-sync-token"},
        json={"local_payment_id": payment.id, "receipt_no": "MOV-TEST"},
    )
    assert ack.status_code == 200, ack.text
    assert ack.json()["status"] == "APPLIED"
    pending_after = client.get(
        "/api/mobile/payments/pending",
        headers={"X-Mobile-Sync-Token": "test-sync-token"},
    )
    assert pending_after.json()["count"] == 0
    monkeypatch.setattr(mobile_payments, "IS_MIRROR", False)

    # 同一个云端 request_id 再拉一次，不得重复扣款。
    again = client.post(
        "/api/mobile/payments/apply",
        headers={"X-Mobile-Sync-Token": "test-sync-token"},
        json={
            "client_id": customer.id,
            "amount": 30,
            "currency": "USD",
            "payment_method": "CASH_OWNER_USD",
            "request_id": "mobile-cloud-0001",
            "created_by": "elias",
        },
    )
    assert again.status_code == 200
    assert again.json()["duplicate"] is True
    session.expire_all()
    assert session.get(Client, customer.id).debt == 50.0

def test_mobile_payment_rejects_non_finite_rate_and_amount(session):
    import pytest
    from fastapi import HTTPException
    from pydantic import ValidationError
    from app.routers import mobile_payments

    with pytest.raises(ValidationError):
        mobile_payments.MobilePaymentPayload(
            client_id=1, amount=float("inf"), currency="USD", payment_method="EFECTIVO_USD"
        )
    with pytest.raises(ValidationError):
        mobile_payments.MobilePaymentPayload(
            client_id=1, amount=10, currency="BS", payment_method="PAGO_MOVIL", bcv_rate=float("nan")
        )
    payload = mobile_payments.MobilePaymentPayload.model_construct(
        client_id=1, amount=10, currency="BS", payment_method="PAGO_MOVIL", bcv_rate=float("nan")
    )
    with pytest.raises(HTTPException) as exc_info:
        mobile_payments._resolve_rate(payload, "BS", session)
    assert exc_info.value.status_code == 400


def test_mobile_pending_limit_is_bounded(client, monkeypatch):
    from app.routers import mobile_payments

    monkeypatch.setenv("TK_MOBILE_SYNC_TOKEN", "test-sync-token")
    monkeypatch.setattr(mobile_payments, "IS_MIRROR", True)
    resp = client.get(
        "/api/mobile/payments/pending?limit=9999",
        headers={"X-Mobile-Sync-Token": "test-sync-token"},
    )
    assert resp.status_code == 422


def test_mobile_cash_ledger_totals_not_truncated_by_preview_limit(client, session):
    from datetime import datetime, timezone

    customer = Client(name="Ledger Bulk", debt=0, credit_limit=10000)
    session.add(customer)
    session.commit()
    session.refresh(customer)
    now = datetime.now(timezone.utc).replace(tzinfo=None)
    for i in range(105):
        session.add(
            ClientPaymentRecord(
                client_id=customer.id,
                client_name=customer.name,
                amount_usd=1.0,
                original_amount=1.0,
                original_currency="USD",
                payment_method="CASH_OWNER_USD",
                shift_id=None,
                timestamp=now,
                operator="owner",
                request_id=f"mobile:bulk-{i:04d}",
            )
        )
    session.commit()

    ledger = client.get("/api/mobile/payments/cash-ledger?days=90")
    assert ledger.status_code == 200, ledger.text
    data = ledger.json()
    assert data["usd_total"] == 105.0
    assert len(data["entries"]) == 100
