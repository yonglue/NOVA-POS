"""安全审计加固回归：SSRF/密钥外泄、费用归属、备份体积、上传白名单、限流等。"""

import json
import zipfile
from pathlib import Path

import httpx as _httpx
import pytest
from sqlmodel import Session, select

from app import security
from app.deps import Actor
from app.main import app
from app.models import AdminUser, AuditLog, Expense, StaffUser
from app.routers import backup as backup_router
from app.routers import devices as devices_router
from app.services import db_restore, devices as devices_service
from app.services.ratelimit import SlidingWindowLimiter
from app.fiscal.service import upsert_terminal


class _Resp:
    def __init__(self, status_code=200, payload=None):
        self.status_code = status_code
        self._payload = payload or {}

    def json(self):
        return self._payload


def _login(client, username, password):
    res = client.post("/api/auth/login", json={"username": username, "password": password})
    assert res.status_code == 200, res.text
    return res.json()["access_token"]


def _make_admin(session, username="sec_admin", password="admin_pass_123456"):
    row = AdminUser(
        username=username,
        password_hash=security.hash_password(password),
        role="super_admin",
    )
    session.add(row)
    session.commit()
    return row


def _make_staff(session, username="sec_staff", password="staff_pass_123", perms=None):
    row = StaffUser(
        username=username,
        password_hash=security.hash_password(password),
        role="staff",
        permissions_json=json.dumps(perms or ["pos:access"]),
    )
    session.add(row)
    session.commit()
    return row


def _fiscal_terminal(session, code="AG-10", key="nva_secret", url="http://127.0.0.1:8765"):
    row = upsert_terminal(
        session,
        code=code,
        name="Caja agent",
        driver_key="agent",
        agent_url=url,
        agent_key=key,
        upstream_driver_key="hka80",
        is_default=True,
    )
    session.commit()
    return row


# ───────────────────── 税控 Agent：SSRF / key 复用 / 注册限流 ─────────────────────

def test_fiscal_agent_test_blocks_public_and_metadata_urls(client):
    for url in (
        "http://169.254.169.254/latest/meta-data/",
        "http://8.8.8.8:8765",
        "http://example.com:8765",
        "http://user:pass@127.0.0.1:8765",
        "http://127.0.0.1:8765/?x=1",
    ):
        res = client.post("/api/fiscal/agents/test", json={"base_url": url})
        assert res.status_code == 200
        assert res.json()["code"] == "AGENT_URL_INVALID", url


def test_fiscal_agent_test_does_not_leak_stored_key_to_other_origin(client, session, monkeypatch):
    _fiscal_terminal(session, key="nva_stored")
    called = {"hit": False}

    def boom(*args, **kwargs):
        called["hit"] = True
        raise AssertionError("no debe llamar al agente si el origin cambia")

    monkeypatch.setattr(_httpx, "get", boom)
    res = client.post(
        "/api/fiscal/agents/test",
        json={"base_url": "http://192.168.1.50:8765", "terminal_code": "AG-10"},
    )
    assert res.status_code == 200
    assert res.json()["code"] == "AGENT_URL_MISMATCH"
    assert called["hit"] is False


def test_fiscal_agent_test_blocks_redirects(client, monkeypatch):
    def fake_get(url, headers=None, timeout=None, follow_redirects=None):
        assert follow_redirects is False
        return _Resp(302, {})

    monkeypatch.setattr(_httpx, "get", fake_get)
    res = client.post(
        "/api/fiscal/agents/test",
        json={"base_url": "http://127.0.0.1:8765", "agent_key": "k"},
    )
    assert res.status_code == 200
    assert res.json()["code"] == "AGENT_REDIRECT_BLOCKED"


