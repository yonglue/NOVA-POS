#!/usr/bin/env python3
"""PR6 一次性历史账本回填（默认只预检，不改库）。

用法：
    .venv/bin/python scripts/backfill_tax_books.py
    .venv/bin/python scripts/backfill_tax_books.py --json
    .venv/bin/python scripts/backfill_tax_books.py --apply
    .venv/bin/python scripts/backfill_tax_books.py --apply --reissue-existing

只处理已结束期间；只生成 DRAFT，不自动锁版。审计日志
`TAX_BOOK_HISTORY_BACKFILL` 是 single-use 开关，存在即拒绝再次执行。
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
from datetime import datetime
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from sqlmodel import Session

from app.config import DATABASE_URL
from app.database import engine
from app.services.tax_book_backfill_service import (
    HISTORY_BACKFILL_BOOKS,
    apply_history_backfill_plan,
    build_history_backfill_plan,
    history_backfill_already_applied,
)
from app.services.tax_book_service import (
    BOOK_PURCHASES,
    BOOK_SALES,
    TaxBookError,
    get_tax_profile,
)


def _backup_database(backup_dir: Path) -> Path:
    backup_dir.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    if DATABASE_URL.startswith("sqlite"):
        source = DATABASE_URL.split("sqlite:///", 1)[-1]
        target = backup_dir / f"pre-tax-books-{stamp}.db"
        shutil.copy2(source, target)
        return target
    if DATABASE_URL.startswith(("postgresql://", "postgresql+psycopg://")):
        dump_url = DATABASE_URL.replace(
            "postgresql+psycopg://", "postgresql://", 1
        )
        target = backup_dir / f"pre-tax-books-{stamp}.dump"
        subprocess.run(
            [
                "pg_dump",
                "--dbname",
                dump_url,
                "--format=custom",
                "--no-owner",
                "--file",
                str(target),
            ],
            check=True,
        )
        return target
    raise RuntimeError(f"不支持自动备份的数据库类型：{DATABASE_URL.split(':', 1)[0]}")


def _print_human(plan, limit: int) -> None:
    summary = plan.summary()
    print("=== SENIAT 历史账本回填预检 ===")
    print(f"期间：{summary['period_from']} .. {summary['period_to']}")
    print(f"可生成：{summary['actionable']} 个，按类型 {summary['by_kind']}")
    print(f"跳过：{summary['skipped']} 个（已存在草稿/已锁版）")
    print(f"一次性开关已使用：{'是' if summary['already_applied'] else '否'}")
    for item in plan.items[:limit]:
        print(
            f"  [{item['kind']}] {item['book']} {item['period_label']} "
            f"v{item['version']}"
        )
    for item in plan.skipped[:limit]:
        print(f"  [跳过] {item['book']} {item['period_label']} {item['reason']}")
    if not plan.items:
        print("没有可生成的完整期间。")
    print("默认 dry-run，未写库。加 --apply 才会执行。")


def main() -> int:
    parser = argparse.ArgumentParser(description="SENIAT 历史账本一次性回填")
    parser.add_argument(
        "--apply",
        action="store_true",
        help="执行写库；默认只预检。会先备份数据库。",
    )
    parser.add_argument("--json", action="store_true", help="输出 JSON 预检结果")
    parser.add_argument(
        "--book",
        choices=("all", "sales", "purchases"),
        default="all",
        help="只处理销售/采购/两者",
    )
    parser.add_argument(
        "--reissue-existing",
        action="store_true",
        help="对已锁版期间生成 REISSUE 草稿；默认跳过已锁版",
    )
    parser.add_argument(
        "--backup-dir",
        default=str(PROJECT_ROOT / "backups"),
        help="备份目录，默认 backups/",
    )
    parser.add_argument(
        "--skip-backup",
        action="store_true",
        help="跳过自动备份；仅限已手工备份，风险自负",
    )
    parser.add_argument(
        "--actor",
        default=os.getenv("USER") or os.getenv("USERNAME") or "system",
        help="写入 generated_by / 审计日志的操作人",
    )
    args = parser.parse_args()

    books = {
        "all": HISTORY_BACKFILL_BOOKS,
        "sales": (BOOK_SALES,),
        "purchases": (BOOK_PURCHASES,),
    }[args.book]

    with Session(engine) as session:
        profile = get_tax_profile(session)
        if profile is None:
            print(
                "未配置 tax_profile，先到 Contabilidad 设置税务身份后再回填。",
                file=sys.stderr,
            )
            return 3

        try:
            plan = build_history_backfill_plan(
                session, profile, books=books, reissue_existing=args.reissue_existing
            )
        except TaxBookError as exc:
            print(f"预检失败：{exc.code} {exc.message}", file=sys.stderr)
            return 3

        if args.json:
            print(json.dumps(plan.preview(limit=50), ensure_ascii=False, indent=2, default=str))
        else:
            _print_human(plan, limit=30)

        if not args.apply:
            return 0
        if history_backfill_already_applied(session):
            print(
                "一次性回填已执行过（审计日志 TAX_BOOK_HISTORY_BACKFILL 已存在），拒绝重复执行。",
                file=sys.stderr,
            )
            return 4
        if not plan.items:
            print("没有可写记录，未备份、未写库。")
            return 0

        backup_path = None
        if not args.skip_backup:
            try:
                backup_path = _backup_database(Path(args.backup_dir))
            except Exception as exc:  # noqa: BLE001
                print(f"备份失败，已中止：{exc}", file=sys.stderr)
                return 2
            print(f"备份完成：{backup_path}")

        try:
            result = apply_history_backfill_plan(
                session, plan, profile, actor=args.actor
            )
            session.commit()
        except Exception as exc:  # noqa: BLE001
            session.rollback()
            print(f"回填失败，已回滚：{exc}", file=sys.stderr)
            return 1
        print(json.dumps(result, ensure_ascii=False, indent=2, default=str))
        return 0


if __name__ == "__main__":
    raise SystemExit(main())
