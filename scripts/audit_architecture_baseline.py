#!/usr/bin/env python3
"""生成可复核的架构审计基线。

统计口径以 git 跟踪文件为准；不把 __pycache__、.git 或构建产物算入。
"""

from __future__ import annotations

import ast
import json
import subprocess
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterable


PROJECT_ROOT = Path(__file__).resolve().parent.parent
SOURCE_EXTENSIONS = {
    ".py",
    ".vue",
    ".js",
    ".ts",
    ".tsx",
    ".jsx",
    ".html",
    ".css",
    ".scss",
    ".json",
    ".md",
    ".sh",
    ".ps1",
    ".bat",
    ".iss",
}
EXCLUDED_DIRS = {
    ".git",
    "__pycache__",
    "node_modules",
    "dist",
    "build",
    "release",
    "vendor",
}


def git_output(*args: str) -> str:
    return subprocess.run(
        ["git", "-C", str(PROJECT_ROOT), *args],
        check=True,
        capture_output=True,
        text=True,
    ).stdout.strip()


def tracked_files() -> list[Path]:
    result = []
    for name in git_output("ls-files").splitlines():
        path = PROJECT_ROOT / name
        if any(part in EXCLUDED_DIRS for part in path.parts):
            continue
        if path.is_file():
            result.append(path)
    return result


def count_lines(path: Path) -> int:
    try:
        return sum(1 for _ in path.open("rb"))
    except OSError:
        return 0


def count_pattern(files: Iterable[Path], pattern: str) -> tuple[int, dict[str, int]]:
    total = 0
    per_file: Counter[str] = Counter()
    for path in files:
        try:
            text = path.read_text(encoding="utf-8")
        except (UnicodeDecodeError, OSError):
            continue
        count = text.count(pattern)
        if count:
            per_file[path.relative_to(PROJECT_ROOT).as_posix()] = count
            total += count
    return total, dict(sorted(per_file.items()))


def source_files(files: Iterable[Path]) -> list[Path]:
    return [path for path in files if path.suffix.lower() in SOURCE_EXTENSIONS]


def broad_exception_files(files: Iterable[Path]) -> dict[str, int]:
    total: Counter[str] = Counter()
    for path in files:
        if path.suffix != ".py":
            continue
        try:
            lines = path.read_text(encoding="utf-8").splitlines()
        except (UnicodeDecodeError, OSError):
            continue
        count = sum(
            1
            for line in lines
            if line.strip().startswith("except Exception")
            or line.strip() == "except:"
        )
        if count:
            total[path.relative_to(PROJECT_ROOT).as_posix()] = count
    return dict(sorted(total.items()))


def executable_commit_files(files: Iterable[Path]) -> tuple[int, dict[str, int]]:
    total = 0
    per_file: Counter[str] = Counter()
    for path in files:
        if path.suffix != ".py":
            continue
        try:
            tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        except (SyntaxError, UnicodeDecodeError, OSError):
            continue
        count = sum(
            1
            for node in ast.walk(tree)
            if isinstance(node, ast.Call)
            and isinstance(node.func, ast.Attribute)
            and node.func.attr == "commit"
        )
        if count:
            per_file[path.relative_to(PROJECT_ROOT).as_posix()] = count
            total += count
    return total, dict(sorted(per_file.items()))


