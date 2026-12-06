"""第一刀税控语义：内部单默认、待开票队列、Mock 补开正单。"""

import pytest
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
        "client_name": "Consumidor final" if client_id is None else "Cliente fiscal QA",
        "client_id": client_id,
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


BUYER_RIF = "J-12345678-9"


def _buyer(session: Session, name: str = "Cliente fiscal QA") -> Client:
    """税控正单必须落到建档客户；测试统一建一个带 RIF 的买家。"""
    buyer = Client(name=name, rif_or_cedula=BUYER_RIF, credit_limit=1000.0, payment_terms=30)
    session.add(buyer)
    session.commit()
    session.refresh(buyer)
    return buyer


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


def test_three_entries_fiscal_boundary(client: TestClient, session: Session):
    """三个入口的税控边界：Detal / Mayor 不开票，Facturación 才开票。"""
    _setup(session)

    detal = client.post("/api/pos/orders", json=_payload())
    assert detal.status_code == 200, detal.text
    detal_data = detal.json()
    assert detal_data["document_kind"] == "INTERNAL_SALE"
    assert detal_data["billing_status"] == "NOT_REQUIRED"

    mayor_body = _payload()
    mayor_body["sale_mode"] = "mayor"
    mayor = client.post("/api/pos/orders", json=mayor_body)
    assert mayor.status_code == 200, mayor.text
    mayor_data = mayor.json()
    assert mayor_data["document_kind"] == "INTERNAL_SALE"
    assert mayor_data["billing_status"] == "NOT_REQUIRED"

    fiscal = client.post(
        "/api/pos/orders",
        json=_payload(
            document_kind="FISCAL_INVOICE",
            client_id=_buyer(session).id,
            client_rif=BUYER_RIF,
        ),
    )
    assert fiscal.status_code == 200, fiscal.text
    fiscal_data = fiscal.json()
    assert fiscal_data["document_kind"] == "FISCAL_INVOICE"
    assert fiscal_data["billing_status"] == "PENDING"

    issued = client.post(
        f"/api/fiscal/orders/{fiscal_data['order_id']}/invoice",
        json={},
    )
    assert issued.status_code == 200, issued.text
    assert issued.json()["document"]["fiscal_invoice_no"].startswith("MOCK-")

    session.expire_all()
    assert session.get(Order, detal_data["order_id"]).billing_status == "NOT_REQUIRED"
    assert session.get(Order, mayor_data["order_id"]).billing_status == "NOT_REQUIRED"
    assert session.get(Order, fiscal_data["order_id"]).billing_status == "INVOICED"

    # Detal / Mayor 不产生任何税控单据；只有 Facturación 的单有。
    for order_id in (detal_data["order_id"], mayor_data["order_id"]):
        rows = session.exec(
            select(FiscalDocument).where(FiscalDocument.order_id == order_id)
        ).all()
        assert rows == []
    assert session.exec(
        select(FiscalDocument).where(FiscalDocument.order_id == fiscal_data["order_id"])
    ).first() is not None


def test_checkout_never_enters_queue_manual_request_then_invoice(
    client: TestClient, session: Session
):
    """口径 v5 §0.2：结账不产生 PENDING；人工打标后才进队列，开票后转 INVOICED_LATER。"""
    part = _setup(session)
    buyer = _buyer(session)
    res = client.post("/api/pos/orders", json=_payload(client_id=buyer.id))
    assert res.status_code == 200, res.text
    order_data = res.json()
    order_id = order_data["order_id"]
    assert order_data["document_kind"] == "INTERNAL_SALE"
    assert order_data["billing_status"] == "NOT_REQUIRED"

    # 旧客户端仍可能传 invoice_requested，但不得再让订单进待开票队列。
    legacy = client.post(
        "/api/pos/orders", json=_payload(invoice_requested=True, client_id=buyer.id)
    )
    assert legacy.status_code == 200, legacy.text
    assert legacy.json()["billing_status"] == "NOT_REQUIRED"

    pending = client.get("/api/fiscal/pending-invoices")
    assert not any(row["order_id"] == order_id for row in pending.json()["items"])

    # 人工标记（前端/后台按钮）才落 PENDING。
    req = client.post(f"/api/fiscal/orders/{order_id}/request")
    assert req.status_code == 200, req.text
    assert req.json()["billing_status"] == "PENDING"

    pending = client.get("/api/fiscal/pending-invoices")
    assert pending.status_code == 200, pending.text
    assert any(row["order_id"] == order_id for row in pending.json()["items"])

    session.expire_all()
    order = session.get(Order, order_id)
    stock_before = session.get(Product, part.id).stock
    tx_before = len(session.exec(select(InventoryTransaction)).all())
    order_count_before = len(session.exec(select(Order)).all())

    issued = client.post(f"/api/fiscal/orders/{order_id}/invoice", json={})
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

    duplicate = client.post(f"/api/fiscal/orders/{order_id}/invoice", json={})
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


