import zipfile
from pathlib import Path

import app.services.backup as backup


def test_encryption_failure_deletes_plaintext_and_marks_failure(tmp_path, monkeypatch):
    monkeypatch.setattr(backup, "BACKUP_DIR", str(tmp_path))
    monkeypatch.setattr(backup, "_pg_dump_bin", lambda: "pg_dump")

    def fake_run(cmd, **kwargs):
        path = Path(cmd[cmd.index("-f") + 1])
        path.write_bytes(b"sql-dump")
        return None

    def fake_zip(sql_path, zip_path):
        with zipfile.ZipFile(zip_path, "w") as zf:
            zf.writestr("database.sql", b"sql-dump")

    def fail_encrypt(src, dst):
        raise RuntimeError("密钥不可用")

    monkeypatch.setattr(backup.subprocess, "run", fake_run)
    monkeypatch.setattr(backup, "_zip_backup", fake_zip)
    monkeypatch.setattr(backup, "encrypt_file", fail_encrypt)

    ok = backup._perform_backup_locked()

    assert ok is False
    assert backup.get_backup_state()["last_success"] is False
    assert not list(tmp_path.glob("backup_*.zip"))
    assert not list(tmp_path.glob("backup_*.sql"))
    assert not list(tmp_path.glob("backup_*.zip.enc"))