def test_fiscal_agent_register_rejects_invalid_url_and_rate_limits_failures(
    client, session, monkeypatch
):
    _fiscal_terminal(session, key="nva_secret")
    import app.routers.fiscal_terminals as fiscal_router

    monkeypatch.setattr(
        fiscal_router,
        "fiscal_agent_register_limiter",
        SlidingWindowLimiter(max_attempts=2, window_seconds=60, lockout_seconds=120),
    )
    body = {"terminal_id": "caja-1", "version": "1.0.0", "base_url": "http://127.0.0.1:8765"}
    for _ in range(2):
        res = client.post(
            "/api/fiscal/agents/register", json=body, headers={"Authorization": "Bearer wrong"}
        )
        assert res.status_code == 401
    blocked = client.post(
        "/api/fiscal/agents/register", json=body, headers={"Authorization": "Bearer nva_secret"}
    )
    assert blocked.status_code == 429
    assert "Retry-After" in blocked.headers

    # 合法 key 但地址非法（公网 IP）→ 400，不应写入数据库
    import app.routers.fiscal_terminals as fiscal_router2
    monkeypatch.setattr(
        fiscal_router2,
        "fiscal_agent_register_limiter",
        SlidingWindowLimiter(max_attempts=5, window_seconds=60, lockout_seconds=120),
    )
    bad = client.post(
        "/api/fiscal/agents/register",
        json={**body, "base_url": "http://8.8.8.8:8765"},
        headers={"Authorization": "Bearer nva_secret"},
    )
    assert bad.status_code == 400
    assert bad.json()["detail"]["code"] == "AGENT_URL_INVALID"


# ───────────────────── 费用：编辑不能改记账人 / 凭证路径 / 汇率 ─────────────────────

def test_expense_update_cannot_tamper_created_by_or_receipt_url(client, session):
    created = client.post(
        "/api/expenses",
        json={
            "category": "Servicios",
            "amount": 10.0,
            "description": "original",
            "created_by": "otro",
        },
    )
    assert created.status_code == 200, created.text
    eid = created.json()["data"]["id"]
    assert created.json()["data"]["created_by"] == "test_bot"

    updated = client.put(
        f"/api/expenses/{eid}",
        json={
            "category": "Servicios",
            "amount": 12.0,
            "description": "editado",
            "created_by": "otro_admin",
            "receipt_url": "/uploads/expense_ok.png",
        },
    )
    assert updated.status_code == 200, updated.text
    assert updated.json()["data"]["created_by"] == "test_bot"
    assert updated.json()["data"]["receipt_url"] == "/uploads/expense_ok.png"

    session.expire_all()
    row = session.get(Expense, eid)
    assert row.created_by == "test_bot"

    for bad_url in (
        "https://evil.example/a.png",
        "/uploads/../secret.png",
        "/uploads/sub/evil.png",
        "/uploads/",
    ):
        res = client.put(
            f"/api/expenses/{eid}",
            json={
                "category": "Servicios",
                "amount": 12.0,
                "description": "editado",
                "receipt_url": bad_url,
            },
        )
        assert res.status_code == 400, bad_url


def test_expense_exchange_rate_must_be_positive(client):
    res = client.post(
        "/api/expenses",
        json={"category": "Servicios", "amount": 10.0, "exchange_rate": 0},
    )
    assert res.status_code == 422
    res = client.post(
        "/api/expenses",
        json={"category": "Servicios", "amount": 10.0, "exchange_rate": -3},
    )
    assert res.status_code == 422


# ───────────────────── 备份：上传体积上限 / 文件名清洗 / ZIP bomb ─────────────────────

def test_backup_upload_restore_rejects_oversize_and_removes_temp(client, monkeypatch):
    monkeypatch.setattr(backup_router, "MAX_RESTORE_UPLOAD_BYTES", 8)
    monkeypatch.setattr(backup_router, "_RESTORE_READ_CHUNK", 4)
    res = client.post(
        "/api/backup/upload-restore",
        files={"file": ("restore.zip", b"x" * 20, "application/zip")},
    )
    assert res.status_code == 413
    empty = client.post(
        "/api/backup/upload-restore",
        files={"file": ("restore.zip", b"", "application/zip")},
    )
    assert empty.status_code == 400


