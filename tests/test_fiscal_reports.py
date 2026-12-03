"""X / Z 报表打印授权与流水。

真机打印无法在单元测试里跑通（需要串口），这里只钉三件事：
Z 必须管理员密码、X 对管理员放行、流水接口在没有任何记录时也是干净的空列表。
"""

import pytest
from fastapi.testclient import TestClient
from sqlmodel import Session

from app.deps import Actor, get_current_actor
from app.main import app
from app.models import AdminUser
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
