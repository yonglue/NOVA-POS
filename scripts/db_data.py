#!/usr/bin/env python3
"""Safe database data operations for NOVA POS.

Usage:
    .venv/bin/python -m scripts.db_data status
    .venv/bin/python -m scripts.db_data clear --scope business
    .venv/bin/python -m scripts.db_data clear --scope business --yes
    .venv/bin/python -m scripts.db_data clear --scope factory --purge-files
    .venv/bin/python -m scripts.db_data clear --scope factory --purge-files --yes

    .venv/bin/python -m scripts.db_data seed --profile standard
    .venv/bin/python -m scripts.db_data seed --profile standard --yes
    .venv/bin/python -m scripts.db_data seed --profile huge --yes

Without --yes every destructive command is a dry-run: it only prints the plan.
"""
from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from sqlalchemy import text
from sqlmodel import Session

from app.database import engine
from app.services.backup import BACKUP_DIR
from scripts.db_table_scope import (
    BUSINESS_TABLES,
    CLEARABLE_TABLES,
    CONFIG_TABLES,
    FISCAL_TABLES,
    assert_seed_safe,
    clear_model_rows,
    fiscal_retention_rows,
)

PROFILES = {
    # 开发机默认：一年业务、所有核心页面都有数据，但规模可控。
    "demo": {
        "orders": 4500,
        "purchase_orders": 150,
        "products_per_category": 50,
        "clients": 80,
        "description": "开发演示：约 4,500 销售、150 采购、600 SKU、80 客户。",
    },
    # 快速 UI 冒烟：几十秒内完成。
    "small": {
        "orders": 120,
        "purchase_orders": 30,
        "products_per_category": 5,
        "clients": 60,
        "description": "UI 冒烟：约 120 销售、30 采购、60 SKU、60 客户。",
    },
    # 兼容旧命令：standard 现在等同 demo，不再生成 45 万单。
    "standard": {
        "orders": 4500,
        "purchase_orders": 150,
        "products_per_category": 50,
        "clients": 80,
        "description": "demo 别名：约 4,500 销售、150 采购、600 SKU、80 客户。",
    },
    # 压力测试：30.000 单，仍可在一台开发机上跑完。
    "huge": {
        "orders": 30000,
        "purchase_orders": 600,
        "products_per_category": 100,
        "clients": 200,
        "description": "压力测试：约 30,000 销售、600 采购、1,200 SKU、200 客户。",
    },
}


def _quote(identifier: str) -> str:
    return '"' + identifier.replace('"', '""') + '"'


def _count(session: Session, table: str) -> int:
    return int(session.execute(text(f"SELECT COUNT(*) FROM {_quote(table)}")).scalar_one())


def _print_counts(session: Session, tables: list[str], title: str) -> None:
    print(f"\n{title}")
    for table in tables:
        print(f"  {table:<32} {_count(session, table):>10,}")


def _print_retained_rows(tables: list[str], retained_rows: dict[str, set[object]]) -> None:
    retained_counts = {
        table: len(retained_rows[table])
        for table in tables
        if retained_rows.get(table)
    }
    if not retained_counts:
        print("\n没有需要保留的、与税控数据关联的业务行。")
        return
    print("\n将保留以下与税控数据存在外键关联的行：")
    for table, count in sorted(retained_counts.items()):
        print(f"  {table:<32} {count:>10,}")


def _delete_files_in(directory: Path, label: str, keep: tuple[str, ...] = ()) -> int:
    if not directory.exists():
        return 0
    removed = 0
    for entry in directory.iterdir():
        if entry.name in keep:
            continue
        if entry.is_file() or entry.is_symlink():
            entry.unlink(missing_ok=True)
            removed += 1
    kept = [name for name in keep if (directory / name).exists()]
    suffix = f"（保留 {', '.join(kept)}）" if kept else ""
    print(f"  {label}: 已删除 {removed} 个文件{suffix}")
    return removed


def _print_browser_state_hint() -> None:
    """脚本只能清服务端；浏览器里的身份与离线队列必须由客户端自己处理。"""
    print("\n⚠️  浏览器本地数据未清理（脚本无法触及）：")
    print("  - localStorage: install_id / device_id / 终端号 / 语言 / 登录令牌")
    print("  - IndexedDB: 离线开单队列 pending_orders、商品缓存 cached_parts")
    print("  后果：清库后旧 device_id 在服务端已不存在，设备会显示未绑定；")
    print("        离线队列会继续往空库里推送旧单据。请在每台收银机上手动清理，")
    print("        或等桌面壳启动时按 install_id 重建设备身份。")


