"""第一刀税控语义：内部单默认、待开票队列、Mock 补开正单。"""

from fastapi.testclient import TestClient
from sqlmodel import Session, select

from app.fiscal.models import FiscalDocument
from app.deps import Actor, get_current_actor
from app.models import Client, InventoryTransaction, Order, OrderItem, Product


def _setup(session: Session) -> Product:
    part = Product(
        oem="FISCAL-TEST-1",
        name="Producto fiscal test",
        brand="GENERAL",
        stock=10,
        price=10.0,
        cost_price=5.0,
        tax_rate=0.0,
    )
    session.add(part)
    session.commit()
    session.refresh(part)
    return part


def _use_actor(permissions, role="cashier"):
    from app.main import app

    app.dependency_overrides[get_current_actor] = lambda: Actor(
        username="qa_cashier", role=role, permissions=permissions
    )


def _payload(
    *,
    invoice_requested: bool = False,
    document_kind: str = "INTERNAL_SALE",
    client_id: int | None = None,
    client_rif: str | None = None,
):
    return {
        "client_name": "Consumidor final",
        "client_id": client_id,
        "consumidor_final": document_kind == "FISCAL_INVOICE",
        "document_kind": document_kind,
        "client_rif": client_rif,
        "payment_method": "Cash_USD",
        "sale_mode": "detal",
        "payment_splits": {"cashUsd": 10},
        "igtf_amount": 0,
        "invoice_requested": invoice_requested,
        "items": [
            {
                "oem": "FISCAL-TEST-1",
                "name": "Producto fiscal test",
                "brand": "GENERAL",
                "quantity": 1,
                "price": 10.0,
                "unit_code": "base",
            }
        ],
    }


def test_internal_sale_defaults_to_not_required(client: TestClient, session: Session):
    _setup(session)
    res = client.post("/api/pos/orders", json=_payload())
    assert res.status_code == 200, res.text
    data = res.json()
    assert data["document_kind"] == "INTERNAL_SALE"
    assert data["billing_status"] == "NOT_REQUIRED"

    session.expire_all()
    order = session.get(Order, data["order_id"])
    assert order.document_kind == "INTERNAL_SALE"
    assert order.billing_status == "NOT_REQUIRED"


def test_invoice_requested_enters_queue_and_mock_invoice_closes_it(
    client: TestClient, session: Session
):
    part = _setup(session)
    res = client.post("/api/pos/orders", json=_payload(invoice_requested=True))
    assert res.status_code == 200, res.text
    order_data = res.json()
    order_id = order_data["order_id"]
    assert order_data["document_kind"] == "INTERNAL_SALE"
    assert order_data["billing_status"] == "PENDING"

    pending = client.get("/api/fiscal/pending-invoices")
    assert pending.status_code == 200, pending.text
    assert any(row["order_id"] == order_id for row in pending.json()["items"])

    session.expire_all()
    order = session.get(Order, order_id)
    stock_before = session.get(Product, part.id).stock
    tx_before = len(session.exec(select(InventoryTransaction)).all())
    order_count_before = len(session.exec(select(Order)).all())

    issued = client.post(f"/api/fiscal/orders/{order_id}/invoice", json={"consumidor_final": True})
    assert issued.status_code == 200, issued.text
    doc = issued.json()["document"]
    assert doc["mock"] is True
    assert doc["fiscal_invoice_no"].startswith("MOCK-")
    assert doc["total_bs"] == order_data["total_bs"]

    session.expire_all()
    order = session.get(Order, order_id)
    assert order.document_kind == "INTERNAL_SALE"
    assert order.billing_status == "INVOICED_LATER"
    assert session.get(Product, part.id).stock == stock_before
    assert len(session.exec(select(InventoryTransaction)).all()) == tx_before
    assert len(session.exec(select(Order)).all()) == order_count_before

    pending = client.get("/api/fiscal/pending-invoices")
    assert not any(row["order_id"] == order_id for row in pending.json()["items"])

    duplicate = client.post(f"/api/fiscal/orders/{order_id}/invoice", json={"consumidor_final": True})
    assert duplicate.status_code == 409, duplicate.text
    assert duplicate.json()["detail"]["code"] == "ORDER_ALREADY_INVOICED"


