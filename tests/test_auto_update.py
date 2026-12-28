"""应用内自动更新：资源挑选、SHA256 校验、静默安装参数、计划任务与端点守卫。"""
from __future__ import annotations

import hashlib
import json
import time
from pathlib import Path
from types import SimpleNamespace

import pytest
from sqlmodel import select

from app import config as app_config
from app.models import AuditLog
from app.services import auto_update as au
from app.services import update_check as uc

ROOT = Path(__file__).resolve().parents[1]


def _wait_done(timeout: float = 5.0) -> dict:
    deadline = time.time() + timeout
    while time.time() < deadline:
        state = au.get_job_state()
        if state["phase"] not in {"downloading", "verifying"}:
            return state
        time.sleep(0.01)
    raise AssertionError(f"download did not finish: {au.get_job_state()}")


class _FakeResponse:
    def __init__(self, payload: bytes, chunk: int = 1 << 20):
        self._payload = payload
        self._chunk = chunk
        self._pos = 0
        self.headers = {"Content-Length": str(len(payload))}

    def read(self, n: int = -1) -> bytes:
        step = self._chunk if n is None or n < 0 else min(n, self._chunk)
        data = self._payload[self._pos:self._pos + step]
        self._pos += len(data)
        return data

    def close(self) -> None:
        pass


def _opener(routes: dict[str, bytes]):
    def _open(url: str):
        if url not in routes:
            raise RuntimeError(f"404 {url}")
        return _FakeResponse(routes[url])

    return _open


def _assets(version: str = "4.13.0"):
    return [
        {"name": f"NovaPOS_Setup_{version}.exe", "url": "https://example.test/setup.exe", "size": 10},
        {"name": "SHA256SUMS.txt", "url": "https://example.test/SHA256SUMS.txt", "size": 80},
    ]


@pytest.fixture(autouse=True)
def _reset_auto_update():
    au.reset_job()
    yield
    au.reset_job()


# ---------------------------------------------------------------------------
# 资源挑选与校验
# ---------------------------------------------------------------------------


def test_select_release_assets_requires_matching_installer_and_checksums():
    picked = au.select_release_assets(_assets(), "4.13.0")
    assert picked is not None
    assert picked["installer"]["name"] == "NovaPOS_Setup_4.13.0.exe"
    assert picked["installer"]["version"] == "4.13.0"
    assert picked["checksums_url"] == "https://example.test/SHA256SUMS.txt"

    # 版本不匹配不选
    assert au.select_release_assets(_assets("4.13.0"), "4.14.0") is None
    # 缺 SHA256SUMS.txt 不提供自动安装
    no_sums = [a for a in _assets() if a["name"] != "SHA256SUMS.txt"]
    assert au.select_release_assets(no_sums, "4.13.0") is None
    # 兼容 GitHub 原始字段
    raw = [{"name": "NovaPOS_Setup_4.13.0.exe", "browser_download_url": "https://x.test/a.exe", "size": 1},
           {"name": "SHA256SUMS.txt", "browser_download_url": "https://x.test/s.txt"}]
    assert au.select_release_assets(raw, "4.13.0")["installer"]["url"] == "https://x.test/a.exe"


def test_parse_checksums_and_expected_sha256():
    digest = "a" * 64
    text = f"{digest}  NovaPOS_Setup_4.13.0.exe\n{'b'*64} *other.bin\n# comment\ngarbage\n"
    parsed = au.parse_checksums(text)
    assert parsed["NovaPOS_Setup_4.13.0.exe"] == digest
    assert parsed["other.bin"] == "b" * 64
    assert au.expected_sha256(text, "NovaPOS_Setup_4.13.0.exe") == digest
    with pytest.raises(au.UpdateError) as exc:
        au.expected_sha256(text, "missing.exe")
    assert exc.value.code == "checksum_missing"


