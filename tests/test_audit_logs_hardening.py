"""审计日志链路加固：服务端分页筛选、认证/设置留痕、导出安全与来源 IP。"""

import csv
import io
import json

from sqlmodel import select

from app.config import (
    DEFAULT_ADMIN_USERNAME,
    MASTER_SECURITY_PIN,
    SUPERADMIN_USERNAME,
)
from app.models import AdminUser, AuditLog, StaffUser
from app.routers import auth as auth_router
from app.security import hash_password
from app.services.ratelimit import login_limiter, reset_pin_limiter


def test_audit_created_at_has_index():
    assert AuditLog.__table__.c.created_at.index is True


def test_audit_logs_server_side_pagination_and_filters(client, session):
    rows = []
    for i in range(25):
        rows.append(
            AuditLog(
                username="alice" if i % 2 == 0 else "bob",
                role="cashier" if i % 3 == 0 else "manager",
                action="UPDATE_SETTINGS" if i % 5 == 0 else "POS_ORDER",
                details=f"detalle {i}",
                created_at=f"2026-12-{i + 1:02d} 10:00:00",
            )
        )
    session.add_all(rows)
    session.commit()

    first = client.get("/api/audit-logs", params={"skip": 0, "limit": 10}).json()
    assert first["total"] == 25
    assert len(first["data"]) == 10

    second = client.get("/api/audit-logs", params={"skip": 10, "limit": 10}).json()
    assert second["total"] == 25
    assert len(second["data"]) == 10
    assert second["data"][0]["id"] != first["data"][0]["id"]

    by_user = client.get(
        "/api/audit-logs", params={"q": "alice", "limit": 5}
    ).json()
    assert by_user["total"] == 13
    assert len(by_user["data"]) == 5
    assert all(row["username"] == "alice" for row in by_user["data"])

    by_role = client.get(
        "/api/audit-logs", params={"role": "cashier", "limit": 50}
    ).json()
    assert by_role["total"] == 9
    assert all(row["role"] == "cashier" for row in by_role["data"])

    by_action = client.get(
        "/api/audit-logs", params={"action": "UPDATE_SETTINGS", "limit": 50}
    ).json()
    assert by_action["total"] == 5

    by_date = client.get(
        "/api/audit-logs",
        params={
            "start_date": "2026-12-20",
            "end_date": "2026-12-22",
            "limit": 50,
        },
    ).json()
    assert by_date["total"] == 3


def test_audit_logs_over_500_rows_are_pageable_and_exportable(client, session):
    session.add_all(
        [
            AuditLog(
                username="bulk_user",
                role="cashier",
                action="POS_ORDER",
                details=f"venta {i}",
                created_at="2026-12-19 10:00:00",
            )
            for i in range(505)
        ]
    )
    session.commit()

    page = client.get(
        "/api/audit-logs",
        params={"q": "bulk_user", "skip": 500, "limit": 10},
    ).json()
    assert page["total"] == 505
    assert len(page["data"]) == 5

    res = client.get(
        "/api/export/audit-logs",
        params={"format": "csv", "lang": "es", "q": "bulk_user"},
    )
    assert res.status_code == 200, res.text
    rows = list(csv.reader(io.StringIO(res.content.decode("utf-8-sig"))))
    assert len(rows) == 506  # 表头 + 505 条


def test_settings_update_records_full_before_after_snapshot(client, session):
    payload = {
        "company_name": "Nueva Empresa",
        "rif": "J-99999999-9",
        "address": "Calle 2",
        "phone": "+58 400-1111111",
        "issuer_phone": "+58 400-2222222",
        "email": "nueva@empresa.com",
        "purchase_price_alert_pct": 12.5,
        "purchase_price_admin_pct": 33.0,
        "fiscal_mode_enabled": False,
        "cash_control_mode": "simple",
    }
    res = client.post("/api/settings", json=payload)
    assert res.status_code == 200, res.text

    session.expire_all()
    log = session.exec(
        select(AuditLog)
        .where(AuditLog.action == "UPDATE_SETTINGS")
        .order_by(AuditLog.id.desc())
    ).first()
    before = json.loads(log.before_json)
    after = json.loads(log.after_json)
    assert after["company_name"] == "Nueva Empresa"
    assert after["rif"] == "J-99999999-9"
    assert after["purchase_price_alert_pct"] == 12.5
    assert after["purchase_price_admin_pct"] == 33.0
    assert before["fiscal_mode_enabled"] is True
    assert after["fiscal_mode_enabled"] is False
    assert before["cash_control_mode"] == "strict"
    assert after["cash_control_mode"] == "simple"
    assert "strict -> simple" in log.details
    assert log.ip_address

    # 第二次只改 RIF：快照只包含真正变化的字段
    second_payload = {**payload, "rif": "J-00000000-1"}
    res2 = client.post("/api/settings", json=second_payload)
    assert res2.status_code == 200, res2.text
    session.expire_all()
    log2 = session.exec(
        select(AuditLog)
        .where(AuditLog.action == "UPDATE_SETTINGS")
        .order_by(AuditLog.id.desc())
    ).first()
    assert json.loads(log2.before_json) == {"rif": "J-99999999-9"}
    assert json.loads(log2.after_json) == {"rif": "J-00000000-1"}