def test_request_invoice_endpoint_marks_pending(client: TestClient, session: Session):
    _setup(session)
    res = client.post("/api/pos/orders", json=_payload())
    order_id = res.json()["order_id"]

    req = client.post(f"/api/fiscal/orders/{order_id}/request")
    assert req.status_code == 200, req.text
    assert req.json()["billing_status"] == "PENDING"

    session.expire_all()
    assert session.get(Order, order_id).billing_status == "PENDING"


def test_fiscal_mode_setting_round_trip(client: TestClient):
    res = client.post(
        "/api/settings",
        json={
            "company_name": "TOS ERP",
            "rif": "J-00000000-0",
            "address": "Valencia",
            "phone": "+58",
            "fiscal_mode_enabled": True,
        },
    )
    assert res.status_code == 200, res.text
    current = client.get("/api/settings")
    assert current.status_code == 200
    assert current.json()["fiscal_mode_enabled"] is True


def test_fiscal_mode_toggle_requires_fiscal_manage(client: TestClient):
    _use_actor(["settings:manage"], role="manager")
    denied = client.post(
        "/api/settings",
        json={
            "company_name": "TOS ERP",
            "rif": "J-00000000-0",
            "address": "Valencia",
            "phone": "+58",
            "fiscal_mode_enabled": True,
        },
    )
    assert denied.status_code == 403, denied.text

    _use_actor(["settings:manage", "fiscal:manage"], role="manager")
    allowed = client.post(
        "/api/settings",
        json={
            "company_name": "TOS ERP",
            "rif": "J-00000000-0",
            "address": "Valencia",
            "phone": "+58",
            "fiscal_mode_enabled": True,
        },
    )
    assert allowed.status_code == 200, allowed.text


def test_fiscal_mode_rejects_internal_pos_order(client: TestClient, session: Session):
    _setup(session)
    enabled = client.post(
        "/api/settings",
        json={
            "company_name": "TOS ERP",
            "rif": "J-00000000-0",
            "address": "Valencia",
            "phone": "+58",
            "fiscal_mode_enabled": True,
        },
    )
    assert enabled.status_code == 200, enabled.text

    # 收银员没有 fiscal:internal_sale，不能靠 document_kind 绕过税控。
    _use_actor(["pos:access", "pos:checkout"])
    rejected = client.post("/api/pos/orders", json=_payload())
    assert rejected.status_code == 400, rejected.text
    assert "Modo fiscal activo" in rejected.text

    allowed = client.post(
        "/api/pos/orders",
        json=_payload(document_kind="FISCAL_INVOICE", client_rif="J-12345678-9"),
    )
    assert allowed.status_code == 200, allowed.text
    assert allowed.json()["document_kind"] == "FISCAL_INVOICE"

    # 店长保留显式例外：可以走内部销售单，但仍必须拥有专用权限。
    _use_actor(
        ["pos:access", "pos:checkout", "fiscal:internal_sale"],
        role="manager",
    )
    internal = client.post("/api/pos/orders", json=_payload())
    assert internal.status_code == 200, internal.text
    assert internal.json()["document_kind"] == "INTERNAL_SALE"


def test_fiscal_invoice_requires_and_snapshots_client_rif(client: TestClient, session: Session):
    _setup(session)
    fiscal_client = Client(name="Cliente fiscal", rif_or_cedula="")
    session.add(fiscal_client)
    session.commit()
    session.refresh(fiscal_client)

    rejected = client.post(
        "/api/pos/orders",
        json=_payload(document_kind="FISCAL_INVOICE", client_id=fiscal_client.id),
    )
    assert rejected.status_code == 400
    assert "RIF" in rejected.json()["detail"]

    fiscal_client.rif_or_cedula = "J-12345678-9"
    session.add(fiscal_client)
    session.commit()

    created = client.post(
        "/api/pos/orders",
        json=_payload(document_kind="FISCAL_INVOICE", client_id=fiscal_client.id),
    )
    assert created.status_code == 200, created.text
    order_data = created.json()
    assert order_data["client_rif"] == "J-12345678-9"
    assert order_data["billing_status"] == "PENDING"

    issued = client.post(f"/api/fiscal/orders/{order_data['order_id']}/invoice", json={"consumidor_final": True})
    assert issued.status_code == 200, issued.text
    doc = issued.json()["document"]
    assert doc["client_name"] == "Cliente fiscal"
    assert doc["client_rif"] == "J-12345678-9"