def test_update_check_parses_assets_and_marks_installer_available(client, monkeypatch):
    feed = {
        "tag_name": "v4.13.0",
        "html_url": "https://github.com/yonglue/NOVA-POS/releases/tag/v4.13.0",
        "body": "notes",
        "assets": [
            {"name": "NovaPOS_Setup_4.13.0.exe", "browser_download_url": "https://x.test/setup.exe", "size": 431},
            {"name": "SHA256SUMS.txt", "browser_download_url": "https://x.test/SHA256SUMS.txt", "size": 90},
        ],
    }
    monkeypatch.setattr(uc, "check_for_update", lambda force=False: {
        "enabled": True, "current_version": "4.12.8", "latest_version": "4.13.0",
        "has_update": True, "release_url": feed["html_url"], "release_name": "",
        "published_at": "", "notes": "", "checked_at": "", "cached": False, "error": "",
        "assets": uc.parse_feed(feed)["assets"],
    })
    res = client.get("/api/system/update-check")
    assert res.status_code == 200
    data = res.json()
    assert data["installer_available"] is True
    assert data["assets"][0]["name"] == "NovaPOS_Setup_4.13.0.exe"


# ---------------------------------------------------------------------------
# 下载与校验
# ---------------------------------------------------------------------------


def test_download_file_writes_atomically_and_reports_progress(tmp_path):
    payload = b"0123456789abcdefghij"
    dest = tmp_path / "sub" / "installer.exe"
    seen: list[tuple[int, int]] = []
    done = au.download_file(
        "https://x.test/a.exe", dest,
        opener=_opener({"https://x.test/a.exe": payload}),
        progress=lambda d, t: seen.append((d, t)),
        chunk_size=4,
    )
    assert done == len(payload)
    assert dest.read_bytes() == payload
    assert not (tmp_path / "sub" / "installer.exe.part").exists()
    assert seen[-1] == (len(payload), len(payload))


def test_download_worker_verifies_sha256_and_becomes_ready(tmp_path):
    payload = b"installer-binary-payload"
    digest = hashlib.sha256(payload).hexdigest()
    routes = {
        "https://x.test/setup.exe": payload,
        "https://x.test/SHA256SUMS.txt": f"{digest}  NovaPOS_Setup_4.13.0.exe\n".encode(),
    }
    state = au.start_download(
        tmp_path,
        version="4.13.0",
        installer={"name": "NovaPOS_Setup_4.13.0.exe", "url": "https://x.test/setup.exe", "size": len(payload)},
        checksums_url="https://x.test/SHA256SUMS.txt",
        opener=_opener(routes),
        chunk_size=4,
    )
    assert state["phase"] == "downloading"
    final = _wait_done()
    assert final["phase"] == "ready", final
    assert final["sha256"] == digest
    assert final["percent"] == 100
    assert (tmp_path / "updates" / "NovaPOS_Setup_4.13.0.exe").read_bytes() == payload


def test_download_worker_rejects_checksum_mismatch_and_removes_file(tmp_path):
    routes = {
        "https://x.test/setup.exe": b"tampered",
        "https://x.test/SHA256SUMS.txt": f"{'0' * 64}  NovaPOS_Setup_4.13.0.exe\n".encode(),
    }
    au.start_download(
        tmp_path,
        version="4.13.0",
        installer={"name": "NovaPOS_Setup_4.13.0.exe", "url": "https://x.test/setup.exe", "size": 8},
        checksums_url="https://x.test/SHA256SUMS.txt",
        opener=_opener(routes),
        chunk_size=4,
    )
    final = _wait_done()
    assert final["phase"] == "error"
    assert final["error"] == "checksum_mismatch"
    assert not (tmp_path / "updates" / "NovaPOS_Setup_4.13.0.exe").exists()


def test_download_worker_reuses_existing_verified_file(tmp_path):
    payload = b"already-downloaded"
    digest = hashlib.sha256(payload).hexdigest()
    updates = tmp_path / "updates"
    updates.mkdir()
    (updates / "NovaPOS_Setup_4.13.0.exe").write_bytes(payload)
    routes = {
        "https://x.test/SHA256SUMS.txt": f"{digest}  NovaPOS_Setup_4.13.0.exe\n".encode(),
    }
    au.start_download(
        tmp_path,
        version="4.13.0",
        installer={"name": "NovaPOS_Setup_4.13.0.exe", "url": "https://x.test/never-called.exe", "size": len(payload)},
        checksums_url="https://x.test/SHA256SUMS.txt",
        opener=_opener(routes),  # 安装包 URL 未提供：若真去下载会报错
    )
    final = _wait_done()
    assert final["phase"] == "ready", final
    assert final["sha256"] == digest


