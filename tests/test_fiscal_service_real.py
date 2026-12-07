"""真实驱动接入服务层的状态机测试：不碰串口，用假驱动验证落库。"""

import pytest
from datetime import datetime

from fastapi.testclient import TestClient
from sqlmodel import Session

from app.fiscal.drivers.base import FiscalProtocolError, FiscalResult
from app.fiscal.drivers.factory import build_driver
from app.fiscal.models import FiscalDocument, FiscalTerminal
from app.models import Client, Order, Product


class _FakeDriver:
    def __init__(self):
        self.payloads = []
        self.closed = False

    def issue_invoice(self, document):
        self.payloads.append(document)
        return FiscalResult(
            success=True,
            invoice_no="00031887",
            control_no=None,
            fiscal_serial="Z7C7022986",
            issued_at=datetime(2026, 11, 30, 16, 30, 0),
        )

    def close(self):
        self.closed = True


def _setup(session: Session) -> int:
    part = Product(
        oem="REAL-FISCAL-1",
        name="Harina de maíz 1kg",
        brand="GENERAL",
        stock=10,
        price=10.0,
        tax_rate=0.16,
        cost_price=5.0,
    )
    session.add(part)
    session.commit()
    session.refresh(part)
    buyer = Client(name="Cliente fiscal real", rif_or_cedula="J-12345678-9")
    session.add(buyer)
    session.commit()
    session.refresh(buyer)
    return buyer.id


def _order_payload(client_id: int):
    return {
        "client_name": "Cliente fiscal real",
        "client_id": client_id,
        "document_kind": "FISCAL_INVOICE",
        "client_rif": "J-12345678-9",
        "payment_method": "Cash_USD",
        "sale_mode": "detal",
        "payment_splits": {"cashUsd": 10},
        "igtf_amount": 0,
        "items": [
            {
                "oem": "REAL-FISCAL-1",
                "name": "Harina de maíz 1kg",
                "brand": "GENERAL",
                "quantity": 1,
                "price": 10.0,
                "unit_code": "base",
            }
        ],
    }


def _register_hka(client: TestClient) -> dict:
    res = client.post(
        "/api/fiscal/terminals",
        json={
            "code": "HKA80-01",
            "name": "FISCAT HKA80",
            "driver_key": "hka80",
            "port": "/dev/null-hka-test",
            "fiscal_serial": "Z7C7022986",
            "payment_methods": {"cash": "01", "card": "02", "pago_movil": "03"},
            "is_default": True,
        },
    )
    assert res.status_code == 200, res.text
    return res.json()["terminal"]


def test_real_driver_issue_persists_issued_document(
    client: TestClient, session: Session, monkeypatch
):
    buyer_id = _setup(session)
    order_id = client.post("/api/pos/orders", json=_order_payload(buyer_id)).json()["order_id"]

    driver = _FakeDriver()
    monkeypatch.setattr("app.fiscal.service.build_driver", lambda terminal: driver)
    terminal = _register_hka(client)

    issued = client.post(f"/api/fiscal/orders/{order_id}/invoice", json={})
    assert issued.status_code == 200, issued.text
    body = issued.json()
    assert body["mock"] is False
    doc = body["document"]
    assert doc["status"] == "ISSUED"
    assert doc["fiscal_invoice_no"] == "00031887"
    assert doc["fiscal_control_no"] is None
    assert body["billing_status"] == "INVOICED"

    assert driver.payloads
    payload = driver.payloads[0]
    assert payload["client_rif"] == "J-12345678-9"
    assert payload["lines"][0]["tax_rate"] == "16.00"
    assert payload["lines"][0]["quantity"] == "1"
    assert sum(float(p["amount_bs"]) for p in payload["payments"]) == float(payload["total_bs"])

    session.expire_all()
    order = session.get(Order, order_id)
    assert order.billing_status == "INVOICED"
    stored = session.get(FiscalTerminal, terminal["id"])
    assert stored.last_invoice_no == "00031887"
    assert stored.is_default is True


def test_real_driver_nak_becomes_unknown_and_blocks_retry(
    client: TestClient, session: Session, monkeypatch
):
    buyer_id = _setup(session)
    order_id = client.post("/api/pos/orders", json=_order_payload(buyer_id)).json()["order_id"]

    class _NakDriver(_FakeDriver):
        def issue_invoice(self, document):
            raise FiscalProtocolError(
                "La máquina rechazó customer_0 con NAK.",
                code="MACHINE_NAK",
            )

    monkeypatch.setattr("app.fiscal.service.build_driver", lambda terminal: _NakDriver())
    _register_hka(client)

    failed = client.post(f"/api/fiscal/orders/{order_id}/invoice", json={})
    assert failed.status_code == 504, failed.text
    doc = failed.json()["detail"]["document"]
    assert doc["status"] == "UNKNOWN"
    assert doc["retryable"] is False
    assert doc["fiscal_invoice_no"] is None

    session.expire_all()
    assert session.get(Order, order_id).billing_status == "PENDING"
    stored = session.get(FiscalDocument, doc["id"])
    assert stored.error_code == "MACHINE_NAK"

    blocked = client.post(f"/api/fiscal/documents/{doc['id']}/retry", json={})
    assert blocked.status_code == 409, blocked.text
    assert blocked.json()["detail"]["code"] == "FISCAL_UNKNOWN_RECONCILIATION"



def test_factory_builds_hka_driver_with_serial_port():
    terminal = FiscalTerminal(
        code="HKA80-FACTORY",
        name="FISCAT HKA80",
        driver_key="hka80",
        connection_type="serial",
        fiscal_serial="Z7C7022986",
        connection_config='{"port": "/dev/cu.usbmodem-test", "cashier_secret": "0000"}',
    )
    driver = build_driver(terminal)
    try:
        assert driver.transport.port == "/dev/cu.usbmodem-test"
        assert driver.transport.baudrate == 9600
        assert driver.transport.parity == "E"
        assert driver.cashier_secret == "0000"
        assert driver.allow_z is False
    finally:
        driver.close()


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
