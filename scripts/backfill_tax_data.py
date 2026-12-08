#!/usr/bin/env python3
"""PR6 一次性历史税务数据回填（默认只预检，不改库）。

用法：
    .venv/bin/python scripts/backfill_tax_data.py
    .venv/bin/python scripts/backfill_tax_data.py --json
    .venv/bin/python scripts/backfill_tax_data.py --apply

`--apply` 会先备份当前数据库到 `backups/`，再在一个事务里补空值；
任一记录在预检后被改动则跳过，不覆盖人工数据。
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
from app.services.tax_backfill_service import (
    apply_backfill_plan,
    build_backfill_plan,
)


def _backup_database(backup_dir: Path) -> Path:
    backup_dir.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    if DATABASE_URL.startswith("sqlite"):
        source = DATABASE_URL.split("sqlite:///", 1)[-1]
        target = backup_dir / f"pre-tax-backfill-{stamp}.db"
        shutil.copy2(source, target)
        return target
    if DATABASE_URL.startswith(("postgresql://", "postgresql+psycopg://")):
        dump_url = DATABASE_URL.replace(
            "postgresql+psycopg://", "postgresql://", 1
        )
        target = backup_dir / f"pre-tax-backfill-{stamp}.dump"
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
    print("=== SENIAT 历史税务数据回填预检 ===")
    print(f"订单可补客户 RIF：{summary['orders_fillable']}")
    print(f"采购单可补供应商快照：{summary['purchase_orders_fillable']}")
    print(f"税票缺客户 RIF（只复核，不自动改）：{summary['fiscal_documents_missing_rif']}")
    if summary["skipped"]:
        print("跳过：")
        for key, value in summary["skipped"].items():
            print(f"  - {key}: {value}")
    for item in plan.orders[:limit]:
        print(f"  [订单] {item['label']} -> {item['new_value']} ({item['marker']})")
    for item in plan.purchase_orders[:limit]:
        print(f"  [采购] {item['label']} -> {item['fields']} ({item['marker']})")
    for item in plan.fiscal_document_samples[:limit]:
        print(
            f"  [复核] 税票 {item.get('doc_no') or item['id']} "
            f"{item.get('client_name') or ''} status={item.get('status')}"
        )
    if plan.total_changes == 0:
        print("没有可安全自动回填的记录。")
    print("默认 dry-run，未写库。加 --apply 才会执行。")


def main() -> int:
    parser = argparse.ArgumentParser(description="SENIAT 历史税务数据回填")
    parser.add_argument(
        "--apply",
        action="store_true",
        help="执行写库；默认只预检。会先备份数据库。",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="输出 JSON 预检结果，便于留档。",
    )
    parser.add_argument("--no-orders", action="store_true", help="不回填订单客户 RIF")
    parser.add_argument(
        "--no-purchases", action="store_true", help="不回填采购供应商快照"
    )
    parser.add_argument(
        "--review-limit", type=int, default=20, help="税票复核清单最多显示多少条"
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
        help="写入审计日志的操作人",
    )
    args = parser.parse_args()

    with Session(engine) as session:
        plan = build_backfill_plan(
            session,
            include_orders=not args.no_orders,
            include_purchases=not args.no_purchases,
            review_limit=args.review_limit,
        )
        if args.json:
            print(json.dumps(plan.preview(limit=args.review_limit), ensure_ascii=False, indent=2, default=str))
        else:
            _print_human(plan, args.review_limit)

        if not args.apply:
            return 0
        if plan.total_changes == 0:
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
            result = apply_backfill_plan(
                session, plan, username=args.actor, role="system"
            )
            session.commit()
        except Exception as exc:  # noqa: BLE001
            session.rollback()
            print(f"回填失败，已回滚：{exc}", file=sys.stderr)
            return 1
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0


if __name__ == "__main__":
    raise SystemExit(main())
