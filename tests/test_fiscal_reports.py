"""X / Z 报表打印授权与流水。

真机打印无法在单元测试里跑通（需要串口），这里只钉三件事：
Z 必须管理员密码、X 对管理员放行、流水接口在没有任何记录时也是干净的空列表。
"""

import pytest
from fastapi.testclient import TestClient
from sqlmodel import Session, select

from app.deps import Actor, get_current_actor
from app.fiscal.models import FiscalDocument, FiscalTerminal
from app.main import app
from app.models import AdminUser, Client, Order, Product
from app.security import hash_password


@pytest.fixture(name="as_cashier")
def cashier_client(client: TestClient):
    """把当前操作人换成只有 pos:access 的收银员。"""

    def actor_override():
        return Actor(username="cajera1", role="staff", permissions=["pos:access"])

    app.dependency_overrides[get_current_actor] = actor_override
    yield client
    app.dependency_overrides.pop(get_current_actor, None)


def _make_admin(session: Session, password: str = "ClaveAdmin123") -> None:
    session.add(AdminUser(username="jefe", password_hash=hash_password(password), role="admin"))
    session.commit()


def test_report_z_requires_admin_pin_even_for_admin(client: TestClient):
    res = client.post("/api/fiscal/reports/print", json={"report_type": "Z"})
    assert res.status_code == 403
    assert res.json()["detail"]["code"] == "ADMIN_PIN_REQUIRED"


def test_report_z_rejects_wrong_pin(as_cashier, session: Session):
    _make_admin(session)
    res = as_cashier.post(
        "/api/fiscal/reports/print",
        json={"report_type": "Z", "approval_pin": "no-es-esta"},
    )
    assert res.status_code == 403
    assert res.json()["detail"]["code"] == "ADMIN_PIN_REQUIRED"


def test_report_z_with_valid_pin_reaches_terminal_check(as_cashier, session: Session):
    """密码过关后才轮到终端校验：没有终端时应当是 400，而不是 403。"""
    _make_admin(session, "ClaveAdmin123")
    res = as_cashier.post(
        "/api/fiscal/reports/print",
        json={"report_type": "Z", "approval_pin": "ClaveAdmin123"},
    )
    assert res.status_code == 400
    assert res.json()["detail"]["code"] == "TERMINAL_NOT_CONFIGURED"


def test_report_x_admin_needs_no_pin(client: TestClient):
    res = client.post("/api/fiscal/reports/print", json={"report_type": "X"})
    assert res.status_code == 400
    assert res.json()["detail"]["code"] == "TERMINAL_NOT_CONFIGURED"


def test_report_x_cashier_requires_pin(as_cashier):
    res = as_cashier.post("/api/fiscal/reports/print", json={"report_type": "X"})
    assert res.status_code == 403
    assert res.json()["detail"]["code"] == "ADMIN_PIN_REQUIRED"


def test_report_events_empty(client: TestClient):
    res = client.get("/api/fiscal/report-events")
    assert res.status_code == 200
    assert res.json()["events"] == []


def test_report_payload_type_is_validated(client: TestClient):
    res = client.post("/api/fiscal/reports/print", json={"report_type": "Q"})
    assert res.status_code == 422


def _pending_order(client: TestClient, session: Session) -> int:
    session.add(
        Product(
            code="QUEUE-1",
            name="Café molido 500g",
            brand="GENERAL",
            stock=10,
            price=10.0,
            tax_rate=0.16,
            cost_price=5.0,
        )
    )
    buyer = Client(name="Cliente cola", rif_or_cedula="J-12345678-9")
    session.add(buyer)
    session.commit()
    session.refresh(buyer)
    payload = {
        "client_name": "Cliente cola",
        "client_id": buyer.id,
        "document_kind": "FISCAL_INVOICE",
        "client_rif": "J-12345678-9",
        "payment_method": "Cash_USD",
        "sale_mode": "detal",
        "payment_splits": {"cashUsd": 10},
        "igtf_amount": 0,
        "items": [
            {
                "code": "QUEUE-1",
                "name": "Café molido 500g",
                "brand": "GENERAL",
                "quantity": 1,
                "price": 10.0,
                "unit_code": "base",
            }
        ],
    }
    res = client.post("/api/pos/orders", json=payload)
    assert res.status_code == 200, res.text
    return res.json()["order_id"]


def test_pending_row_is_ready_when_never_printed(client: TestClient, session: Session):
    _pending_order(client, session)
    res = client.get("/api/fiscal/pending-invoices")
    assert res.status_code == 200
    items = res.json()["items"]
    assert len(items) == 1
    assert items[0]["fiscal_status"] == "READY"


def test_pending_row_carries_last_failure(client: TestClient, session: Session):
    order_id = _pending_order(client, session)
    terminal = FiscalTerminal(code="FIS-01", name="Caja 1", driver_key="mock", is_default=True)
    session.add(terminal)
    session.commit()
    session.refresh(terminal)
    session.add(
        FiscalDocument(
            terminal_id=terminal.id,
            order_id=order_id,
            document_type="INVOICE",
            status="FAILED",
            idempotency_key=f"test-{order_id}",
            error_code="PAPER_OUT",
            error_message="Sin papel en la impresora fiscal.",
            retryable=True,
            attempt_count=2,
        )
    )
    session.commit()

    res = client.get("/api/fiscal/pending-invoices")
    item = res.json()["items"][0]
    # 一张票只留一次状态：失败原因和时间都要带出来，才分得清缺纸还是断线。
    assert item["fiscal_status"] == "FAILED"
    assert item["fiscal_error_code"] == "PAPER_OUT"
    assert "Sin papel" in item["fiscal_error_message"]
    assert item["fiscal_last_attempt_at"]
    assert session.get(Order, order_id).billing_status == "PENDING"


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
