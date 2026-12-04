#!/usr/bin/env python3
"""出厂重置：清空可清理的应用表，保留税控记录，并可选删除文件。

This is a thin, safe wrapper around scripts/db_data.py. It does not keep a
second table list, so new tables are included automatically.
"""
import argparse
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from scripts.db_data import clear_data
from scripts.db_table_scope import CLEARABLE_TABLES, FISCAL_TABLES


def factory_reset(*, yes: bool = False, keep_files: bool = False) -> None:
    print(
        "🚨 即将执行【出厂重置】：清理非税控关联记录；"
        "税控记录及其外键关联数据保留！"
    )
    print(f"Tablas sujetas a limpieza ({len(CLEARABLE_TABLES)}): {', '.join(CLEARABLE_TABLES)}")
    print(f"Tablas fiscales protegidas: {', '.join(sorted(FISCAL_TABLES))}")
    print("También se conservarán las filas conectadas a datos fiscales por claves foráneas.")
    if not yes:
        confirm = input("确认执行请输入大写 'RESET': ")
        if confirm != "RESET":
            print("❌ 已取消。")
            return

    clear_data(scope="factory", yes=True, purge_files=not keep_files)
    print("\n🎉 出厂重置完成！系统已清空可清理的数据；税控记录仍保留。")
    print("💡 请刷新前端页面；若管理员账号已清理，再按首次 Setup 流程初始化。")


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
