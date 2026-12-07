"""运行时路径：源码运行与 PyInstaller 打包运行要指向同一个可写目录。

打包后 `__file__` 落在 `_internal` 里，按 `__file__` 推算出来的 instance/
在 `_internal/instance`，而安装器（post_install.bat）把标记写到 exe 同级的
`instance/`，两边不是同一个目录，首次 Setup 就永远不触发。
"""
from __future__ import annotations

import sys
from pathlib import Path


def app_root() -> Path:
    """可写根目录：打包后是 exe 所在目录，源码运行是仓库根。"""
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parents[1]


def instance_dir() -> Path:
    return app_root() / "instance"


def setup_marker() -> Path:
    return instance_dir() / "setup_required"


def resource_root() -> Path:
    """只读资源根：打包后优先 _MEIPASS（onedir 为 _internal），否则仓库根。"""
    meipass = getattr(sys, "_MEIPASS", None)
    if meipass:
        return Path(meipass)
    return app_root()