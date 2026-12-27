"""一键诊断包：脱敏、日志截尾、清单与鉴权审计。"""
from __future__ import annotations

import io
import json
import zipfile
from datetime import datetime

import pytest
from sqlmodel import select

from app import __version__, config as app_config
from app.models import AuditLog
from app.routers import system as system_router
from app.services.diagnostics import (
    MAX_LOG_FILE_BYTES,
    build_diagnostics_zip,
    redact_env,
    redact_url,
)


def test_redact_env_masks_secrets_and_url_credentials():
    raw = "\n".join([
        "TK_BIND_HOST=0.0.0.0",
        "TK_PORT=8000",
        "DATABASE_URL=postgresql+psycopg://nova:s3cr3t@127.0.0.1:5432/novadb",
        "TK_JWT_SECRET=abc123",
        "TK_SUPERADMIN_PASSWORD=hunter2",
        "TK_BACKUP_KEY=deadbeef",
        "TK_LICENSE_SIGN_KEY=-----BEGIN KEY-----",
        "# comment line",
        "",
    ])
    out = redact_env(raw)
    assert "TK_BIND_HOST=0.0.0.0" in out
    assert "TK_PORT=8000" in out
    assert "s3cr3t" not in out
    assert "postgresql+psycopg://***@127.0.0.1:5432/novadb" in out
    assert "abc123" not in out
    assert "hunter2" not in out
    assert "deadbeef" not in out
    assert "BEGIN KEY" not in out
    assert "# comment line" in out


def test_redact_url_keeps_host_and_db():
    assert redact_url("postgresql://u:p@10.0.0.5:5432/pos") == "postgresql://***@10.0.0.5:5432/pos"
    assert redact_url("postgresql://u:p@db.local/pos?sslmode=require") == "postgresql://***@db.local/pos"
    assert redact_url("not-a-url") == "not-a-url"


def _make_base(tmp_path):
    (tmp_path / "logs").mkdir()
    (tmp_path / "print-agent").mkdir()
    (tmp_path / ".env").write_text(
        "TK_JWT_SECRET=topsecret\nTK_PORT=8000\n", encoding="utf-8"
    )
    (tmp_path / "logs" / "backend.log").write_text("line-1\nline-2\n", encoding="utf-8")
    (tmp_path / "logs" / "post_install.log").write_text("install ok\n", encoding="utf-8")
    (tmp_path / "print-agent" / "agent.log").write_text("agent started\n", encoding="utf-8")
    (tmp_path / "desktop_lock.json").write_text('{"block_zoom": true}', encoding="utf-8")
    return tmp_path


def test_bundle_contains_redacted_env_logs_and_manifest(tmp_path):
    base = _make_base(tmp_path)
    data, filename = build_diagnostics_zip(
        base, build_date="2026-12-26", now=datetime(2026, 12, 26, 9, 30, 0),
        include_printers=False,
    )
    assert filename == f"NOVA-diagnostics-{__version__}-20261226-093000.zip"

    zf = zipfile.ZipFile(io.BytesIO(data))
    names = set(zf.namelist())
    assert "manifest.json" in names
    assert "env.redacted.txt" in names
    assert "logs/backend.log" in names
    assert "logs/post_install.log" in names
    assert "print-agent/agent.log" in names
    assert "config/desktop_lock.json" in names

    env_out = zf.read("env.redacted.txt").decode("utf-8")
    assert "topsecret" not in env_out
    assert "TK_JWT_SECRET=***" in env_out
    assert "TK_PORT=8000" in env_out

    manifest = json.loads(zf.read("manifest.json"))
    assert manifest["app_version"] == __version__
    assert manifest["build_date"] == "2026-12-26"
    assert manifest["has_env"] is True
    assert {item["path"] for item in manifest["logs"]} >= {
        "logs/backend.log", "logs/post_install.log", "print-agent/agent.log",
    }


def test_large_log_is_truncated_to_tail(tmp_path):
    base = tmp_path
    (base / "logs").mkdir()
    payload = ("OLD-MARKER\n" + "x" * (MAX_LOG_FILE_BYTES + 4096) + "\nNEW-MARKER\n").encode()
    (base / "logs" / "backend.log").write_bytes(payload)

    data, _ = build_diagnostics_zip(base, include_printers=False)
    zf = zipfile.ZipFile(io.BytesIO(data))
    raw = zf.read("logs/backend.log")
    assert b"NEW-MARKER" in raw
    assert b"OLD-MARKER" not in raw
    assert len(raw) <= MAX_LOG_FILE_BYTES + 200
    manifest = json.loads(zf.read("manifest.json"))
    entry = next(i for i in manifest["logs"] if i["path"] == "logs/backend.log")
    assert entry["truncated"] is True


def test_missing_dirs_still_produce_valid_bundle(tmp_path):
    data, _ = build_diagnostics_zip(tmp_path, include_printers=False)
    zf = zipfile.ZipFile(io.BytesIO(data))
    assert "manifest.json" in zf.namelist()
    assert json.loads(zf.read("manifest.json"))["has_env"] is False


def test_endpoint_streams_zip_and_writes_audit(client, session, tmp_path, monkeypatch):
    base = _make_base(tmp_path)
    monkeypatch.setattr(app_config, "BASE_DIR", base)

    res = client.get("/api/system/diagnostics")
    assert res.status_code == 200, res.text
    assert res.headers["content-type"] == "application/zip"
    assert "NOVA-diagnostics-" in res.headers["content-disposition"]
    zf = zipfile.ZipFile(io.BytesIO(res.content))
    assert "manifest.json" in zf.namelist()
    assert "topsecret" not in zf.read("env.redacted.txt").decode("utf-8")

    logs = session.exec(
        select(AuditLog).where(AuditLog.action == "DIAGNOSTICS_EXPORT")
    ).all()
    assert len(logs) == 1
    assert logs[0].username == "test_bot"


def test_endpoint_requires_db_maintenance_permission(client, monkeypatch):
    from app.deps import Actor, get_current_actor
    from app.main import app

    monkeypatch.setattr(app_config, "BASE_DIR", __import__("pathlib").Path("/nonexistent"))
    app.dependency_overrides[get_current_actor] = lambda: Actor(
        username="cashier", role="cashier", permissions=["pos:access"]
    )
    try:
        res = client.get("/api/system/diagnostics")
        assert res.status_code == 403
    finally:
        app.dependency_overrides.pop(get_current_actor, None)