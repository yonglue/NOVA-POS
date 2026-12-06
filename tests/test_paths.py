"""app/paths.py：打包后 instance/ 必须落在 exe 同级，而不是 _internal。"""
from __future__ import annotations

import sys
from pathlib import Path

from app import paths


def test_dev_layout_points_to_repo_root(monkeypatch):
    monkeypatch.delattr(sys, "frozen", raising=False)
    root = paths.app_root()
    assert (root / "app").is_dir()
    assert paths.setup_marker() == root / "instance" / "setup_required"


def test_frozen_layout_uses_exe_dir(monkeypatch, tmp_path):
    exe = tmp_path / "NovaPOS" / "novapos.exe"
    exe.parent.mkdir(parents=True)
    exe.write_text("", encoding="utf-8")
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    monkeypatch.setattr(sys, "executable", str(exe), raising=False)

    assert paths.app_root() == tmp_path / "NovaPOS"
    # 安装器写的是 %INSTALL_DIR%\instance\setup_required
    assert paths.setup_marker() == tmp_path / "NovaPOS" / "instance" / "setup_required"


def test_resource_root_prefers_meipass(monkeypatch, tmp_path):
    monkeypatch.setattr(sys, "_MEIPASS", str(tmp_path / "_internal"), raising=False)
    assert paths.resource_root() == Path(str(tmp_path / "_internal"))