import io
from unittest.mock import MagicMock

from fastapi import HTTPException
import pytest
from sqlmodel import select

from app.deps import Actor
from app.models import AuditLog
from app.routers import backup as backup_router
from app.routers import license as license_router
from app.routers import settings as settings_router


def _admin_actor():
    return Actor(
        username="admin",
        role="admin",
        permissions=["db:maintenance", "users:manage", "settings:manage"],
    )


def test_backup_upload_restore_no_audit_on_409(session, monkeypatch):
    monkeypatch.setattr(backup_router, "start_restore_async", lambda *a, **kw: False)

    upload = MagicMock()
    upload.filename = "backup_test.zip"
    chunks = [b"PK\x03\x04dummy", b""]

    async def fake_read(_size):
        return chunks.pop(0)

    upload.read = fake_read

    import asyncio

    with pytest.raises(HTTPException) as exc_info:
        asyncio.run(
            backup_router.upload_restore_backup(
                file=upload,
                actor=_admin_actor(),
                session=session,
            )
        )
    assert exc_info.value.status_code == 409
    logs = session.exec(
        select(AuditLog).where(AuditLog.action == "BACKUP_RESTORE_UPLOAD")
    ).all()
    assert logs == []


def test_backup_upload_restore_logs_audit_on_success(session, monkeypatch):
    created = {}

    def fake_start(path, source_label=""):
        created["path"] = path
        created["label"] = source_label
        return True

    monkeypatch.setattr(backup_router, "start_restore_async", fake_start)

    upload = MagicMock()
    upload.filename = "backup_ok.zip"
    chunks = [b"PK\x03\x04dummy", b""]

    async def fake_read(_size):
        return chunks.pop(0)

    upload.read = fake_read

    import asyncio
    import os

    try:
        res = asyncio.run(
            backup_router.upload_restore_backup(
                file=upload,
                actor=_admin_actor(),
                session=session,
            )
        )
        assert res["status"] == "success"
        logs = session.exec(
            select(AuditLog).where(AuditLog.action == "BACKUP_RESTORE_UPLOAD")
        ).all()
        assert len(logs) == 1
        assert "backup_ok.zip" in logs[0].details
    finally:
        if created.get("path") and os.path.exists(created["path"]):
            os.remove(created["path"])


def test_backup_restore_no_audit_on_409(session, tmp_path, monkeypatch):
    backup_file = tmp_path / "backup_existing.zip"
    backup_file.write_bytes(b"PK\x03\x04dummy")
    monkeypatch.setattr(backup_router, "BACKUP_DIR", str(tmp_path))
    monkeypatch.setattr(backup_router, "start_restore_async", lambda *a, **kw: False)

    with pytest.raises(HTTPException) as exc_info:
        backup_router.restore_backup(
            filename="backup_existing.zip",
            actor=_admin_actor(),
            session=session,
        )
    assert exc_info.value.status_code == 409
    logs = session.exec(
        select(AuditLog).where(AuditLog.action == "BACKUP_RESTORE")
    ).all()
    assert logs == []


def test_backup_restore_logs_audit_on_success(session, tmp_path, monkeypatch):
    import os

    created = {}
    backup_file = tmp_path / "backup_existing.zip"
    backup_file.write_bytes(b"PK\x03\x04dummy")
    monkeypatch.setattr(backup_router, "BACKUP_DIR", str(tmp_path))

    def fake_start(path, source_label=""):
        created["path"] = path
        return True

    monkeypatch.setattr(backup_router, "start_restore_async", fake_start)

    try:
        res = backup_router.restore_backup(
            filename="backup_existing.zip",
            actor=_admin_actor(),
            session=session,
        )
        assert res["status"] == "success"
        logs = session.exec(
            select(AuditLog).where(AuditLog.action == "BACKUP_RESTORE")
        ).all()
        assert len(logs) == 1
        assert "backup_existing.zip" in logs[0].details
    finally:
        if created.get("path") and os.path.exists(created["path"]):
            os.remove(created["path"])


def test_license_activate_writes_audit_log(session, monkeypatch):
    monkeypatch.setattr(
        license_router.license_state,
        "activate_document",
        lambda doc: {"status": "valid", "edition": "pro"},
    )
    doc = license_router.LicenseDocument(payload={"edition": "pro"}, signature="sig")
    res = license_router.activate_license(
        document=doc,
        actor=_admin_actor(),
        session=session,
    )
    assert res["trial"] is False
    logs = session.exec(
        select(AuditLog).where(AuditLog.action == "LICENSE_ACTIVATE")
    ).all()
    assert len(logs) == 1
    assert "pro" in logs[0].details


def test_logo_magic_byte_validation(session, tmp_path, monkeypatch):
    assert settings_router._matches_logo_magic(".png", b"\x89PNG\r\n\x1a\n12345678") is True
    assert settings_router._matches_logo_magic(".jpg", b"\xff\xd8\xff\xe01234") is True
    assert settings_router._matches_logo_magic(".jpeg", b"\xff\xd8\xff\xe11234") is True
    assert settings_router._matches_logo_magic(".webp", b"RIFF1234WEBPvp8 ") is True
    assert settings_router._matches_logo_magic(".png", b"not-a-png-at-all") is False
    assert settings_router._matches_logo_magic(".webp", b"RIFF1234WAVEfmt ") is False

    upload_dir = tmp_path / "uploads"
    monkeypatch.setattr(settings_router, "UPLOAD_DIR", str(upload_dir))
    fake_upload = MagicMock()
    fake_upload.filename = "evil.png"
    fake_upload.file = io.BytesIO(b"<html>not an image</html>")

    with pytest.raises(HTTPException) as exc_info:
        settings_router.upload_logo(
            file=fake_upload,
            session=session,
            actor=_admin_actor(),
        )
    assert exc_info.value.status_code == 400
    assert list(upload_dir.iterdir()) == []