def test_login_failure_and_lockout_are_audited(real_auth_client, session):
    username = "audit_lock_user"
    login_limiter.reset(f"testclient|{username}")
    try:
        for _ in range(5):
            r = real_auth_client.post(
                "/api/auth/login",
                json={"username": username, "password": "wrong-pass-123"},
            )
            assert r.status_code == 401
        locked = real_auth_client.post(
            "/api/auth/login",
            json={"username": username, "password": "wrong-pass-123"},
        )
        assert locked.status_code == 429
    finally:
        login_limiter.reset(f"testclient|{username}")

    session.expire_all()
    logs = session.exec(
        select(AuditLog).where(AuditLog.username == username)
    ).all()
    actions = [row.action for row in logs]
    assert actions.count("LOGIN_FAILED") == 5
    assert actions.count("LOGIN_LOCKED") == 1
    assert all(row.ip_address for row in logs)
    assert all("wrong-pass-123" not in (row.details or "") for row in logs)


def test_login_success_and_logout_are_audited(real_auth_client, session):
    username = "audit_login_logout_user"
    login_limiter.reset(f"testclient|{username}")
    staff = StaffUser(
        username=username,
        password_hash=hash_password("GoodPass123"),
        role="cashier",
        permissions_json="[]",
    )
    session.add(staff)
    session.commit()

    login_res = real_auth_client.post(
        "/api/auth/login",
        json={"username": username, "password": "GoodPass123"},
    )
    assert login_res.status_code == 200, login_res.text
    token = login_res.json()["access_token"]

    unauth_logout = real_auth_client.post("/api/auth/logout")
    assert unauth_logout.status_code == 401

    logout_res = real_auth_client.post(
        "/api/auth/logout",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert logout_res.status_code == 200, logout_res.text
    assert logout_res.json() == {"ok": True}

    session.expire_all()
    logs = session.exec(
        select(AuditLog)
        .where(AuditLog.username == username)
        .order_by(AuditLog.id.asc())
    ).all()
    actions = [row.action for row in logs]
    assert "LOGIN_SUCCESS" in actions
    assert "LOGOUT" in actions
    assert all(row.ip_address for row in logs)
    assert all("GoodPass123" not in (row.details or "") for row in logs)


def test_superadmin_non_local_login_denied_is_audited(
    real_auth_client, session, monkeypatch
):
    monkeypatch.setattr(auth_router, "_is_local_setup_request", lambda request: False)
    login_limiter.reset(f"testclient|{SUPERADMIN_USERNAME.lower()}")
    su = AdminUser(
        username=SUPERADMIN_USERNAME,
        password_hash=hash_password("super-pass-123"),
        role="super_admin",
    )
    session.add(su)
    session.commit()

    r = real_auth_client.post(
        "/api/auth/login",
        json={"username": SUPERADMIN_USERNAME, "password": "super-pass-123"},
    )
    assert r.status_code == 403

    session.expire_all()
    log = session.exec(
        select(AuditLog)
        .where(AuditLog.action == "LOGIN_SUPERADMIN_DENIED")
        .order_by(AuditLog.id.desc())
    ).first()
    assert log is not None
    assert log.username == SUPERADMIN_USERNAME
    assert log.role == "super_admin"
    assert log.ip_address
    assert "super-pass-123" not in (log.details or "")


def test_reset_admin_password_is_audited(real_auth_client, session):
    reset_pin_limiter.reset("reset|testclient")
    admin = AdminUser(
        username=DEFAULT_ADMIN_USERNAME,
        password_hash=hash_password("old-pass-123"),
        role="super_admin",
    )
    session.add(admin)
    session.commit()

    r = real_auth_client.post(
        "/api/auth/reset-admin", json={"security_pin": MASTER_SECURITY_PIN}
    )
    assert r.status_code == 200, r.text

    session.expire_all()
    log = session.exec(
        select(AuditLog)
        .where(AuditLog.action == "RESET_ADMIN_PASSWORD")
        .order_by(AuditLog.id.desc())
    ).first()
    assert log is not None
    assert DEFAULT_ADMIN_USERNAME in log.details
    assert log.ip_address
    assert "(actualizada)" in (log.after_json or "")
    assert "old-pass-123" not in (log.details or "") + (log.after_json or "")


def test_change_password_is_audited(real_auth_client, session):
    staff = StaffUser(
        username="pwd_audit_user",
        password_hash=hash_password("OldPass123"),
        role="cashier",
        permissions_json="[]",
    )
    session.add(staff)
    session.commit()

    login = real_auth_client.post(
        "/api/auth/login",
        json={"username": "pwd_audit_user", "password": "OldPass123"},
    )
    assert login.status_code == 200, login.text
    token = login.json()["access_token"]

    r = real_auth_client.put(
        "/api/auth/password",
        headers={"Authorization": f"Bearer {token}"},
        json={"old_password": "OldPass123", "new_password": "NewPass123"},
    )
    assert r.status_code == 200, r.text

    session.expire_all()
    log = session.exec(
        select(AuditLog)
        .where(AuditLog.action == "CHANGE_PASSWORD")
        .order_by(AuditLog.id.desc())
    ).first()
    assert log is not None
    assert log.username == "pwd_audit_user"
    assert log.ip_address
    serialized = (log.details or "") + (log.before_json or "") + (log.after_json or "")
    assert "NewPass123" not in serialized
    assert "OldPass123" not in serialized


def test_setup_admin_is_audited(real_auth_client, session, monkeypatch, tmp_path):
    marker = tmp_path / "setup.marker"
    marker.write_text("1")
    monkeypatch.setattr(auth_router, "SETUP_MARKER", marker)
    monkeypatch.setattr(auth_router, "_is_local_setup_request", lambda request: True)

    r = real_auth_client.post(
        "/api/auth/setup",
        json={"username": "owner", "password": "OwnerPass123"},
    )
    assert r.status_code == 200, r.text

    session.expire_all()
    log = session.exec(
        select(AuditLog)
        .where(AuditLog.action == "SETUP_ADMIN")
        .order_by(AuditLog.id.desc())
    ).first()
    assert log is not None
    assert log.username == "owner"
    assert log.role == "super_admin"
    assert log.ip_address
    assert "OwnerPass123" not in (log.details or "")


def test_audit_export_logs_trace_sanitizes_csv_and_applies_filters(client, session):
    session.add_all(
        [
            AuditLog(
                username="=cmd",
                role="admin",
                action="UPDATE_SETTINGS",
                details="+SUM(A1:A2) @x",
                ip_address="10.0.0.9",
                created_at="2026-12-19 10:00:00",
            ),
            AuditLog(
                username="normal",
                role="cashier",
                action="POS_ORDER",
                details="venta normal",
                ip_address="10.0.0.10",
                created_at="2026-12-19 10:00:01",
            ),
        ]
    )
    session.commit()

    res = client.get(
        "/api/export/audit-logs",
        params={"format": "csv", "lang": "es", "action": "UPDATE_SETTINGS"},
    )
    assert res.status_code == 200, res.text
    rows = list(csv.reader(io.StringIO(res.content.decode("utf-8-sig"))))
    header = rows[0]
    assert "IP" in header
    assert len(rows) == 2  # 表头 + 过滤后的目标日志；不包含其它动作
    data = rows[1]
    assert data[header.index("Usuario")] == "'=cmd"
    assert data[header.index("Detalle")] == "'+SUM(A1:A2) @x"
    assert data[header.index("IP")] == "10.0.0.9"

    session.expire_all()
    export_log = session.exec(
        select(AuditLog)
        .where(AuditLog.action == "EXPORT_AUDIT_LOGS")
        .order_by(AuditLog.id.desc())
    ).first()
    assert export_log is not None
    assert export_log.ip_address
    assert "action=UPDATE_SETTINGS" in export_log.details


def test_audit_created_at_index_migration(tmp_path):
    import os
    import sqlite3
    import subprocess
    import sys
    from pathlib import Path

    root = Path(__file__).resolve().parents[1]
    db_path = tmp_path / "audit-index.db"
    url = f"sqlite:///{db_path}"
    env = {
        **os.environ,
        "TK_DATABASE_URL": url,
        "TK_AUTO_CREATE_TABLES": "0",
    }

    def alembic(*args):
        return subprocess.run(
            [sys.executable, "-m", "alembic", *args],
            cwd=str(root),
            env=env,
            capture_output=True,
            text=True,
            timeout=240,
        )

    res = alembic("upgrade", "c2e4f6a8b9d1")
    assert res.returncode == 0, res.stdout[-1500:] + res.stderr[-1500:]
    conn = sqlite3.connect(str(db_path))
    names = {row[1] for row in conn.execute("PRAGMA index_list('auditlog')")}
    assert "ix_auditlog_created_at" not in names
    conn.close()

    res = alembic("upgrade", "head")
    assert res.returncode == 0, res.stdout[-1500:] + res.stderr[-1500:]
    conn = sqlite3.connect(str(db_path))
    names = {row[1] for row in conn.execute("PRAGMA index_list('auditlog')")}
    assert "ix_auditlog_created_at" in names
    conn.close()

    res = alembic("downgrade", "c2e4f6a8b9d1")
    assert res.returncode == 0, res.stdout[-1500:] + res.stderr[-1500:]
    conn = sqlite3.connect(str(db_path))
    names = {row[1] for row in conn.execute("PRAGMA index_list('auditlog')")}
    assert "ix_auditlog_created_at" not in names
    conn.close()
