"""全额红字票（Nota de crédito）的 API 与服务层回归。"""

from datetime import datetime

from fastapi.testclient import TestClient
from sqlmodel import Session, select

from app.deps import Actor, get_current_actor
from app.fiscal.drivers.base import FiscalResult
from app.fiscal.models import FiscalDocument
from app.models import Client, Product

BUYER_RIF = "J-12345678-9"


def _setup(session: Session) -> Product:
    part = Product(
        code="CREDIT-NOTE-1",
        name="Producto para nota de crédito",
        brand="GENERAL",
        stock=20,
        price=10.0,
        cost_price=5.0,
        tax_rate=0.0,
    )
    session.add(part)
    session.commit()
    session.refresh(part)
    return part


def _buyer(session: Session) -> Client:
    buyer = Client(
        name="Cliente nota de crédito",
        rif_or_cedula=BUYER_RIF,
        credit_limit=1000.0,
        payment_terms=30,
    )
    session.add(buyer)
    session.commit()
    session.refresh(buyer)
    return buyer


def _order_payload(client_id: int) -> dict:
    return {
        "client_name": "Cliente nota de crédito",
        "client_id": client_id,
        "document_kind": "FISCAL_INVOICE",
        "client_rif": BUYER_RIF,
        "payment_method": "Cash_USD",
        "sale_mode": "detal",
        "payment_splits": {"cashUsd": 10},
        "igtf_amount": 0,
        "items": [
            {
                "code": "CREDIT-NOTE-1",
                "name": "Producto para nota de crédito",
                "brand": "GENERAL",
                "quantity": 1,
                "price": 10.0,
                "unit_code": "base",
            }
        ],
    }


def _use_actor(permissions, role="manager"):
    from app.main import app

    app.dependency_overrides[get_current_actor] = lambda: Actor(
        username="qa_manager", role=role, permissions=permissions
    )


def _issue_mock_invoice(client: TestClient, session: Session) -> dict:
    from tests.shift_helpers import open_cash_shift

    open_cash_shift(client)
    buyer = _buyer(session)
    order = client.post("/api/pos/orders", json=_order_payload(buyer.id))
    assert order.status_code == 200, order.text
    order_id = order.json()["order_id"]
    issued = client.post(f"/api/fiscal/orders/{order_id}/invoice", json={})
    assert issued.status_code == 200, issued.text
    return issued.json()["document"]


def test_mock_invoice_and_credit_note_snapshot_special_client_type(
    client: TestClient, session: Session
):
    from tests.shift_helpers import open_cash_shift

    _setup(session)
    buyer = Client(
        name="Cliente nota de crédito",
        rif_or_cedula=BUYER_RIF,
        tax_agent_type="SPE",
        is_special_taxpayer=True,
        credit_limit=1000.0,
        payment_terms=30,
    )
    session.add(buyer)
    session.commit()
    session.refresh(buyer)

    open_cash_shift(client)
    order = client.post("/api/pos/orders", json=_order_payload(buyer.id))
    assert order.status_code == 200, order.text
    invoice = client.post(
        f"/api/fiscal/orders/{order.json()['order_id']}/invoice", json={}
    )
    assert invoice.status_code == 200, invoice.text
    invoice_doc = session.get(FiscalDocument, invoice.json()["document"]["id"])
    assert invoice_doc.client_tax_agent_type == "SPE"

    credit = client.post(
        f"/api/fiscal/documents/{invoice_doc.id}/credit-note",
        json={"reason": "Prueba de snapshot"},
    )
    assert credit.status_code == 200, credit.text
    credit_doc = session.get(FiscalDocument, credit.json()["document"]["id"])
    assert credit_doc.client_tax_agent_type == "SPE"


def test_mock_credit_note_reverses_invoice_and_blocks_duplicate(
    client: TestClient, session: Session
):
    product = _setup(session)
    invoice = _issue_mock_invoice(client, session)
    stock_after_invoice = session.get(Product, product.id).stock

    credit = client.post(
        f"/api/fiscal/documents/{invoice['id']}/credit-note",
        json={"reason": "Cliente devolvió la mercancía"},
    )
    assert credit.status_code == 200, credit.text
    body = credit.json()
    doc = body["document"]
    assert doc["document_type"] == "CREDIT_NOTE"
    assert doc["status"] == "ISSUED"
    assert doc["parent_document_id"] == invoice["id"]
    assert doc["fiscal_invoice_no"].startswith("MOCK-NC-")
    assert doc["total_bs"] == -invoice["total_bs"]
    assert body["credit_note_no"].startswith("MOCK-NC-")
    session.expire_all()
    assert session.get(Product, product.id).stock == stock_after_invoice

    listed = client.get("/api/fiscal/documents")
    assert listed.status_code == 200, listed.text
    rows = listed.json()["items"]
    invoice_row = next(row for row in rows if row["id"] == invoice["id"])
    assert invoice_row["credit_note_status"] == "ISSUED"
    assert invoice_row["credit_note_no"].startswith("MOCK-NC-")
    credit_row = next(row for row in rows if row["id"] == doc["id"])
    assert credit_row["parent_invoice_no"] == invoice["fiscal_invoice_no"]

    duplicate = client.post(
        f"/api/fiscal/documents/{invoice['id']}/credit-note",
        json={"reason": "Segundo intento"},
    )
    assert duplicate.status_code == 409
    assert duplicate.json()["detail"]["code"] == "FISCAL_CREDIT_NOTE_ALREADY_ISSUED"


