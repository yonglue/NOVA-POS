"""桌面壳启动前检查 WebView2 Runtime：读注册表、找引导程序、缺失兜底。"""
from __future__ import annotations

import logging
import re
from pathlib import Path

import launcher

GUID = launcher.WEBVIEW2_CLIENT_GUID
LOG = logging.getLogger("test.webview2")


class _NotFound(FileNotFoundError):
    pass


class _FakeKey:
    def __init__(self, store, path):
        self.store = store
        self.path = path


class _FakeWinreg:
    """最小化模拟 winreg：values 为 {(hive, path): {"pv": "x"}}。"""

    HKEY_LOCAL_MACHINE = "HKLM"
    HKEY_CURRENT_USER = "HKCU"

    def __init__(self, values):
        self.values = values

    def OpenKey(self, hive, path):
        if (hive, path) in self.values:
            return _FakeKey(self.values, (hive, path))
        raise _NotFound(path)

    def QueryValueEx(self, key, name):
        data = self.values[key.path]
        if name not in data:
            raise OSError("no value")
        return data[name], 1

    def CloseKey(self, key):
        pass


def _values(*, hklm_wow=None, hklm=None, hkcu=None):
    out = {}
    if hklm_wow is not None:
        out[("HKLM", "SOFTWARE\\WOW6432Node\\Microsoft\\EdgeUpdate\\Clients\\" + GUID)] = {"pv": hklm_wow}
    if hklm is not None:
        out[("HKLM", "SOFTWARE\\Microsoft\\EdgeUpdate\\Clients\\" + GUID)] = {"pv": hklm}
    if hkcu is not None:
        out[("HKCU", "Software\\Microsoft\\EdgeUpdate\\Clients\\" + GUID)] = {"pv": hkcu}
    return out


def test_webview2_client_guid_matches_microsoft_registry_key():
    # 固定为 Edge WebView2 Runtime 的真实注册表 GUID，防止手误写成假 GUID 导致误判「未安装」。
    assert launcher.WEBVIEW2_CLIENT_GUID == "{F3017226-FE2A-4295-8BDF-00C3A9A7E4C5}"


def test_installer_webview2_guid_matches_launcher():
    # 安装器里内联的 GUID 也必须一致；否则每次安装都会误判缺 Runtime 并重复拉起引导程序。
    iss = Path(__file__).resolve().parents[1] / "deploy" / "NovaPOS.iss"
    text = iss.read_text(encoding="utf-8-sig")
    match = re.search(r'^#define\s+WEBVIEW2_GUID\s+"([^"]+)"', text, re.MULTILINE)
    assert match is not None
    assert match.group(1) == launcher.WEBVIEW2_CLIENT_GUID


def test_non_windows_platform_is_always_available():
    assert launcher._webview2_available(platform_name="darwin") is True
    assert launcher._webview2_available(platform_name="linux") is True


def test_windows_registry_probe():
    missing = _FakeWinreg({})
    assert launcher._read_webview2_version(missing) == ""
    assert launcher._webview2_available(platform_name="win32", reg_module=missing) is False

    # 系统级（WOW6432Node）装了就够
    reg = _FakeWinreg(_values(hklm_wow="120.0.2210.91"))
    assert launcher._read_webview2_version(reg) == "120.0.2210.91"
    assert launcher._webview2_available(platform_name="win32", reg_module=reg) is True

    # 用户级安装（HKCU）同样认
    reg_user = _FakeWinreg(_values(hkcu="121.0.2277.83"))
    assert launcher._read_webview2_version(reg_user) == "121.0.2277.83"

    # pv 为 0.0.0.0 表示未安装
    reg_zero = _FakeWinreg(_values(hklm_wow="0.0.0.0"))
    assert launcher._read_webview2_version(reg_zero) == ""


def test_registry_errors_do_not_raise():
    class Broken:
        HKEY_LOCAL_MACHINE = "HKLM"
        HKEY_CURRENT_USER = "HKCU"

        def OpenKey(self, *a):
            raise PermissionError("denied")

    assert launcher._read_webview2_version(Broken()) == ""


def test_find_bootstrapper_in_install_dir(tmp_path):
    assert launcher._find_webview2_bootstrapper(tmp_path) is None
    target = tmp_path / "deploy" / "redist" / launcher.WEBVIEW2_BOOTSTRAPPER_NAME
    target.parent.mkdir(parents=True)
    target.write_bytes(b"stub")
    assert launcher._find_webview2_bootstrapper(tmp_path) == target


def test_install_webview2_runs_bootstrapper(tmp_path, monkeypatch):
    exe = tmp_path / "deploy" / "redist" / launcher.WEBVIEW2_BOOTSTRAPPER_NAME
    exe.parent.mkdir(parents=True)
    exe.write_bytes(b"stub")
    calls = []

    class _Proc:
        returncode = 0

    def fake_run(args, **kwargs):
        calls.append((args, kwargs))
        return _Proc()

    monkeypatch.setattr("subprocess.run", fake_run)
    assert launcher._install_webview2_runtime(tmp_path, LOG) is True
    assert calls[0][0] == [str(exe), "/silent", "/install"]
    assert calls[0][1]["timeout"] == 180


def test_install_webview2_without_bootstrapper_returns_false(tmp_path):
    assert launcher._install_webview2_runtime(tmp_path, LOG) is False


def test_ensure_runtime_ok_when_available(monkeypatch):
    monkeypatch.setattr(launcher, "_webview2_available", lambda *a, **k: True)
    monkeypatch.setattr(launcher, "_install_webview2_runtime", lambda *a: (_ for _ in ()).throw(AssertionError("no install")))
    assert launcher._ensure_webview2_runtime(Path("/tmp"), LOG) is True


def test_ensure_runtime_installs_when_missing(monkeypatch, tmp_path):
    states = iter([False, True])
    monkeypatch.setattr(launcher, "_webview2_available", lambda *a, **k: next(states))
    installed = []
    monkeypatch.setattr(launcher, "_install_webview2_runtime", lambda base, log: installed.append(base) or True)
    assert launcher._ensure_webview2_runtime(tmp_path, LOG) is True
    assert installed == [tmp_path]


def test_ensure_runtime_shows_error_when_install_fails(monkeypatch, tmp_path):
    monkeypatch.setattr(launcher, "_webview2_available", lambda *a, **k: False)
    monkeypatch.setattr(launcher, "_install_webview2_runtime", lambda base, log: False)
    shown = []
    monkeypatch.setattr(launcher, "_show_error", lambda msg: shown.append(msg))
    assert launcher._ensure_webview2_runtime(tmp_path, LOG) is False
    assert len(shown) == 1
    assert "WebView2 Runtime" in shown[0]
    assert launcher.WEBVIEW2_DOWNLOAD_URL in shown[0]