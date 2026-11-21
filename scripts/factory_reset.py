#!/usr/bin/env python3
"""出厂重置：清空全部 27 张表，并可选删除备份和上传文件。

This is a thin, safe wrapper around scripts/db_data.py. It does not keep a
second table list, so new tables are included automatically.
"""
import argparse
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from scripts.db_data import ALL_TABLES, clear_data


def factory_reset(*, yes: bool = False, keep_files: bool = False) -> None:
    print("🚨 即将执行【出厂重置】：清空全部业务数据、账号、配置和物理文件！")
    print(f"Se vaciarán {len(ALL_TABLES)} tablas: {', '.join(ALL_TABLES)}")
    if not yes:
        confirm = input("确认执行请输入大写 'RESET': ")
        if confirm != "RESET":
            print("❌ 已取消。")
            return

    clear_data(scope="factory", yes=True, purge_files=not keep_files)
    print("\n🎉 出厂重置彻底完成！系统已恢复为纯净的 0 数据状态。")
    print("💡 请刷新前端页面，进入首次 Setup 界面。")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="出厂重置 TOS ERP。")
    parser.add_argument("--yes", action="store_true", help="跳过 RESET 交互确认。")
    parser.add_argument(
        "--keep-files",
        action="store_true",
        help="保留 backups/ 和 uploads/，只清数据库。",
    )
    args = parser.parse_args()
    factory_reset(yes=args.yes, keep_files=args.keep_files)