def _truncate_everything(session: Session) -> None:
    """TRUNCATE 全部应用表（含税控），只留 alembic_version。

    仅用于开发机/出货前演示机：客户机一旦有真票就不能走这条路。
    """
    tables = sorted(set(CLEARABLE_TABLES) | set(FISCAL_TABLES))
    if engine.dialect.name == "postgresql":
        names = ", ".join(_quote(name) for name in tables)
        session.exec(text(f"TRUNCATE TABLE {names} RESTART IDENTITY CASCADE"))
        return
    for name in tables:
        session.exec(text(f"DELETE FROM {_quote(name)}"))
    session.exec(text("DELETE FROM sqlite_sequence WHERE name NOT IN ('alembic_version')"))


def _write_setup_marker() -> Path:
    marker = PROJECT_ROOT / "instance" / "setup_required"
    marker.parent.mkdir(parents=True, exist_ok=True)
    marker.write_text("1\n", encoding="utf-8")
    return marker


def clear_data(*, scope: str, yes: bool, purge_files: bool = False) -> bool:
    """Clear business / dev / factory / hard(all) data. Returns True when data was changed.

    ``dev`` 是开发机专用：清空全部业务表 + 税控表，但保留
    adminuser / staffuser / system_settings / categories / units。
    这样既能清掉 Mock 红字票，又不用重新跑首次 Setup。
    ``all`` 是 ``hard`` 的同义词，用“全清”这个名字避免误解。
    """
    if scope == "all":
        scope = "hard"
    if scope not in {"business", "dev", "factory", "hard"}:
        raise ValueError(f"scope inválido: {scope}")
    if purge_files and scope not in {"factory", "hard"}:
        raise ValueError("--purge-files sólo se permite con --scope factory|hard|all")

    if scope == "hard":
        tables = sorted(set(CLEARABLE_TABLES) | set(FISCAL_TABLES))
    elif scope == "dev":
        tables = sorted(set(BUSINESS_TABLES) | set(FISCAL_TABLES))
    else:
        tables = BUSINESS_TABLES if scope == "business" else CLEARABLE_TABLES
    print(f"数据库：{engine.dialect.name}")
    print(f"清理范围：{scope}（{len(tables)} 张表）")
    for table in tables:
        print(f"  - {table}")
    if scope == "factory":
        print(
            "\n注意：factory 不是全清。以下内容会保留：\n"
            f"  - 税控表（{len(FISCAL_TABLES)} 张）：" + ", ".join(sorted(FISCAL_TABLES)) + "\n"
            "  - 任何通过外键连到税控记录的业务行\n"
            f"  - 配置表（{len(CONFIG_TABLES)} 张）：" + ", ".join(sorted(CONFIG_TABLES)) + "\n"
            "要真正清空全部数据，请用 scope=all（等价 hard）。"
        )
    with Session(engine) as session:
        if scope == "hard":
            if not yes:
                _print_counts(session, tables, "当前计数（DRY-RUN，未修改任何数据）")
                print(
                    "\nDRY-RUN：hard/all 会删除全部数据，包括税控文档。"
                    "添加 --yes 才会执行。"
                )
                return False
            _truncate_everything(session)
            session.commit()
            retained_counts = {}
        elif scope == "dev":
            if not yes:
                _print_counts(session, tables, "当前计数（DRY-RUN，未修改任何数据）")
                print(
                    "\nDRY-RUN：dev 会删除业务 + 税控数据，并保留 "
                    "admin/staff/settings/categories/units。添加 --yes 才会执行。"
                )
                return False
            retained_counts = clear_model_rows(session, tables, {})
            session.commit()
        else:
            retained_rows = fiscal_retention_rows(session)
            _print_retained_rows(tables, retained_rows)
            if not yes:
                _print_counts(session, tables, "当前计数（DRY-RUN，未修改任何数据）")
                print("\nDRY-RUN：添加 --yes 才会执行。")
                return False

            retained_counts = clear_model_rows(session, tables, retained_rows)
            session.commit()

    print(f"\n完成：已处理 {len(tables)} 张表，并重置自增序列。")
    if retained_counts:
        total_retained = sum(retained_counts.values())
        print(
            f"已保留 {total_retained:,} 行与税控数据关联的记录，"
            f"分布在 {len(retained_counts)} 张表中。"
        )
    if scope == "hard":
        marker = _write_setup_marker()
        print(f"🔐 已写出首次 Setup 标记: {marker}")
        print("   重启后端后不会再按 .env 自动建管理员，浏览器会进入首次 Setup。")
    if purge_files:
        print("物理文件：")
        _delete_files_in(Path(BACKUP_DIR), "backups")
        _delete_files_in(PROJECT_ROOT / "uploads", "uploads")
        # instance/ 里的 setup_required 决定下次启动是否走首次 Setup，
        # 必须保留，否则刚写出的标记会被自己删掉。
        _delete_files_in(
            PROJECT_ROOT / "instance",
            "instance",
            keep=("setup_required",),
        )
    print("数据已完成清理，但浏览器侧的设备身份与离线队列仍在。")
    _print_browser_state_hint()
    return True