def write_markdown(data: dict[str, object], output: Path) -> None:
    generated = data["generated_at"]
    tracked = data["tracked_files"]
    source = data["source_files"]
    source_lines = data["source_lines"]
    git_status = data["git_status"]
    broad = data["broad_exceptions"]

    lines = [
        "# 全库架构审计基线",
        "",
        f"核对时间：{generated}",
        "",
        "## 统计口径",
        "",
        "- 统计对象：`git ls-files` 的已跟踪文件。",
        "- 源码口径：扩展名为 `.py/.vue/.js/.ts/.tsx/.jsx/.html/.css/.scss/.json/.md/.sh/.ps1/.bat/.iss`。",
        "- 排除目录：`.git`、`__pycache__`、`node_modules`、`dist`、`build`、`release`、`vendor`。",
        "- 行数按 LF/CRLF 实际文本行数统计，不等价于有效代码行。",
        "",
        "## 可复核统计",
        "",
        f"- 已跟踪文件：{tracked}",
        f"- 源码口径文件：{source}",
        f"- 源码口径文本行：{source_lines}",
        f"- 工作区状态：`{git_status}`",
        "",
        "## 已证实",
        "",
    ]

    frontend = data["frontend"]
    commits = data["service_commits"]
    http_exceptions = data["service_http_exceptions"]
    tests = data["tests"]

    lines.extend(
        [
            f"- 后端服务层 `session.commit()`：{commits['total']} 处。",
            f"- 后端服务层 `HTTPException`：{http_exceptions['total']} 处。",
            f"- 全库裸异常模式：{sum(broad.values())} 处，位于 {len(broad)} 个 Python 文件。",
            f"- 前端原生 `fetch(`：{frontend['fetch_total']} 处。",
            f"- 前端 `console.log`：{frontend['console_log_total']} 处。",
            f"- 后端 pytest 文件：{tests['pytest_files']} 个。",
            f"- Playwright spec 文件：{tests['playwright_specs']} 个。",
            f"- capabilities 测试引用：{tests['capabilities_test_references']} 处。",
            "",
            "## Broad exception 文件明细",
            "",
        ]
    )
    for path, count in broad.items():
        lines.append(f"- `{path}`: {count}")

    lines.extend(
        [
            "",
            "## 服务提交明细",
            "",
        ]
    )
    for path, count in commits["per_file"].items():
        lines.append(f"- `{path}`: {count}")

    lines.extend(
        [
            "",
            "## 置信度说明",
            "",
            "- 高：源码直接匹配或现有测试已证明。",
            "- 中：源码存在重复或风险，但未运行真机或完整业务回归。",
            "- 低：报告中的数字不可独立复核或依赖主观判断。",
        ]
    )

    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main() -> int:
    files = tracked_files()
    sources = source_files(files)
    status = git_output("status", "--porcelain")

    frontend_files = [
        path
        for path in (PROJECT_ROOT / "frontend" / "src").rglob("*")
        if path.is_file() and path.suffix.lower() in {".vue", ".js", ".ts", ".tsx", ".jsx"}
    ]
    service_files = list((PROJECT_ROOT / "app" / "services").glob("*.py"))
    test_files = list((PROJECT_ROOT / "tests").glob("test_*.py"))
    e2e_files = list((PROJECT_ROOT / "frontend" / "e2e").glob("*.spec.js"))

    commits_total, commits_per_file = executable_commit_files(service_files)
    http_total, _ = count_pattern(service_files, "HTTPException")
    fetch_total, fetch_per_file = count_pattern(frontend_files, "fetch(")
    console_total, console_per_file = count_pattern(frontend_files, "console.log")
    capabilities_total, _ = count_pattern(test_files, "/api/capabilities")

    data: dict[str, object] = {
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "tracked_files": len(files),
        "source_files": len(sources),
        "source_lines": sum(count_lines(path) for path in sources),
        "git_status": status or "clean",
        "broad_exceptions": broad_exception_files(files),
        "service_commits": {
            "total": commits_total,
            "per_file": commits_per_file,
        },
        "service_http_exceptions": {
            "total": http_total,
        },
        "frontend": {
            "fetch_total": fetch_total,
            "fetch_per_file": fetch_per_file,
            "console_log_total": console_total,
            "console_log_per_file": console_per_file,
        },
        "tests": {
            "pytest_files": len(test_files),
            "playwright_specs": len(e2e_files),
            "capabilities_test_references": capabilities_total,
        },
    }

    report = PROJECT_ROOT / "docs" / "reports" / "ARCHITECTURE_AUDIT_BASELINE_2026-12-11.md"
    write_markdown(data, report)

    json_output = PROJECT_ROOT / "docs" / "reports" / "ARCHITECTURE_AUDIT_BASELINE_2026-12-11.json"
    json_output.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(data, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