def test_fiscal_mode_does_not_block_internal_pos_order(client: TestClient, session: Session):
    """口径 v5：fiscal_mode_enabled 只控制 Facturación 入口，不再拦截 Detal / Mayor。"""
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

    # 税控模式开着、收银员也没有 fiscal:internal_sale（已不再参与判定），仍可开内部单。
    _use_actor(["pos:access", "pos:checkout"])
    # 换成了另一个账号，需要为它单独开班（钱箱按人+终端隔离）
    from tests.shift_helpers import open_cash_shift

    open_cash_shift(client)
    internal = client.post("/api/pos/orders", json=_payload())
    assert internal.status_code == 200, internal.text
    assert internal.json()["document_kind"] == "INTERNAL_SALE"
    assert internal.json()["billing_status"] == "NOT_REQUIRED"

    # Facturación 正单仍按 FISCAL_INVOICE 走。
    fiscal = client.post(
        "/api/pos/orders",
        json=_payload(
            document_kind="FISCAL_INVOICE",
            client_id=_buyer(session).id,
            client_rif=BUYER_RIF,
        ),
    )
    assert fiscal.status_code == 200, fiscal.text
    assert fiscal.json()["document_kind"] == "FISCAL_INVOICE"
    assert fiscal.json()["billing_status"] == "PENDING"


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

    issued = client.post(f"/api/fiscal/orders/{order_data['order_id']}/invoice", json={})
    assert issued.status_code == 200, issued.text
    doc = issued.json()["document"]
    assert doc["client_name"] == "Cliente fiscal"
    assert doc["client_rif"] == "J-12345678-9"


def test_mock_failure_is_retryable_and_keeps_order_pending(client: TestClient, session: Session):
    _setup(session)
    order_id = client.post(
        "/api/pos/orders", json=_payload(client_id=_buyer(session).id)
    ).json()["order_id"]
    # 结账不产生待开票；开票前先人工打标（与 Facturación 前台一致）。
    assert client.post(f"/api/fiscal/orders/{order_id}/request").status_code == 200

    failed = client.post(
        f"/api/fiscal/orders/{order_id}/invoice",
        json={"outcome": "failed", "reason": "fallo de prueba"},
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

    retried = client.post(f"/api/fiscal/documents/{doc['id']}/retry", json={})
    assert retried.status_code == 200, retried.text
    retried_doc = retried.json()["document"]
    assert retried_doc["status"] == "ISSUED"
    assert retried_doc["attempt_count"] == 2
    assert retried_doc["fiscal_invoice_no"].startswith("MOCK-")

    session.expire_all()
    assert session.get(Order, order_id).billing_status == "INVOICED_LATER"


def test_mock_timeout_requires_manual_registration(client: TestClient, session: Session):
    _setup(session)
    order_id = client.post(
        "/api/pos/orders", json=_payload(client_id=_buyer(session).id)
    ).json()["order_id"]
    assert client.post(f"/api/fiscal/orders/{order_id}/request").status_code == 200

    timeout = client.post(
        f"/api/fiscal/orders/{order_id}/invoice",
        json={"outcome": "timeout"},
    )
    assert timeout.status_code == 504, timeout.text
    doc = timeout.json()["detail"]["document"]
    assert doc["status"] == "UNKNOWN"
    assert doc["retryable"] is False

    blocked = client.post(f"/api/fiscal/documents/{doc['id']}/retry", json={})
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


def test_fiscal_order_requires_registered_client(client: TestClient, session: Session):
    """税控正单必须落到建档客户：散客不再允许开票。"""
    _setup(session)
    body = _payload(document_kind="FISCAL_INVOICE", client_rif=BUYER_RIF)
    body["client_name"] = ""

    blocked = client.post("/api/pos/orders", json=body)
    assert blocked.status_code == 400, blocked.text
    assert blocked.json()["detail"]["code"] == "CLIENT_REQUIRED_FOR_FISCAL"

    allowed = client.post(
        "/api/pos/orders",
        json=_payload(
            document_kind="FISCAL_INVOICE",
            client_id=_buyer(session).id,
            client_rif=BUYER_RIF,
        ),
    )
    assert allowed.status_code == 200, allowed.text
    order_id = allowed.json()["order_id"]
    session.expire_all()
    assert session.get(Order, order_id).client_id is not None

    no_flag = client.post(f"/api/fiscal/orders/{order_id}/invoice", json={})
    assert no_flag.status_code == 200, no_flag.text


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

    body = _payload()
    body.update(
        {
            "client_id": buyer.id,
            "client_name": buyer.name,
            "sale_mode": "mayor",
            "payment_splits": {"cashUsd": 4},
            "payment_terms_days": 30,
        }
    )
    created = client.post("/api/pos/orders", json=body)
    assert created.status_code == 200, created.text
    order_id = created.json()["order_id"]
    # 结账不再自动进队列，人工打标后再补开。
    assert client.post(f"/api/fiscal/orders/{order_id}/request").status_code == 200

    blocked = client.post(
        f"/api/fiscal/orders/{order_id}/invoice", json={}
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
        f"/api/fiscal/orders/{order_id}/invoice", json={}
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

    body = _payload()
    body["items"][0]["quantity"] = 2
    body["items"][0]["price"] = 5.0
    body.update(
        {
            "client_id": buyer.id,
            "client_name": buyer.name,
            "sale_mode": "mayor",
            "payment_splits": {"cashUsd": 4},
            "payment_terms_days": 30,
        }
    )
    created = client.post("/api/pos/orders", json=body)
    assert created.status_code == 200, created.text
    order_id = created.json()["order_id"]
    assert client.post(f"/api/fiscal/orders/{order_id}/request").status_code == 200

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
        f"/api/fiscal/orders/{order_id}/invoice", json={}
    )
    assert issued.status_code == 200, issued.text
    rate = float(created.json()["bcv_rate"])
    assert float(issued.json()["document"]["total_bs"]) == round(5.0 * rate, 2)


@pytest.fixture(autouse=True)
def _open_drawer(request):
    """4.12.0 起不再自动开班：这些用例都假定抽屉已开，先点钞开班。"""
    if request.node.get_closest_marker("no_drawer"):
        return
    from tests.shift_helpers import open_cash_shift

    if "concurrent_client" in request.fixturenames:
        open_cash_shift(request.getfixturevalue("concurrent_client"))
    else:
        open_cash_shift(request.getfixturevalue("client"))