def seed_data(
    *,
    profile: str,
    orders: int | None,
    purchase_orders: int | None,
    products_per_category: int | None,
    clients: int | None,
    yes: bool,
) -> bool:
    """Seed using the current, model-compatible year generator."""
    if profile not in PROFILES:
        raise ValueError(f"无效的数据规模：{profile}")

    defaults = PROFILES[profile]
    target_orders = orders if orders is not None else defaults["orders"]
    target_pos = purchase_orders if purchase_orders is not None else defaults["purchase_orders"]
    target_products = (
        products_per_category
        if products_per_category is not None
        else defaults["products_per_category"]
    )
    target_clients = clients if clients is not None else defaults["clients"]

    for label, value in (
        ("销售", target_orders),
        ("采购", target_pos),
        ("SKU", target_products * 12),
        ("客户", target_clients),
    ):
        if value < 1:
            raise ValueError(f"{label}必须 >= 1")

    print(f"数据规模：{profile} — {defaults['description']}")
    print(
        f"目标：{target_orders:,} 销售 / {target_pos:,} 采购 / "
        f"{target_products * 12:,} SKU / {target_clients:,} 客户"
    )
    print(
        "将清理未关联税控数据的行；如果存在必须保留的业务行，"
        "注入会被拒绝。"
    )

    with Session(engine) as session:
        retained_rows = fiscal_retention_rows(session)
    try:
        assert_seed_safe(retained_rows)
    except RuntimeError as exc:
        if yes:
            raise
        print(f"\nSEED 已阻止：{exc}")
        return False

    if not yes:
        print("\nDRY-RUN：未修改数据库。添加 --yes 才会执行。")
        return False

    import scripts.seed_year_standard as year_seed

    year_seed.rng.seed(20261118)
    year_seed.TARGET_ORDERS = target_orders
    year_seed.TARGET_POS = target_pos
    year_seed.PRODUCTS_PER_CATEGORY = target_products
    year_seed.CLIENTS_TARGET = target_clients
    year_seed.seed()
    return True


def print_status() -> None:
    with Session(engine) as session:
        print(f"数据库：{engine.dialect.name}")
        _print_counts(session, BUSINESS_TABLES, "业务数据")
        _print_counts(session, sorted(CONFIG_TABLES), "配置 / 身份")
        _print_counts(session, sorted(FISCAL_TABLES), "税控数据（受保护）")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="NOVA POS 数据清理与注入；不加 --yes 只做 dry-run。"
    )
    sub = parser.add_subparsers(dest="command", required=True)

    status = sub.add_parser("status", help="按表查看数据量。")

    clear = sub.add_parser(
        "clear",
        help="清空业务数据，或清空所有未关联税控的记录。",
    )
    clear.add_argument(
        "--scope",
        choices=("business", "dev", "factory", "hard", "all"),
        default="business",
        help=(
            "business 保留 admin/staff/settings/categories/units 和税控数据；"
            "dev 删除业务 + 税控数据，保留 admin/staff/settings/categories/units"
            "（Mac 开发机推荐）；"
            "factory 保留税控表、与税控关联的业务行和配置表（不是全清）；"
            "hard / all 删除全部数据（含税控文档和配置）并写入首次 Setup 标记；"
            "仅用于开发机或演示机。"
        ),
    )
    clear.add_argument(
        "--purge-files",
        action="store_true",
        help="仅 scope=factory|hard|all：删除 backups/、uploads/ 和 instance/（保留 setup_required）。",
    )
    clear.add_argument("--yes", action="store_true", help="实际执行清理。")

    seed = sub.add_parser("seed", help="注入演示数据。")
    seed.add_argument("--profile", choices=tuple(PROFILES), default="demo")
    seed.add_argument("--orders", type=int, help="生成的销售单数量。")
    seed.add_argument("--purchase-orders", type=int, help="生成的采购单数量。")
    seed.add_argument(
        "--products-per-category",
        type=int,
        help="每个分类的 SKU 数量（共 12 类）。",
    )
    seed.add_argument("--clients", type=int, help="客户数量。")
    seed.add_argument("--yes", action="store_true", help="实际执行注入。")

    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if args.command == "status":
        print_status()
        return 0
    if args.command == "clear":
        clear_data(scope=args.scope, yes=args.yes, purge_files=args.purge_files)
        return 0
    if args.command == "seed":
        seed_data(
            profile=args.profile,
            orders=args.orders,
            purchase_orders=args.purchase_orders,
            products_per_category=args.products_per_category,
            clients=args.clients,
            yes=args.yes,
        )
        return 0
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