def test_safe_file_label_strips_controls_and_truncates():
    label = backup_router._safe_file_label("evil\nname\x00\t" + "a" * 300)
    assert "\n" not in label and "\x00" not in label and "\t" not in label
    assert len(label) <= 120


def test_extract_archive_rejects_zip_bomb_and_cleans_temp(tmp_path, monkeypatch):
    archive = tmp_path / "bomb.zip"
    with zipfile.ZipFile(archive, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("database.sql", b"0" * (2 * 1024 * 1024))

    work = tmp_path / "extract_work"
    monkeypatch.setattr(db_restore.tempfile, "mkdtemp", lambda prefix="": str(work))
    with pytest.raises(ValueError):
        db_restore._extract_archive(str(archive))
    assert not work.exists()


def test_extract_archive_rejects_total_size_over_limit(tmp_path, monkeypatch):
    archive = tmp_path / "big.zip"
    with zipfile.ZipFile(archive, "w", compression=zipfile.ZIP_STORED) as zf:
        zf.writestr("database.sql", b"select 1;\n" * 10)
    monkeypatch.setattr(db_restore, "MAX_EXTRACTED_TOTAL_BYTES", 10)
    with pytest.raises(ValueError):
        db_restore._extract_archive(str(archive))


def test_extract_archive_rejects_path_traversal(tmp_path):
    archive = tmp_path / "slip.zip"
    with zipfile.ZipFile(archive, "w") as zf:
        zf.writestr("../evil.txt", "evil")
    with pytest.raises(ValueError):
        db_restore._extract_archive(str(archive))


def test_apply_sql_rejects_invalid_db_name_without_running_psql(monkeypatch):
    called = {"hit": False}

    def boom(*args, **kwargs):
        called["hit"] = True
        raise AssertionError("psql no debe ejecutarse")

    monkeypatch.setattr(db_restore, "_run_psql", boom)
    ok, err = db_restore._apply_sql("x.sql", ("u", "p", "h", "5432", "bad;drop"))
    assert ok is False and "inválido" in err
    assert called["hit"] is False
    assert db_restore._valid_db_name("nova_pos") is True
    assert db_restore._valid_db_name("nova-pos") is False


# ───────────────────── /uploads：未知非图片默认拒绝，供应商付款凭证按权限 ─────────────────────

def test_unknown_non_image_upload_is_denied_and_supplier_payment_requires_permission(
    real_auth_client, session, monkeypatch, tmp_path
):
    import app.main as main

    (tmp_path / "mystery.pdf").write_bytes(b"%PDF-1.4 mystery")
    (tmp_path / "supplier_payment_abc.pdf").write_bytes(b"%PDF-1.4 pay")
    (tmp_path / "expense_ok.png").write_bytes(b"\x89PNG\r\n\x1a\n")
    monkeypatch.setattr(main, "UPLOAD_DIR", tmp_path)

    _make_admin(session)
    admin_tok = _login(real_auth_client, "sec_admin", "admin_pass_123456")
    admin_h = {"Authorization": f"Bearer {admin_tok}"}
    assert real_auth_client.get("/uploads/mystery.pdf").status_code == 401
    assert real_auth_client.get("/uploads/mystery.pdf", headers=admin_h).status_code == 403
    assert real_auth_client.get("/uploads/supplier_payment_abc.pdf", headers=admin_h).status_code == 200

    _make_staff(session, username="no_pay", password="staff_pass_123", perms=["pos:access"])
    no_pay_tok = _login(real_auth_client, "no_pay", "staff_pass_123")
    assert real_auth_client.get(
        "/uploads/supplier_payment_abc.pdf",
        headers={"Authorization": f"Bearer {no_pay_tok}"},
    ).status_code == 403

    _make_staff(session, username="can_pay", password="staff_pass_123", perms=["procurement:pay"])
    can_pay_tok = _login(real_auth_client, "can_pay", "staff_pass_123")
    assert real_auth_client.get(
        "/uploads/supplier_payment_abc.pdf",
        headers={"Authorization": f"Bearer {can_pay_tok}"},
    ).status_code == 200
    assert real_auth_client.get("/uploads/expense_ok.png").status_code == 200


# ───────────────────── 员工更新 schema / 机器码鉴权 ─────────────────────

def test_update_staff_rejects_unknown_fields_and_keeps_legacy_username(client, session):
    staff = StaffUser(
        username="schema_staff",
        password_hash="x",
        role="cashier",
        permissions_json='["pos:access"]',
    )
    session.add(staff)
    session.commit()
    session.refresh(staff)

    rejected = client.put(
        f"/api/staff/{staff.id}",
        json={"role": "cashier", "permissions": ["pos:access"], "is_admin": True},
    )
    assert rejected.status_code == 400
    assert "is_admin" in rejected.json()["detail"]

    ok = client.put(
        f"/api/staff/{staff.id}",
        json={
            "username": "schema_staff",
            "role": "cashier",
            "permissions": ["pos:access", "pos:refund"],
        },
    )
    assert ok.status_code == 200, ok.text
    session.expire_all()
    assert json.loads(session.get(StaffUser, staff.id).permissions_json) == [
        "pos:access",
        "pos:refund",
    ]


def test_machine_id_requires_auth_and_hides_sources_for_non_managers(real_auth_client, session, monkeypatch):
    monkeypatch.setattr(
        "app.license.fingerprint.compute_machine_id",
        lambda: ("MACHINE-0001", ["cpu", "mac"]),
    )
    assert real_auth_client.get("/api/license/machine_id").status_code == 401

    _make_staff(session, username="lic_staff", password="staff_pass_123", perms=["pos:access"])
    staff_tok = _login(real_auth_client, "lic_staff", "staff_pass_123")
    staff_res = real_auth_client.get(
        "/api/license/machine_id", headers={"Authorization": f"Bearer {staff_tok}"}
    )
    assert staff_res.status_code == 200
    assert staff_res.json() == {"machine_id": "MACHINE-0001", "sources": []}

    _make_admin(session)
    admin_tok = _login(real_auth_client, "sec_admin", "admin_pass_123456")
    admin_res = real_auth_client.get(
        "/api/license/machine_id", headers={"Authorization": f"Bearer {admin_tok}"}
    )
    assert admin_res.status_code == 200
    assert admin_res.json()["sources"] == ["cpu", "mac"]


# ───────────────────── 设备登记：IP 限流 / PENDING 上限 ─────────────────────

def _enroll_payload(install_id):
    return {
        "install_id": install_id,
        "hostname": "PC Prueba",
        "os_name": "Windows",
        "app_version": "test",
    }


def test_device_enroll_rate_limits_new_pending_devices(client, monkeypatch):
    monkeypatch.setattr(
        devices_router,
        "device_enroll_limiter",
        SlidingWindowLimiter(max_attempts=2, window_seconds=60, lockout_seconds=60),
    )
    for idx in range(2):
        res = client.post(
            "/api/pos/device/enroll", json=_enroll_payload(f"inst-limit-{idx:04d}")
        )
        assert res.status_code == 200, res.text
    blocked = client.post(
        "/api/pos/device/enroll", json=_enroll_payload("inst-limit-9999")
    )
    assert blocked.status_code == 429
    assert "Retry-After" in blocked.headers


def test_device_enroll_caps_pending_devices(client, session, monkeypatch):
    monkeypatch.setattr(devices_service, "MAX_PENDING_DEVICES", 1)
    first = client.post("/api/pos/device/enroll", json=_enroll_payload("inst-pending-0001"))
    assert first.status_code == 200, first.text
    second = client.post("/api/pos/device/enroll", json=_enroll_payload("inst-pending-0002"))
    assert second.status_code == 429
    again = client.post("/api/pos/device/enroll", json=_enroll_payload("inst-pending-0001"))
    assert again.status_code == 200
    assert again.json()["created"] is False