def test_mock_failure_is_retryable_and_keeps_order_pending(client: TestClient, session: Session):
    _setup(session)
    order_id = client.post("/api/pos/orders", json=_payload(invoice_requested=True)).json()["order_id"]

    failed = client.post(
        f"/api/fiscal/orders/{order_id}/invoice",
        json={"outcome": "failed", "reason": "fallo de prueba", "consumidor_final": True},
    )
    assert failed.status_code == 502, failed.text
    detail = failed.json()["detail"]
    assert detail["code"] == "FISCAL_DRIVER_FAILED"
    doc = detail["document"]
    assert doc["status"] == "FAILED"
    assert doc["retryable"] is True
    assert doc["fiscal_invoice_no"] is None

    session.expire_all()
    assert session.get(Order, order_id).billing_status == "PENDING"

    retried = client.post(f"/api/fiscal/documents/{doc['id']}/retry", json={"consumidor_final": True})
    assert retried.status_code == 200, retried.text
    retried_doc = retried.json()["document"]
    assert retried_doc["status"] == "ISSUED"
    assert retried_doc["attempt_count"] == 2
    assert retried_doc["fiscal_invoice_no"].startswith("MOCK-")

    session.expire_all()
    assert session.get(Order, order_id).billing_status == "INVOICED_LATER"


def test_mock_timeout_requires_manual_registration(client: TestClient, session: Session):
    _setup(session)
    order_id = client.post("/api/pos/orders", json=_payload(invoice_requested=True)).json()["order_id"]

    timeout = client.post(
        f"/api/fiscal/orders/{order_id}/invoice",
        json={"outcome": "timeout", "consumidor_final": True},
    )
    assert timeout.status_code == 504, timeout.text
    doc = timeout.json()["detail"]["document"]
    assert doc["status"] == "UNKNOWN"
    assert doc["retryable"] is False

    blocked = client.post(f"/api/fiscal/documents/{doc['id']}/retry", json={"consumidor_final": True})
    assert blocked.status_code == 409
    assert blocked.json()["detail"]["code"] == "FISCAL_UNKNOWN_RECONCILIATION"

    manual = client.post(
        f"/api/fiscal/documents/{doc['id']}/manual",
        json={
            "invoice_no": "F-00001234",
            "control_no": "C-00009999",
            "issued_at": "2026-11-28T10:00:00-04:00",
            "reason": "verificado en máquina",
        },
    )
    assert manual.status_code == 200, manual.text
    manual_doc = manual.json()["document"]
    assert manual_doc["status"] == "MANUAL_ENTERED"
    assert manual_doc["fiscal_invoice_no"] == "F-00001234"
    assert manual_doc["fiscal_control_no"] == "C-00009999"

    session.expire_all()
    order = session.get(Order, order_id)
    assert order.billing_status == "INVOICED_LATER"
    stored = session.get(FiscalDocument, doc["id"])
    assert stored.manual_entered_by == "test_bot"


def test_fiscal_order_requires_client_or_walkin_flag(client: TestClient, session: Session):
    """税控正单不能靠默认值开出无主发票：要么有客户，要么显式声明散客。"""
    _setup(session)
    body = _payload(document_kind="FISCAL_INVOICE", client_rif="J-12345678-9")
    body["client_name"] = ""
    body["consumidor_final"] = False

    blocked = client.post("/api/pos/orders", json=body)
    assert blocked.status_code == 400, blocked.text
    assert blocked.json()["detail"]["code"] == "CLIENT_REQUIRED_FOR_FISCAL"

    body["consumidor_final"] = True
    allowed = client.post("/api/pos/orders", json=body)
    assert allowed.status_code == 200, allowed.text
    order_id = allowed.json()["order_id"]
    session.expire_all()
    assert session.get(Order, order_id).client_name == "Consumidor final"


    no_flag = client.post(f"/api/fiscal/orders/{order_id}/invoice", json={})
    assert no_flag.status_code == 400, no_flag.text
    assert no_flag.json()["detail"]["code"] == "CLIENT_REQUIRED_FOR_FISCAL"

    flagged = client.post(
        f"/api/fiscal/orders/{order_id}/invoice", json={"consumidor_final": True}
    )
    assert flagged.status_code == 200, flagged.text