def test_start_download_rejects_busy_while_running(tmp_path):
    with au._state_lock:
        au._state["phase"] = "downloading"
    with pytest.raises(au.UpdateError) as exc:
        au.start_download(
            tmp_path, version="4.13.0",
            installer={"name": "NovaPOS_Setup_4.13.0.exe", "url": "https://x.test/setup.exe", "size": 10},
            checksums_url="https://x.test/SHA256SUMS.txt",
        )
    assert exc.value.code == "busy"


# ---------------------------------------------------------------------------
# 打印角色识别与安装参数
# ---------------------------------------------------------------------------


def test_detect_print_role_variants(tmp_path):
    assert au.detect_print_role(tmp_path) == {"role": "none", "host": ""}

    (tmp_path / "print-agent").mkdir()
    (tmp_path / "print-agent" / "agent.config.json").write_text(
        json.dumps({"relayEnabled": True}), encoding="utf-8"
    )
    assert au.detect_print_role(tmp_path) == {"role": "host", "host": ""}

    (tmp_path / "print-agent" / "agent.config.json").write_text(
        json.dumps({"relayEnabled": False}), encoding="utf-8"
    )
    (tmp_path / "instance").mkdir()
    (tmp_path / "instance" / "print_diag.json").write_text(
        json.dumps({"role": "client", "hostAddress": "192.168.0.8"}), encoding="utf-8"
    )
    assert au.detect_print_role(tmp_path) == {"role": "client", "host": "192.168.0.8"}

    (tmp_path / "instance" / "print_diag.json").write_text(
        json.dumps({"role": "client", "hostAddress": "not-an-ip"}), encoding="utf-8"
    )
    with pytest.raises(au.UpdateError) as exc:
        au.detect_print_role(tmp_path)
    assert exc.value.code == "print_role_unknown"


def test_build_install_args_rules():
    args = au.build_install_args("s3cret!", "host")
    assert args == ["/VERYSILENT", "/SUPPRESSMSGBOXES", "/NORESTART", "/PGPASSWORD=s3cret!", "/ROLE=host"]
    client_args = au.build_install_args("pw", "client", "192.168.0.8")
    assert "/ROLE=client" in client_args and "/PRINTHOST=192.168.0.8" in client_args
    assert "/PRINTHOST" not in " ".join(au.build_install_args("pw", "none"))

    with pytest.raises(au.UpdateError) as exc:
        au.build_install_args("", "host")
    assert exc.value.code == "pg_password_missing"
    with pytest.raises(au.UpdateError) as exc:
        au.build_install_args('bad"quote', "host")
    assert exc.value.code == "pg_password_invalid"
    with pytest.raises(au.UpdateError) as exc:
        au.build_install_args("pw", "client", "bad")
    assert exc.value.code == "print_host_invalid"
    with pytest.raises(au.UpdateError) as exc:
        au.build_install_args("pw", "other")
    assert exc.value.code == "print_role_unknown"


def test_read_pg_super_password_reads_trimmed_file(tmp_path):
    (tmp_path / "instance").mkdir()
    assert au.read_pg_super_password(tmp_path) == ""
    (tmp_path / "instance" / "pg_super.txt").write_text("p@ss!word\n", encoding="utf-8")
    assert au.read_pg_super_password(tmp_path) == "p@ss!word"


def test_launch_silent_installer_builds_system_task_and_runs_it(tmp_path):
    calls: list[list[str]] = []

    def runner(cmd, **kwargs):
        calls.append(list(cmd))
        return SimpleNamespace(returncode=0, stdout="", stderr="")

    installer = tmp_path / "NovaPOS_Setup_4.13.0.exe"
    installer.write_bytes(b"x")
    args = au.build_install_args("pw", "host")
    au.launch_silent_installer(installer, args, runner=runner)

    assert [c[0] for c in calls] == ["schtasks", "schtasks", "schtasks"]
    assert calls[0][:4] == ["schtasks", "/Delete", "/TN", au.SCHEDULED_TASK_NAME]
    create = calls[1]
    assert create[:4] == ["schtasks", "/Create", "/TN", au.SCHEDULED_TASK_NAME]
    for flag in ("/RU", "SYSTEM", "/RL", "HIGHEST", "/Z", "/SC", "ONCE"):
        assert flag in create
    tr = create[create.index("/TR") + 1]
    assert tr.startswith(f'"{installer}"')
    assert "/VERYSILENT" in tr and "/PGPASSWORD=pw" in tr and "/ROLE=host" in tr
    assert len(tr) <= au._MAX_TASK_COMMAND
    assert calls[2] == ["schtasks", "/Run", "/TN", au.SCHEDULED_TASK_NAME]


