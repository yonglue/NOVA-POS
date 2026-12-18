#!/usr/bin/env python3
"""出厂重置：清空可清理的应用表，保留税控记录，并可选删除文件。

This is a thin, safe wrapper around scripts/db_data.py. It does not keep a
second table list, so new tables are included automatically.

`--hard`（新增，2026-12-05）：连税控表一起 TRUNCATE，并写首配标记，只给
开发机 / 出货前演示机用。客户机一旦有真票，不允许走这条路。
"""
import argparse
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from scripts.db_data import clear_data
from scripts.db_table_scope import CLEARABLE_TABLES, FISCAL_TABLES


def factory_reset(*, yes: bool = False, keep_files: bool = False, hard: bool = False) -> None:
    if hard:
        print(
            "🚨 即将执行【彻底重置】：TRUNCATE 全部应用表，"
            "包括 5 张税控表（法定凭证记录）！"
        )
        print(
            f"Tablas ({len(CLEARABLE_TABLES) + len(FISCAL_TABLES)}): "
            "所有业务表 + " + ", ".join(sorted(FISCAL_TABLES))
        )
        print("重置后会写首次 Setup 标记，重启不再按 .env 自动建管理员。")
        print("⚠️  只用于开发机 / 出货前演示机；有真票的客户机不要用。")
        if not yes:
            confirm = input("确认执行请输入大写 'HARD RESET': ")
            if confirm != "HARD RESET":
                print("❌ 已取消。")
                return
        clear_data(scope="all", yes=True, purge_files=not keep_files)
        print("\n🎉 彻底重置完成：所有应用表已清空（含税控）。")
        print("💡 重启后端后刷新页面，会进入首次 Setup。")
        return

    print(
        "🚨 即将执行【出厂重置】：清理非税控关联记录；"
        "税控记录及其外键关联数据保留！"
    )
    print(f"Tablas sujetas a limpieza ({len(CLEARABLE_TABLES)}): {', '.join(CLEARABLE_TABLES)}")
    print(f"Tablas fiscales protegidas: {', '.join(sorted(FISCAL_TABLES))}")
    print("También se conservarán las filas conectadas a datos fiscales por claves foráneas.")
    print(
        "\n注意：这条路径不是全清。以下会原样保留：\n"
        "  - 5 张税控表（法定凭证）\n"
        "  - 所有通过外键连到税控记录的业务行（真票对应的销售单、客户、商品）\n"
        "  - 配置表 adminuser / staffuser / system_settings / categories / units\n"
        "要清空全部数据（含税控凭证），用 --hard。"
    )
    if not yes:
        confirm = input("确认执行请输入大写 'RESET': ")
        if confirm != "RESET":
            print("❌ 已取消。")
            return

    clear_data(scope="factory", yes=True, purge_files=not keep_files)
    print("\n🎉 出厂重置完成！系统已清空可清理的数据；税控记录仍保留。")
    print("💡 请刷新前端页面；若管理员账号已清理，再按首次 Setup 流程初始化。")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="出厂重置 NOVA POS。")
    parser.add_argument("--yes", action="store_true", help="跳过 RESET 交互确认。")
    parser.add_argument(
        "--keep-files",
        action="store_true",
        help="只清数据库，保留 backups/、uploads/ 和 instance/。",
    )
    parser.add_argument(
        "--hard",
        "--all",
        dest="hard",
        action="store_true",
        help="连税控表一起清空并写首次 Setup 标记（开发机/演示机专用）；--all 是同义词。",
    )
    args = parser.parse_args()
    factory_reset(yes=args.yes, keep_files=args.keep_files, hard=args.hard)
