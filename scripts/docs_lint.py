#!/usr/bin/env python3
"""Lightweight repository documentation consistency checks."""

from __future__ import annotations

import datetime as dt
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
DOCS = ROOT / "docs"
DOCS_README = DOCS / "README.md"
ROOT_README = ROOT / "README.md"
LOG_MD = DOCS / "LOG.md"
APP_INIT = ROOT / "app" / "__init__.py"


def read_app_version() -> str:
    text = APP_INIT.read_text(encoding="utf-8")
    m = re.search(r'^__version__\s*=\s*["\']([^"\']+)["\']', text, re.M)
    if not m:
        raise RuntimeError("Could not find __version__ in app/__init__.py")
    return m.group(1)


def check_broken_links() -> list[str]:
    errors: list[str] = []
    targets = [ROOT_README, DOCS_README, DOCS / "reports" / "README.md", LOG_MD]
    link_re = re.compile(r'\[[^\]]+\]\(([^)#]+)(?:#[^)]*)?\)')
    for path in targets:
        if not path.exists():
            continue
        text = path.read_text(encoding="utf-8")
        for m in link_re.finditer(text):
            raw = m.group(1).strip()
            if not raw or raw.startswith(("http://", "https://", "mailto:", "file://")):
                continue
            resolved = (path.parent / raw).resolve()
            if not resolved.exists():
                errors.append(f"Broken link in {path.relative_to(ROOT)}: {raw}")
    return errors


def check_top_level_docs_indexed() -> list[str]:
    errors: list[str] = []
    index_text = DOCS_README.read_text(encoding="utf-8")
    for p in sorted(DOCS.glob("*.md")):
        if p.name == "README.md":
            continue
        if p.name not in index_text:
            errors.append(f"Unindexed top-level doc in docs/README.md: {p.name}")
    return errors


def check_last_reviewed_age(max_days: int = 90) -> list[str]:
    errors: list[str] = []
    today = dt.date.today()
    date_re = re.compile(r"最后核对[：:]\s*(\d{4}-\d{2}-\d{2})")
    for path in (ROOT_README, DOCS_README, LOG_MD):
        text = path.read_text(encoding="utf-8")
        m = date_re.search(text)
        if not m:
            errors.append(f"Missing '最后核对: YYYY-MM-DD' in {path.relative_to(ROOT)}")
            continue
        reviewed = dt.date.fromisoformat(m.group(1))
        age = (today - reviewed).days
        if age > max_days:
            errors.append(
                f"Stale review date in {path.relative_to(ROOT)}: {reviewed} ({age} days > {max_days})"
            )
    return errors


def check_version_alignment(version: str) -> list[str]:
    errors: list[str] = []
    root_text = ROOT_README.read_text(encoding="utf-8")
    m_root = re.search(r"当前版本[：:]\s*`([^`]+)`", root_text)
    if not m_root or m_root.group(1) != version:
        found = m_root.group(1) if m_root else "MISSING"
        errors.append(f"README.md version mismatch: expected {version}, found {found}")

    log_text = LOG_MD.read_text(encoding="utf-8")
    m_log = re.search(r"后端\s*`([^`]+)`", log_text)
    if not m_log or m_log.group(1) != version:
        found = m_log.group(1) if m_log else "MISSING"
        errors.append(f"docs/LOG.md version mismatch: expected {version}, found {found}")
    return errors


def main() -> int:
    version = read_app_version()
    errors: list[str] = []
    errors.extend(check_broken_links())
    errors.extend(check_top_level_docs_indexed())
    errors.extend(check_last_reviewed_age())
    errors.extend(check_version_alignment(version))

    if errors:
        print("docs_lint FAILED:")
        for err in errors:
            print(f"  - {err}")
        return 1

    print(f"docs_lint OK（版本 {version}）")
    return 0


if __name__ == "__main__":
    sys.exit(main())
