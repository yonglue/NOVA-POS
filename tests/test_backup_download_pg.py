"""HTTP 层：/api/backup/download 走 pg_dump 路径。

subprocess 不真跑：monkeypatch perform_backup 与 BACKUP_DIR。
"""

import app.services.backup as backup_module


def test_backup_download_success(monkeypatch, concurrent_client, tmp_path):
    fake_bk = tmp_path / "backups"
    fake_bk.mkdir()
    fake_enc = fake_bk / "backup_20261107_120000.zip.enc"
    fake_enc.write_bytes(b"encrypted-backup-payload")

    monkeypatch.setattr(backup_module, "BACKUP_DIR", str(fake_bk))
    monkeypatch.setattr(backup_module, "perform_backup", lambda: True)

    r = concurrent_client.get("/api/backup/download")
    assert r.status_code == 200
    assert r.content == b"encrypted-backup-payload"
    assert "backup_20261107_120000.zip.enc" in r.headers.get("content-disposition", "")


def test_backup_download_pg_dump_fail(monkeypatch, concurrent_client):
    monkeypatch.setattr(backup_module, "perform_backup", lambda: False)
    r = concurrent_client.get("/api/backup/download")
    assert r.status_code == 500


def test_backup_download_no_files(monkeypatch, concurrent_client, tmp_path):
    fake_bk = tmp_path / "empty_backups"
    fake_bk.mkdir()
    monkeypatch.setattr(backup_module, "BACKUP_DIR", str(fake_bk))
    monkeypatch.setattr(backup_module, "perform_backup", lambda: True)
    r = concurrent_client.get("/api/backup/download")
    assert r.status_code == 500
