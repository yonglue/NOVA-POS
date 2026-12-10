"""收银设备身份：注册、绑定、终端解析与拦截。"""

from sqlmodel import select

from app.deps import Actor, get_current_actor
from app.main import app
from app.models import AuditLog, CashRegisterSession, PosDevice

INSTALL_A = "inst-aaaaaaaaaaaaaaaa"
INSTALL_B = "inst-bbbbbbbbbbbbbbbb"
INSTALL_WRONG = "inst-cccccccccccccccc"


def _enroll(client, install=INSTALL_A, hostname="Caja PC"):
    res = client.post(
        "/api/pos/device/enroll",
        json={
            "install_id": install,
            "hostname": hostname,
            "os_name": "Windows",
            "app_version": "test",
        },
    )
    assert res.status_code == 200, res.text
    return res.json()


def _bind(client, device_id, code="caja1"):
    res = client.post(
        f"/api/pos/devices/{device_id}/bind",
        json={"register_code": code},
    )
    assert res.status_code == 200, res.text
    return res.json()


def _headers(device_id, install=INSTALL_A, terminal=None, explicit=False):
    headers = {"X-Device-Id": device_id, "X-Install-Id": install}
    if terminal:
        headers["X-Terminal-Id"] = terminal
    if explicit:
        headers["X-Terminal-Override"] = "1"
    return headers


def test_enroll_is_idempotent_and_bind_keeps_identity(client, session):
    first = _enroll(client, INSTALL_A)
    assert first["status"] == "PENDING"
    assert first["device_id"].startswith("DEV-")
    assert first["created"] is True

    again = _enroll(client, INSTALL_A)
    assert again["device_id"] == first["device_id"]
    assert again["created"] is False

    bound = _bind(client, first["device_id"], "caja1")
    assert bound["status"] == "BOUND"
    assert bound["register_code"] == "caja1"

    # 重新注册不能把管理员绑好的终端号冲掉
    after = _enroll(client, INSTALL_A)
    assert after["status"] == "BOUND"
    assert after["register_code"] == "caja1"


def test_duplicate_register_code_is_rejected(client):
    first = _enroll(client, INSTALL_A, "PC A")
    _bind(client, first["device_id"], "caja1")

    second = _enroll(client, INSTALL_B, "PC B")
    res = client.post(
        f"/api/pos/devices/{second['device_id']}/bind",
        json={"register_code": "caja1"},
    )
    assert res.status_code == 409, res.text
    assert "caja1" in res.json()["detail"]
    assert "PC A" in res.json()["detail"]


def test_pending_device_options_lists_free_codes(client):
    first = _enroll(client, INSTALL_A, "PC A")
    _bind(client, first["device_id"], "caja1")
    second = _enroll(client, INSTALL_B, "PC B")

    res = client.get(
        "/api/pos/devices/options",
        headers=_headers(second["device_id"], INSTALL_B),
    )
    assert res.status_code == 200, res.text
    body = res.json()
    assert body["device"]["device_id"] == second["device_id"]
    assert body["device"]["status"] == "PENDING"
    assert "caja1" not in body["available_codes"]
    assert "caja2" in body["available_codes"]


def test_pending_device_can_claim_from_pos(client, session):
    device = _enroll(client, INSTALL_A, "PC A")

    res = client.post(
        f"/api/pos/devices/{device['device_id']}/claim",
        json={"register_code": "caja4"},
        headers=_headers(device["device_id"]),
    )
    assert res.status_code == 200, res.text
    body = res.json()
    assert body["status"] == "BOUND"
    assert body["register_code"] == "caja4"
    assert body["bound_by"] == "test_bot"

    logs = session.exec(
        select(AuditLog).where(AuditLog.action == "DEVICE_CLAIMED")
    ).all()
    assert len(logs) == 1
    assert "caja4" in logs[0].details


def test_cashier_with_pos_access_can_claim(client):
    device = _enroll(client, INSTALL_A, "PC A")
    app.dependency_overrides[get_current_actor] = lambda: Actor(
        username="cajero", role="cashier", permissions=["pos:access"]
    )

    res = client.post(
        f"/api/pos/devices/{device['device_id']}/claim",
        json={"register_code": "caja2"},
        headers=_headers(device["device_id"]),
    )
    assert res.status_code == 200, res.text
    assert res.json()["status"] == "BOUND"
    assert res.json()["bound_by"] == "cajero"


