"""云端只读镜像部署脚本与门店配置模板的静态守卫。"""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CLOUD = ROOT / "deploy/cloud"


def test_store_sync_template_uses_real_database_role():
    text = (CLOUD / "sync.env.example.ps1").read_text(encoding="utf-8")
    assert '$DbName = "tos_erp"' in text
    assert '$DbUser = "tos_erp"' in text
    assert '$DbUser = "tos"' not in text


def test_store_sync_push_does_not_fail_snapshot_when_image_sync_fails():
    text = (CLOUD / "sync_push.ps1").read_text(encoding="utf-8")
    block = text[text.index("if ($RcloneRemote)") : text.index("} else {", text.index("if ($RcloneRemote)"))]
    assert "try {" in block and "catch {" in block
    assert "数据库快照已成功" in block


def test_both_installers_generate_and_preserve_mobile_sync_token():
    for rel in ("deploy/post_install.bat", "deploy/install_all.bat"):
        text = (ROOT / rel).read_text(encoding="utf-8")
        assert 'set "MOBILE_SYNC_TOKEN=' in text, rel
        assert 'TK_MOBILE_SYNC_TOKEN=!MOBILE_SYNC_TOKEN!' in text, rel
        assert 'mobile_sync_token.txt' in text, rel
        assert "OLD_MOBILE" in text, rel
        assert 'if defined OLD_MOBILE set "MOBILE_SYNC_TOKEN=!OLD_MOBILE!"' in text, rel


def test_cloud_shell_scripts_parse():
    bash = shutil.which("bash")
    if not bash:
        return
    for rel in ("deploy/cloud/receive_snapshot.sh", "deploy/cloud/install_mirror_server.sh"):
        res = subprocess.run([bash, "-n", str(ROOT / rel)], capture_output=True, text=True)
        assert res.returncode == 0, f"{rel}: {res.stderr}"


def test_cloud_service_sudoers_and_env_templates_are_aligned():
    sudoers = (CLOUD / "nova-pos-sync.sudoers").read_text(encoding="utf-8")
    assert "/usr/bin/systemctl stop tos-mirror-api" in sudoers
    assert "/usr/bin/systemctl start tos-mirror-api" in sudoers
    assert "NOPASSWD" in sudoers

    service = (CLOUD / "tos-mirror-api.service").read_text(encoding="utf-8")
    assert "EnvironmentFile=/etc/nova-pos/mirror.env" in service
    assert "--host 127.0.0.1 --port 8001" in service
    assert "ReadWritePaths=/var/lib/tos" in service

    env = (CLOUD / "mirror.env.example").read_text(encoding="utf-8")
    for key in (
        "TK_DEPLOY_MODE=mirror",
        "TK_DATABASE_URL=postgresql+psycopg://tos_ro:",
        "TK_AUTH_DATABASE_URL=sqlite:////var/lib/tos/auth.db",
        "TK_SYNC_STATE_FILE=/var/lib/tos/sync_state.json",
        "TK_UPLOAD_DIR=/srv/tos-sync/uploads",
        "TK_MOBILE_DB_PATH=/var/lib/tos/mobile_payments.db",
        "TK_MOBILE_SYNC_TOKEN=",
    ):
        assert key in env, key

    receive = (CLOUD / "receive_snapshot.sh").read_text(encoding="utf-8")
    assert "psql -d postgres -v ON_ERROR_STOP=1 -c \"ALTER DATABASE \\\"$DB_NAME\\\" RENAME TO \\\"$PREV_DB\\\";\"" in receive
    assert "GRANT SELECT ON ALL TABLES IN SCHEMA public" in receive