def test_launch_silent_installer_raises_on_schtasks_failure(tmp_path):
    def runner(cmd, **kwargs):
        code = 1 if "/Create" in cmd else 0
        return SimpleNamespace(returncode=code, stdout="", stderr="Access denied")

    with pytest.raises(au.UpdateError) as exc:
        au.launch_silent_installer(
            tmp_path / "NovaPOS_Setup_4.13.0.exe", au.build_install_args("pw", "none"), runner=runner
        )
    assert exc.value.code == "schedule_failed"


# ---------------------------------------------------------------------------
# 安装流程状态机
# ---------------------------------------------------------------------------


def _prepare_ready(tmp_path) -> str:
    payload = b"installer-binary-payload"
    digest = hashlib.sha256(payload).hexdigest()
    routes = {
        "https://x.test/setup.exe": payload,
        "https://x.test/SHA256SUMS.txt": f"{digest}  NovaPOS_Setup_4.13.0.exe\n".encode(),
    }
    au.start_download(
        tmp_path, version="4.13.0",
        installer={"name": "NovaPOS_Setup_4.13.0.exe", "url": "https://x.test/setup.exe", "size": len(payload)},
        checksums_url="https://x.test/SHA256SUMS.txt",
        opener=_opener(routes), chunk_size=8,
    )
    final = _wait_done()
    assert final["phase"] == "ready"
    return digest


def test_install_update_requires_ready_and_uses_saved_pg_password(tmp_path):
    with pytest.raises(au.UpdateError) as exc:
        au.install_update(tmp_path)
    assert exc.value.code == "not_ready"

    _prepare_ready(tmp_path)
    (tmp_path / "instance").mkdir()
    (tmp_path / "instance" / "pg_super.txt").write_text("saved-pw", encoding="utf-8")

    launched: list[tuple[str, list[str]]] = []

    def launcher(path, args):
        launched.append((str(path), list(args)))

    state = au.install_update(tmp_path, launcher=launcher)
    assert state["phase"] == "installing"
    assert len(launched) == 1
    path, args = launched[0]
    assert path.endswith("NovaPOS_Setup_4.13.0.exe")
    assert "/PGPASSWORD=saved-pw" in args and "/ROLE=none" in args

    # 安装中再次调用被拒
    with pytest.raises(au.UpdateError) as exc:
        au.install_update(tmp_path, launcher=launcher)
    assert exc.value.code == "busy"


def test_install_update_asks_password_when_missing_and_accepts_override(tmp_path):
    _prepare_ready(tmp_path)
    with pytest.raises(au.UpdateError) as exc:
        au.install_update(tmp_path, launcher=lambda p, a: None)
    assert exc.value.code == "pg_password_missing"

    launched: list[list[str]] = []
    au.install_update(tmp_path, postgres_password="typed-pw", launcher=lambda p, a: launched.append(a))
    assert "/PGPASSWORD=typed-pw" in launched[0]


def test_install_update_stale_installing_state_becomes_retryable(tmp_path):
    _prepare_ready(tmp_path)
    au.install_update(tmp_path, postgres_password="pw", launcher=lambda p, a: None)
    with au._state_lock:
        au._state["_updated_ts"] = time.time() - au.STALE_INSTALL_SECONDS - 1
    assert au.get_job_state()["phase"] == "ready"
    # 超时后可以再次安装
    state = au.install_update(tmp_path, postgres_password="pw", launcher=lambda p, a: None)
    assert state["phase"] == "installing"


# ---------------------------------------------------------------------------
# 端点
# ---------------------------------------------------------------------------


def test_update_status_endpoint_reports_support_and_saved_password(client, tmp_path, monkeypatch):
    monkeypatch.setattr(app_config, "BASE_DIR", tmp_path)
    (tmp_path / "instance").mkdir()
    (tmp_path / "instance" / "pg_super.txt").write_text("pw", encoding="utf-8")
    res = client.get("/api/system/update-status")
    assert res.status_code == 200
    data = res.json()
    assert data["phase"] == "idle"
    assert data["pg_password_saved"] is True
    assert data["supported"] == au.is_supported()


def test_update_download_endpoint_unsupported_on_non_windows(client, tmp_path, monkeypatch):
    monkeypatch.setattr(app_config, "BASE_DIR", tmp_path)
    res = client.post("/api/system/update-download")
    assert res.status_code == 400
    assert res.json()["detail"] == "auto_update_unsupported"