def test_claim_rejects_taken_code_and_other_device(client):
    first = _enroll(client, INSTALL_A, "PC A")
    _bind(client, first["device_id"], "caja1")
    second = _enroll(client, INSTALL_B, "PC B")

    taken = client.post(
        f"/api/pos/devices/{second['device_id']}/claim",
        json={"register_code": "caja1"},
        headers=_headers(second["device_id"], INSTALL_B),
    )
    assert taken.status_code == 409, taken.text

    wrong_device = client.post(
        f"/api/pos/devices/{first['device_id']}/claim",
        json={"register_code": "caja2"},
        headers=_headers(second["device_id"], INSTALL_B),
    )
    assert wrong_device.status_code == 403, wrong_device.text
    assert "Solo puede configurar" in wrong_device.json()["detail"]


def test_bound_device_shift_uses_register_code(client, session):
    device = _enroll(client, INSTALL_A)
    _bind(client, device["device_id"], "caja1")

    res = client.post(
        "/api/pos/shifts/open",
        json={"opening_float_usd": 10},
        headers=_headers(device["device_id"]),
    )
    assert res.status_code == 200, res.text
    assert res.json()["shift"]["terminal_id"] == "caja1"


def test_stale_local_terminal_does_not_override_binding(client, session):
    device = _enroll(client, INSTALL_A)
    _bind(client, device["device_id"], "caja1")

    # 模拟旧浏览器 localStorage 里还留着 caja-xxxx，但 URL 没有 ?t=
    res = client.post(
        "/api/pos/shifts/open",
        json={"opening_float_usd": 10},
        headers=_headers(device["device_id"], terminal="caja-vieja"),
    )
    assert res.status_code == 200, res.text
    assert res.json()["shift"]["terminal_id"] == "caja1"


def test_explicit_terminal_override_is_used_and_audited(client, session):
    device = _enroll(client, INSTALL_A)
    _bind(client, device["device_id"], "caja1")

    res = client.post(
        "/api/pos/shifts/open",
        json={"opening_float_usd": 10},
        headers=_headers(device["device_id"], terminal="caja2", explicit=True),
    )
    assert res.status_code == 200, res.text
    assert res.json()["shift"]["terminal_id"] == "caja2"

    logs = session.exec(
        select(AuditLog).where(AuditLog.action == "TERMINAL_OVERRIDE")
    ).all()
    assert len(logs) == 1
    assert "caja2" in logs[0].details


def test_pending_device_cannot_open_shift(client):
    device = _enroll(client, INSTALL_A)
    res = client.post(
        "/api/pos/shifts/open",
        json={"opening_float_usd": 10},
        headers=_headers(device["device_id"]),
    )
    assert res.status_code == 403, res.text
    assert res.json()["detail"]["code"] == "DEVICE_NOT_BOUND"


def test_wrong_install_fingerprint_is_blocked(client):
    device = _enroll(client, INSTALL_A)
    _bind(client, device["device_id"], "caja1")
    res = client.post(
        "/api/pos/shifts/open",
        json={"opening_float_usd": 10},
        headers=_headers(device["device_id"], install=INSTALL_WRONG),
    )
    assert res.status_code == 403, res.text
    assert res.json()["detail"]["code"] == "DEVICE_FINGERPRINT_MISMATCH"


def test_released_device_is_blocked(client):
    device = _enroll(client, INSTALL_A)
    _bind(client, device["device_id"], "caja1")
    res = client.post(f"/api/pos/devices/{device['device_id']}/release")
    assert res.status_code == 200, res.text
    assert res.json()["status"] == "PENDING"

    res = client.post(
        "/api/pos/shifts/open",
        json={"opening_float_usd": 10},
        headers=_headers(device["device_id"]),
    )
    assert res.status_code == 403, res.text
    assert res.json()["detail"]["code"] == "DEVICE_NOT_BOUND"


def test_unknown_device_is_blocked(client):
    res = client.post(
        "/api/pos/shifts/open",
        json={"opening_float_usd": 10},
        headers=_headers("DEV-NOT-REGISTERED", INSTALL_A),
    )
    assert res.status_code == 403, res.text
    assert res.json()["detail"]["code"] == "DEVICE_UNKNOWN"


def test_legacy_terminal_header_still_works(client, session):
    res = client.post(
        "/api/pos/shifts/open",
        json={"opening_float_usd": 10},
        headers={"X-Terminal-Id": "caja-legacy"},
    )
    assert res.status_code == 200, res.text
    assert res.json()["shift"]["terminal_id"] == "caja-legacy"


def test_device_list_returns_binding_state(client):
    device = _enroll(client, INSTALL_A, "PC A")
    _bind(client, device["device_id"], "caja1")
    res = client.get("/api/pos/devices")
    assert res.status_code == 200, res.text
    body = res.json()
    assert body["bound_codes"] == ["caja1"]
    assert body["devices"][0]["device_id"] == device["device_id"]
    assert body["devices"][0]["status"] == "BOUND"
