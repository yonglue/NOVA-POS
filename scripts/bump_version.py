#!/usr/bin/env python3
"""NOVA POS 发版版本号升级脚本。

版本号唯一来源是 app/__init__.py 的 __version__（安装器、CI、前端缓存参数都以它为准）。
本脚本把新版本号一次性同步到所有跟随位置，并可选地生成发布提交与 tag。

用法：
    python scripts/bump_version.py patch          # 4.12.8 -> 4.12.9
    python scripts/bump_version.py minor          # 4.12.8 -> 4.13.0
    python scripts/bump_version.py major          # 4.12.8 -> 5.0.0
    python scripts/bump_version.py 4.13.0
    python scripts/bump_version.py patch --commit-tag

同步位置：
    app/__init__.py                     __version__
    frontend/package.json               version
    frontend/package-lock.json          顶层 version + packages[""].version
    frontend/public/sw.js               CACHE_VERSION 的版本前缀（保留 -rN 后缀）
    frontend/public/manifest.json       icons[].src 的 ?v=
    frontend/index.html                 favicon / apple-touch-icon 的 ?v=
    deploy/backup_pre_upgrade.ps1       backup-info.txt 里的 version=

推送 tag（git push --follow-tags）会触发 GitHub Actions 的 Windows x64 build，
构建成功后自动创建正式 GitHub Release；手动 workflow_dispatch 只生成 Draft。
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

VERSION_RE = re.compile(r"^\d+\.\d+\.\d+$")
INIT_VERSION_RE = re.compile(r'__version__\s*=\s*"([^"]+)"')

# 相对仓库根的受控文件（--commit-tag 只提交这些文件）
VERSION_FILES = (
    "app/__init__.py",
    "frontend/package.json",
    "frontend/package-lock.json",
    "frontend/public/sw.js",
    "frontend/public/manifest.json",
    "frontend/index.html",
    "deploy/backup_pre_upgrade.ps1",
)


class BumpError(RuntimeError):
    """版本号解析、同步或校验失败。"""


def parse_version(text: str) -> tuple[int, int, int]:
    raw = text.strip()
    if raw.startswith("v"):
        raw = raw[1:]
    if not VERSION_RE.match(raw):
        raise BumpError(f"版本号格式应为 x.y.z：{text!r}")
    major, minor, patch = (int(part) for part in raw.split("."))
    return major, minor, patch


def next_version(current: str, part: str) -> str:
    major, minor, patch = parse_version(current)
    if part == "major":
        return f"{major + 1}.0.0"
    if part == "minor":
        return f"{major}.{minor + 1}.0"
    if part == "patch":
        return f"{major}.{minor}.{patch + 1}"
    raise BumpError(f"未知的升级类型：{part!r}（可选 patch / minor / major 或具体 x.y.z）")


def read_version(root: Path) -> str:
    raw = (Path(root) / "app/__init__.py").read_text(encoding="utf-8")
    match = INIT_VERSION_RE.search(raw)
    if not match:
        raise BumpError("app/__init__.py 里找不到 __version__")
    return match.group(1)


def _sub(text: str, pattern: str, repl: str, count: int, label: str, *, flags: int = 0) -> str:
    new_text, replaced = re.subn(pattern, repl, text, count=count, flags=flags)
    if replaced == 0:
        raise BumpError(f"{label}：未找到可替换的版本号")
    return new_text


def bump(root: Path, new_version: str) -> list[str]:
    """把仓库 root 下的版本号同步到 new_version，返回被修改的相对路径列表。

    所有文件先在内存里改写并校验，全部通过后才落盘，避免改到一半失败留下半截状态。
    """
    root = Path(root)
    new_version = new_version.strip()
    parse_version(new_version)

    current = read_version(root)
    if parse_version(new_version) <= parse_version(current):
        raise BumpError(f"新版本 {new_version} 必须大于当前版本 {current}")

    pending: dict[Path, str] = {}

    def load(rel: str) -> tuple[Path, str]:
        path = root / rel
        if not path.is_file():
            raise BumpError(f"缺少文件：{rel}")
        with path.open("r", encoding="utf-8", newline="") as fh:
            return path, fh.read()

    # 1) app/__init__.py
    path, raw = load("app/__init__.py")
    pending[path] = _sub(
        raw,
        r'(__version__\s*=\s*)"[^"]+"',
        rf'\g<1>"{new_version}"',
        1,
        "app/__init__.py",
    )

    # 2) frontend/package.json
    pkg_path, pkg_raw = load("frontend/package.json")
    pkg_new = _sub(
        pkg_raw,
        r'("version"\s*:\s*)"[^"]+"',
        rf'\g<1>"{new_version}"',
        1,
        "frontend/package.json",
    )
    try:
        pkg_data = json.loads(pkg_new)
    except json.JSONDecodeError as exc:  # pragma: no cover - 防御性
        raise BumpError(f"frontend/package.json 改写后不是合法 JSON：{exc}") from exc
    if pkg_data.get("version") != new_version:
        raise BumpError("frontend/package.json 版本同步校验失败")
    pending[pkg_path] = pkg_new

    # 3) frontend/package-lock.json（前两处分别是顶层 version 与 packages[""].version）
    lock_path, lock_raw = load("frontend/package-lock.json")
    lock_new = _sub(
        lock_raw,
        r'("version"\s*:\s*)"[^"]+"',
        rf'\g<1>"{new_version}"',
        2,
        "frontend/package-lock.json",
    )
    try:
        lock_data = json.loads(lock_new)
    except json.JSONDecodeError as exc:  # pragma: no cover - 防御性
        raise BumpError(f"frontend/package-lock.json 改写后不是合法 JSON：{exc}") from exc
    if lock_data.get("version") != new_version or lock_data.get("packages", {}).get("", {}).get("version") != new_version:
        raise BumpError("frontend/package-lock.json 版本同步校验失败（顶层或 packages[\"\"]）")
    pending[lock_path] = lock_new

    # 4) Service Worker 缓存版本前缀（保留 -rN 后缀）
    sw_path, sw_raw = load("frontend/public/sw.js")
    pending[sw_path] = _sub(
        sw_raw,
        r"(CACHE_VERSION\s*=\s*['\"]v)[0-9]+\.[0-9]+\.[0-9]+",
        rf"\g<1>{new_version}",
        1,
        "frontend/public/sw.js",
    )

    # 5) manifest.json 与 index.html 的 ?v= 缓存参数（全部替换）
    for rel in ("frontend/public/manifest.json", "frontend/index.html"):
        path, raw = load(rel)
        pending[path] = _sub(raw, r"\?v=\d+\.\d+\.\d+", f"?v={new_version}", 0, rel)

    # 6) 升级前备份脚本里的版本标记
    path, raw = load("deploy/backup_pre_upgrade.ps1")
    pending[path] = _sub(
        raw,
        r"(version=)\d+\.\d+\.\d+",
        rf"\g<1>{new_version}",
        1,
        "deploy/backup_pre_upgrade.ps1",
    )

    for path, new_text in pending.items():
        with path.open("w", encoding="utf-8", newline="") as fh:
            fh.write(new_text)

    return [str(path.relative_to(root).as_posix()) for path in pending]


def _git(root: Path, *args: str) -> None:
    subprocess.run(
        ["git", "-C", str(root), *args],
        check=True,
        stdout=subprocess.DEVNULL,
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="NOVA POS 发版版本号升级（同步所有跟随位置）")
    parser.add_argument("version", help="patch / minor / major 或具体版本号 x.y.z")
    parser.add_argument(
        "--root",
        default=str(Path(__file__).resolve().parents[1]),
        help="仓库根目录（默认脚本所在仓库）",
    )
    parser.add_argument(
        "--commit-tag",
        action="store_true",
        help="同步后 git commit 并打 tag vX.Y.Z（不自动推送）",
    )
    args = parser.parse_args(argv)
    root = Path(args.root).resolve()

    try:
        current = read_version(root)
        if args.version in ("major", "minor", "patch"):
            target = next_version(current, args.version)
        else:
            target = args.version.strip().lstrip("v")
            parse_version(target)
        changed = bump(root, target)
    except BumpError as exc:
        print(f"错误：{exc}", file=sys.stderr)
        return 1

    print(f"版本号：{current} → {target}")
    for rel in changed:
        print(f"  已更新 {rel}")

    if args.commit_tag:
        tag = f"v{target}"
        try:
            _git(root, "add", "--", *VERSION_FILES)
            _git(root, "commit", "-m", f"release: {tag}")
            _git(root, "tag", "-a", tag, "-m", tag)
        except subprocess.CalledProcessError as exc:
            print(f"错误：git 操作失败（exit {exc.returncode}）", file=sys.stderr)
            return 1
        print(f"已提交并打 tag {tag}，下一步：git push --follow-tags")
    else:
        print("下一步：")
        print(f'  git add -A && git commit -m "release: v{target}" && git tag v{target} && git push --follow-tags')
        print("或下次直接用：python scripts/bump_version.py <version> --commit-tag")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())