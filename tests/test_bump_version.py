"""scripts/bump_version.py 版本号同步脚本测试。"""
from __future__ import annotations

import importlib.util
import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "bump_version.py"

_spec = importlib.util.spec_from_file_location("bump_version", SCRIPT)
bump_version = importlib.util.module_from_spec(_spec)
assert _spec.loader is not None
_spec.loader.exec_module(bump_version)


def _fake_root(tmp_path: Path) -> Path:
    for rel in bump_version.VERSION_FILES:
        dst = tmp_path / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(ROOT / rel, dst)
    return tmp_path


def test_next_version_bumps_major_minor_patch():
    assert bump_version.next_version("4.12.8", "patch") == "4.12.9"
    assert bump_version.next_version("4.12.8", "minor") == "4.13.0"
    assert bump_version.next_version("4.12.8", "major") == "5.0.0"


def test_parse_version_rejects_malformed():
    assert bump_version.parse_version("v4.12.8") == (4, 12, 8)
    for bad in ("4.12", "4.12.8.1", "abc", ""):
        with pytest.raises(bump_version.BumpError):
            bump_version.parse_version(bad)


def test_bump_syncs_every_target(tmp_path):
    root = _fake_root(tmp_path)
    old_version = bump_version.read_version(root)
    old_lock = json.loads((root / "frontend/package-lock.json").read_text(encoding="utf-8"))
    old_dep_versions = {
        name: meta.get("version")
        for name, meta in old_lock["packages"].items()
        if name and meta.get("version")
    }

    changed = bump_version.bump(root, "9.8.7")

    assert set(changed) == set(bump_version.VERSION_FILES)
    assert bump_version.read_version(root) == "9.8.7"
    assert f'__version__ = "9.8.7"' in (root / "app/__init__.py").read_text(encoding="utf-8")

    pkg = json.loads((root / "frontend/package.json").read_text(encoding="utf-8"))
    assert pkg["version"] == "9.8.7"

    lock = json.loads((root / "frontend/package-lock.json").read_text(encoding="utf-8"))
    assert lock["version"] == "9.8.7"
    assert lock["packages"][""]["version"] == "9.8.7"
    # 只动前两处 version，依赖版本原样保留
    new_dep_versions = {
        name: meta.get("version")
        for name, meta in lock["packages"].items()
        if name and meta.get("version")
    }
    assert new_dep_versions == old_dep_versions

    sw = (root / "frontend/public/sw.js").read_text(encoding="utf-8")
    assert re.search(r"CACHE_VERSION = 'v9\.8\.7-r\d+'", sw), "sw.js 应只换版本前缀并保留 -rN 后缀"

    manifest = json.loads((root / "frontend/public/manifest.json").read_text(encoding="utf-8"))
    assert manifest["icons"]
    assert all("?v=9.8.7" in icon["src"] for icon in manifest["icons"])

    html = (root / "frontend/index.html").read_text(encoding="utf-8")
    html_versions = re.findall(r"\?v=([0-9]+\.[0-9]+\.[0-9]+)", html)
    assert html_versions and set(html_versions) == {"9.8.7"}

    backup = (root / "deploy/backup_pre_upgrade.ps1").read_text(encoding="utf-8")
    assert "version=9.8.7" in backup
    assert old_version not in backup

    # 除上述受控文件外没有多改文件
    assert len(list(root.rglob("*"))) >= len(bump_version.VERSION_FILES)


def test_bump_rejects_same_lower_or_invalid_version(tmp_path):
    root = _fake_root(tmp_path)
    current = bump_version.read_version(root)
    for bad in (current, "0.0.1", "4.13", "not-a-version"):
        with pytest.raises(bump_version.BumpError):
            bump_version.bump(root, bad)
    # 失败时不落盘：源文件保持原样
    assert bump_version.read_version(root) == current


def test_main_cli_dry_run_without_commit(tmp_path):
    root = _fake_root(tmp_path)
    current = bump_version.read_version(root)
    assert bump_version.main(["patch", "--root", str(root)]) == 0
    new = bump_version.read_version(root)
    assert new == bump_version.next_version(current, "patch")


@pytest.mark.skipif(shutil.which("git") is None, reason="git not available")
def test_main_commit_tag_creates_release_commit_and_tag(tmp_path):
    root = _fake_root(tmp_path)
    subprocess.run(["git", "-C", str(root), "init", "-q"], check=True)
    subprocess.run(["git", "-C", str(root), "config", "user.email", "test@example.com"], check=True)
    subprocess.run(["git", "-C", str(root), "config", "user.name", "Test"], check=True)

    old = bump_version.read_version(root)
    target = "9.9.9"
    assert bump_version.main([target, "--root", str(root), "--commit-tag"]) == 0
    assert bump_version.read_version(root) == target

    tags = subprocess.run(
        ["git", "-C", str(root), "tag", "--list"], check=True, capture_output=True, text=True
    ).stdout.split()
    assert f"v{target}" in tags
    subject = subprocess.run(
        ["git", "-C", str(root), "log", "-1", "--pretty=%s"], check=True, capture_output=True, text=True
    ).stdout.strip()
    assert subject == f"release: v{target}"
    assert old != target