def test_update_download_endpoint_starts_download(client, tmp_path, monkeypatch):
    monkeypatch.setattr(app_config, "BASE_DIR", tmp_path)
    monkeypatch.setattr(au, "is_supported", lambda **kw: True)
    monkeypatch.setattr(uc, "check_for_update", lambda force=False: {
        "enabled": True, "current_version": "4.12.8", "latest_version": "4.13.0",
        "has_update": True, "release_url": "", "release_name": "", "published_at": "",
        "notes": "", "checked_at": "", "cached": False, "error": "",
        "assets": _assets(),
    })
    captured: dict = {}

    def fake_start(base_dir, *, version, installer, checksums_url, **kw):
        captured.update(base_dir=base_dir, version=version, installer=installer, checksums_url=checksums_url)
        return {"phase": "downloading", "version": version, "percent": 0}

    monkeypatch.setattr(au, "start_download", fake_start)
    res = client.post("/api/system/update-download")
    assert res.status_code == 200, res.text
    assert captured["version"] == "4.13.0"
    assert captured["installer"]["name"] == "NovaPOS_Setup_4.13.0.exe"
    assert captured["checksums_url"] == "https://example.test/SHA256SUMS.txt"
    assert captured["base_dir"] == tmp_path


def test_update_install_endpoint_audits_and_handles_errors(client, session, tmp_path, monkeypatch):
    monkeypatch.setattr(app_config, "BASE_DIR", tmp_path)
    monkeypatch.setattr(au, "is_supported", lambda **kw: True)

    def boom(base_dir, *, postgres_password=None):
        raise au.UpdateError("not_ready")

    monkeypatch.setattr(au, "install_update", boom)
    res = client.post("/api/system/update-install", json={})
    assert res.status_code == 409
    assert res.json()["detail"] == "not_ready"
    assert session.exec(select(AuditLog).where(AuditLog.action == "UPDATE_INSTALL")).all() == []

    seen: dict = {}

    def ok(base_dir, *, postgres_password=None):
        seen["pw"] = postgres_password
        return {"phase": "installing", "version": "4.13.0"}

    monkeypatch.setattr(au, "install_update", ok)
    monkeypatch.setattr(au, "get_job_state", lambda: {"phase": "installing", "version": "4.13.0"})
    res = client.post("/api/system/update-install", json={"postgres_password": "typed-pw"})
    assert res.status_code == 200, res.text
    assert seen["pw"] == "typed-pw"
    logs = session.exec(select(AuditLog).where(AuditLog.action == "UPDATE_INSTALL")).all()
    assert len(logs) == 1
    assert "4.13.0" in logs[0].details
    assert logs[0].username == "test_bot"


def test_update_endpoints_require_db_maintenance_permission(client, monkeypatch):
    from app.deps import Actor, get_current_actor
    from app.main import app

    app.dependency_overrides[get_current_actor] = lambda: Actor(
        username="cashier", role="cashier", permissions=["pos:access"]
    )
    try:
        assert client.post("/api/system/update-download").status_code == 403
        assert client.post("/api/system/update-install", json={}).status_code == 403
        # 状态只读，登录即可看
        assert client.get("/api/system/update-status").status_code == 200
    finally:
        app.dependency_overrides.pop(get_current_actor, None)


# ---------------------------------------------------------------------------
# 安装脚本配套改动
# ---------------------------------------------------------------------------


def test_post_install_saves_pg_super_for_auto_update():
    bat = (ROOT / "deploy/post_install.bat").read_text(encoding="utf-8")
    assert "instance\\pg_super.txt" in bat
    assert "$env:PG_PASS" in bat and "$env:PG_SUPER_FILE" in bat
    assert 'icacls "%INSTALL_DIR%\\instance\\pg_super.txt"' in bat
    # 本地化 Windows 下组名会变，必须用 SID 授权（Administrators / SYSTEM）
    assert '"*S-1-5-32-544:F" "*S-1-5-18:F"' in bat
    assert '"Administrators:F"' not in bat
    assert 'schtasks /Delete /TN "NovaPOS-Update" /F' in bat
    # 无论全新安装还是升级都要写（放在首次安装判断之前）
    assert bat.index("pg_super.txt") < bat.index("First-run Setup only on a fresh install")