def test_credit_note_requires_fiscal_manage(client: TestClient, session: Session):
    from tests.shift_helpers import open_cash_shift

    _setup(session)
    _use_actor(["pos:access", "pos:checkout"], role="cashier")
    open_cash_shift(client)
    buyer = _buyer(session)
    order_id = client.post("/api/pos/orders", json=_order_payload(buyer.id)).json()[
        "order_id"
    ]
    invoice = client.post(
        f"/api/fiscal/orders/{order_id}/invoice", json={}
    ).json()["document"]

    denied = client.post(
        f"/api/fiscal/documents/{invoice['id']}/credit-note",
        json={"reason": "Intento de cajero"},
    )
    assert denied.status_code == 403, denied.text


class _FakePp9Driver:
    def __init__(self):
        self.invoice_payloads = []
        self.credit_payloads = []

    def issue_invoice(self, document):
        self.invoice_payloads.append(document)
        return FiscalResult(
            success=True,
            invoice_no="00031887",
            control_no=None,
            fiscal_serial="ZZP0027819",
            issued_at=datetime(2026, 12, 7, 10, 0, 0),
        )

    def issue_credit_note(self, document):
        self.credit_payloads.append(document)
        return FiscalResult(
            success=True,
            invoice_no="00000042",
            control_no=None,
            fiscal_serial="ZZP0027819",
            issued_at=datetime(2026, 12, 7, 10, 5, 0),
        )

    def close(self):
        pass


def test_pp9_credit_note_payload_references_original_invoice(
    client: TestClient, session: Session, monkeypatch
):
    from tests.shift_helpers import open_cash_shift

    _setup(session)
    open_cash_shift(client)
    buyer = _buyer(session)
    order_id = client.post("/api/pos/orders", json=_order_payload(buyer.id)).json()[
        "order_id"
    ]

    driver = _FakePp9Driver()
    monkeypatch.setattr("app.fiscal.service.build_driver", lambda terminal: driver)
    terminal = client.post(
        "/api/fiscal/terminals",
        json={
            "code": "PP9-CREDIT-TEST",
            "name": "PP9 crédito",
            "driver_key": "pp9",
            "port": "/dev/null-pp9-test",
            "fiscal_serial": "ZZP0027819",
            "mode": "fiscal",
            "is_default": True,
        },
    )
    assert terminal.status_code == 200, terminal.text

    invoice = client.post(
        f"/api/fiscal/orders/{order_id}/invoice", json={}
    ).json()["document"]
    credit = client.post(
        f"/api/fiscal/documents/{invoice['id']}/credit-note",
        json={"reason": "Devolución total"},
    )
    assert credit.status_code == 200, credit.text
    assert credit.json()["document"]["fiscal_invoice_no"] == "00000042"

    assert driver.credit_payloads, "no se envió el payload de nota de crédito"
    payload = driver.credit_payloads[0]
    assert payload["affected_invoice_no"] == "00031887"
    assert payload["affected_invoice_date"] == "07/12/2026"
    assert payload["affected_serial"] == "ZZP0027819"
    assert float(payload["total_bs"]) > 0
    assert all(float(line["base_bs"]) >= 0 for line in payload["lines"])
    assert sum(float(p["amount_bs"]) for p in payload["payments"]) == float(
        payload["total_bs"]
    )

    session.expire_all()
    stored = session.get(FiscalDocument, credit.json()["document"]["id"])
    assert stored.document_type == "CREDIT_NOTE"
    assert stored.parent_document_id == invoice["id"]
    assert stored.total_bs < 0
    lines = session.exec(
        select(FiscalDocument).where(FiscalDocument.parent_document_id == invoice["id"])
    ).all()
    assert len(lines) == 1
