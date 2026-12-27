"""发版版本号单一来源：app/__init__.py 的 __version__。

- 前端 package.json / package-lock.json、sw.js 缓存版本、manifest 图标版本必须跟它一致；
- 安装器 deploy/NovaPOS.iss 不再手写版本号，必须由 build_setup.bat / CI 通过
  /DMyAppVersion= 传入。
"""
from __future__ import annotations

import json
import re
from pathlib import Path

from app import __version__

ROOT = Path(__file__).resolve().parents[1]


def _read(rel: str) -> str:
    return (ROOT / rel).read_text(encoding="utf-8")


def test_frontend_package_versions_match_backend():
    pkg = json.loads(_read("frontend/package.json"))
    lock = json.loads(_read("frontend/package-lock.json"))
    assert pkg["version"] == __version__
    assert lock["version"] == __version__
    assert lock["packages"][""]["version"] == __version__


def test_service_worker_and_manifest_cache_version_match():
    sw = _read("frontend/public/sw.js")
    m = re.search(r"CACHE_VERSION\s*=\s*['\"]v([0-9.]+)", sw)
    assert m, "CACHE_VERSION not found in frontend/public/sw.js"
    assert m.group(1) == __version__, "sw.js CACHE_VERSION 前缀需与 app.__version__ 同步"
    manifest = json.loads(_read("frontend/public/manifest.json"))
    icon_srcs = [icon.get("src", "") for icon in manifest.get("icons", [])]
    assert icon_srcs and all(f"?v={__version__}" in src for src in icon_srcs)


def test_installer_takes_version_from_build_scripts():
    iss = _read("deploy/NovaPOS.iss")
    # 不允许在 .iss 里手写 #define MyAppVersion "x.y.z"
    assert not re.search(r'^\s*#define\s+MyAppVersion\s+"', iss, re.M)
    assert re.search(r"#ifndef\s+MyAppVersion", iss)
    assert re.search(r"#error\s+.*MyAppVersion", iss)

    bat = _read("deploy/build_setup.bat")
    assert "/DMyAppVersion=%APP_VERSION%" in bat
    assert "app\\__init__.py" in bat

    ci = _read(".github/workflows/windows-build.yml")
    assert "/DMyAppVersion=$env:APP_VERSION" in ci
    assert "app/__init__.py" in ci

def test_html_icons_and_upgrade_backup_use_backend_version():
    html = _read("frontend/index.html")
    found = re.findall(r"\?v=([0-9]+\.[0-9]+\.[0-9]+)", html)
    assert found and all(v == __version__ for v in found), "index.html 的 ?v= 需与 app.__version__ 同步"
    backup = _read("deploy/backup_pre_upgrade.ps1")
    assert f"version={__version__}" in backup, "backup_pre_upgrade.ps1 里的 version= 需与 app.__version__ 同步"
