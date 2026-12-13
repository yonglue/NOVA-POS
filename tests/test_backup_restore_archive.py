from pathlib import Path
import shutil
import zipfile

from app.services.db_restore import _extract_archive


ROOT = Path(__file__).resolve().parents[1]


def test_app_restore_archive_finds_database_sql_and_uploads(tmp_path):
    archive = tmp_path / "backup.zip"
    with zipfile.ZipFile(archive, "w") as zf:
        zf.writestr("database.sql", "SELECT 1;\n")
        zf.writestr("uploads/logo.png", b"png-bytes")

    sql_path, uploads_dir, temp_dir = _extract_archive(str(archive))
    try:
        assert Path(sql_path).name == "database.sql"
        assert Path(sql_path).read_text() == "SELECT 1;\n"
        assert uploads_dir is not None
        assert (Path(uploads_dir) / "logo.png").read_bytes() == b"png-bytes"
    finally:
        shutil.rmtree(temp_dir, ignore_errors=True)


def test_daily_backup_emits_restore_compatible_zip():
    script = (ROOT / "deploy" / "backup_daily.bat").read_text()
    assert "-Fp" in script
    assert "database.sql" in script
    assert "uploads" in script
    assert "Compress-Archive" in script


def test_upgrade_installer_requires_pre_upgrade_sql_snapshot():
    post_install = (ROOT / "deploy" / "post_install.bat").read_text()
    pre_upgrade = (ROOT / "deploy" / "backup_pre_upgrade.ps1").read_text()
    assert "backup_pre_upgrade.ps1" in post_install
    assert "pg_dump" in pre_upgrade
    assert "database.sql" in pre_upgrade
    assert "uploads" in pre_upgrade