def test_credit_sale_cannot_be_invoiced(client: TestClient, session: Session):
    """业务口径 A：税控模式下赊销不许开正单，必须收齐后才可补开。

    挂账单先进内部单/待开票队列；余额未清时开票被 409 拦截，
    客户还清后 paid_amount_usd 由核销更新，此时补开成功。
    """
    _setup(session)
    buyer = Client(
        name="Cliente credito",
        rif_or_cedula="J-12345678-9",
        credit_limit=1000.0,
        payment_terms=30,
    )
    session.add(buyer)
    session.commit()
    session.refresh(buyer)

    body = _payload(invoice_requested=True)
    body.update(
        {
            "client_id": buyer.id,
            "client_name": buyer.name,
            "consumidor_final": False,
            "sale_mode": "mayor",
            "payment_splits": {"cashUsd": 4},
            "payment_terms_days": 30,
        }
    )
    created = client.post("/api/pos/orders", json=body)
    assert created.status_code == 200, created.text
    order_id = created.json()["order_id"]

    blocked = client.post(
        f"/api/fiscal/orders/{order_id}/invoice", json={"consumidor_final": False}
    )
    assert blocked.status_code == 409, blocked.text
    assert blocked.json()["detail"]["code"] == "FISCAL_CREDIT_NOT_ALLOWED"

    session.expire_all()
    assert session.get(Order, order_id).billing_status == "PENDING"

    repaid = client.post(
        "/api/clients/repay",
        json={
            "client_id": buyer.id,
            "client_name": buyer.name,
            "amount_paid": 6,
            "currency": "USD",
            "payment_method": "Cash_USD",
        },
    )
    assert repaid.status_code == 200, repaid.text

    issued = client.post(
        f"/api/fiscal/orders/{order_id}/invoice", json={"consumidor_final": False}
    )
    assert issued.status_code == 200, issued.text
    assert issued.json()["document"]["fiscal_invoice_no"].startswith("MOCK-")


def test_partial_refund_shrinks_invoice_totals(client: TestClient, session: Session):
    """部分退款后补开：发票只能开剩下的货，不能按原单全开。

    挂账 2 件 × $5、先收 $4 → 退 1 件（$5，优先冲欠款，欠款剩 $1）→ 再还 $1。
    净应收 $5、净实收 $5，应放行且发票总额为 5 美元折 Bs。
    """
    from app.services import pos_checkout

    part = _setup(session)
    # 目录价改成 5，避免 2 件 × $5 被当成手工改价要审批。
    part.price = 5.0
    part.cost_price = 2.0
    session.add(part)
    session.commit()
    buyer = Client(
        name="Cliente refund",
        rif_or_cedula="J-87654321-0",
        credit_limit=1000.0,
        payment_terms=30,
    )
    session.add(buyer)
    session.commit()
    session.refresh(buyer)

    body = _payload(invoice_requested=True)
    body["items"][0]["quantity"] = 2
    body["items"][0]["price"] = 5.0
    body.update(
        {
            "client_id": buyer.id,
            "client_name": buyer.name,
            "consumidor_final": False,
            "sale_mode": "mayor",
            "payment_splits": {"cashUsd": 4},
            "payment_terms_days": 30,
        }
    )
    created = client.post("/api/pos/orders", json=body)
    assert created.status_code == 200, created.text
    order_id = created.json()["order_id"]

    session.expire_all()
    order = session.get(Order, order_id)
    item = session.exec(select(OrderItem).where(OrderItem.order_id == order_id)).first()
    pos_checkout.process_refund_transactions(
        session, order, created_by="qa", refund_items=[(item.id, 1)], refund_method="Cash_USD"
    )
    session.commit()

    repaid = client.post(
        "/api/clients/repay",
        json={
            "client_id": buyer.id,
            "client_name": buyer.name,
            "amount_paid": 1,
            "currency": "USD",
            "payment_method": "Cash_USD",
        },
    )
    assert repaid.status_code == 200, repaid.text

    issued = client.post(
        f"/api/fiscal/orders/{order_id}/invoice", json={"consumidor_final": False}
    )
    assert issued.status_code == 200, issued.text
    rate = float(created.json()["bcv_rate"])
    assert float(issued.json()["document"]["total_bs"]) == round(5.0 * rate, 2)
