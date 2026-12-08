#!/usr/bin/env python3
"""NOVA POS 本地开发数据操作。

只允许操作本地数据库。`seed` 会用可复现的演示数据替换全部业务和税控数据，
但保留 adminuser / staffuser / system_settings / categories / units。
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from sqlalchemy import inspect, text
from sqlmodel import Session, select

from app import __version__
from app.database import engine

STAGE = "@@STAGE@@"


def emit_stage(name: str, percent: float) -> None:
    if os.environ.get("NOVA_DEV_PROGRESS") != "1":
        return
    payload = json.dumps({"name": name, "percent": round(max(0.0, min(100.0, percent)), 1)}, ensure_ascii=False)
    print(f"{STAGE} {payload}", flush=True)


def _is_local_database() -> bool:
    url = engine.url
    if url.get_backend_name() == "sqlite":
        return True
    host = (url.host or "").lower()
    return host in {"localhost", "127.0.0.1", "::1"}


def _assert_local() -> None:
    if _is_local_database():
        return
    raise SystemExit(
        "已拒绝：dev_data 只能操作本地数据库 "
        f"(host={engine.url.host!r}, db={engine.url.database!r})。"
    )


def _count(table: str) -> int | None:
    names = set(inspect(engine).get_table_names())
    if table not in names:
        return None
    with Session(engine) as session:
        return int(session.exec(text(f'SELECT COUNT(*) FROM "{table}"')).one()[0])


def status_snapshot() -> dict:
    counts = {}
    for table in (
        "orders",
        "products",
        "client",
        "suppliers",
        "purchase_orders",
        "quotationrecord",
        "expenses",
        "cashregistersession",
        "inventorytransaction",
        "cash_movements",
        "cash_daily_settlements",
        "order_refund_records",
        "daily_exchange_rate",
        "employee",
        "payroll_period",
        "payroll_item",
        "payroll_advance",
        "payroll_settlement",
        "payroll_bank_export",
        "fiscal_terminal",
        "fiscal_document",
        "fiscal_document_line",
        "fiscal_z_report",
    ):
        value = _count(table)
        if value is not None:
            counts[table] = value
    return {
        "version": __version__,
        "database": engine.url.render_as_string(hide_password=True),
        "local": _is_local_database(),
        "counts": counts,
        "timestamp": datetime.now().isoformat(timespec="seconds"),
    }


def run_reset() -> None:
    _assert_local()
    emit_stage("正在清空业务与税控数据", 2)
    from scripts.db_data import clear_data
    changed = clear_data(scope="dev", yes=True)
    emit_stage("数据库已清空", 100)


def run_seed(profile: str = "demo") -> None:
    _assert_local()
    from scripts.db_data import PROFILES
    if profile not in PROFILES:
        raise SystemExit(f"未知的数据规模：{profile}")
    cfg = PROFILES[profile]

    emit_stage("正在清空数据库", 1)
    from scripts.db_data import clear_data
    clear_data(scope="dev", yes=True)

    import scripts.seed_year_standard as core
    core.TARGET_ORDERS = int(cfg["orders"])
    core.TARGET_POS = int(cfg["purchase_orders"])
    core.PRODUCTS_PER_CATEGORY = int(cfg["products_per_category"])
    core.CLIENTS_TARGET = int(cfg["clients"])

    def on_progress(label: str, done: int, total: int, pct: float) -> None:
        if label in ("Operacion", "销售"):
            overall = 6 + 56 * pct / 100.0
            name = "销售"
        elif label in ("Kardex", "库存"):
            overall = 62 + 4 * pct / 100.0
            name = "库存流水"
        else:
            overall = 6 + 56 * pct / 100.0
            name = label
        emit_stage(f"正在生成{name} ({done:,}/{total:,})", overall)

    core.PROGRESS_CALLBACK = on_progress
    emit_stage("正在生成商品、库存与销售", 6)
    core.seed()
    emit_stage("正在生成汇率与现金数据", 66)
    from scripts.seed_demo_extras import (
        seed_cash_ops, seed_daily_rates, seed_fiscal, seed_payroll,
    )
    with Session(engine) as session:
        rates = seed_daily_rates(session)
        cash = seed_cash_ops(session)
    emit_stage("正在生成工资演示数据", 72)
    with Session(engine) as session:
        payroll = seed_payroll(session)
    emit_stage("正在生成 Mock 税控文档", 88)
    with Session(engine) as session:
        fiscal = seed_fiscal(session)
    emit_stage("正在校验数据", 96)
    snapshot = status_snapshot()
    emit_stage("演示数据已就绪", 100)
    print(json.dumps({"profile": profile, "rates": rates, "cash": cash, "payroll": payroll, "fiscal": fiscal, "summary": snapshot}, ensure_ascii=False, indent=2))



DEV_ACCOUNT_PASSWORD_DEFAULT = "xxxxxxxx"


def run_accounts(password: str | None = None) -> None:
    """把所有管理员和员工账号重置为统一的开发密码。"""
    _assert_local()
    pwd = (password or os.getenv("NOVA_DEV_ACCOUNT_PASSWORD") or DEV_ACCOUNT_PASSWORD_DEFAULT).strip()
    if len(pwd) < 8:
        raise SystemExit("密码至少需要 8 位。")

    from app.config import DEFAULT_ADMIN_USERNAME
    from app.models import AdminUser, StaffUser
    from app.security import hash_password

    emit_stage("正在重置账号密码", 20)
    with Session(engine) as session:
        admins = session.exec(select(AdminUser)).all()
        staff = session.exec(select(StaffUser)).all()
        users = [*admins, *staff]
        if not admins:
            admin = AdminUser(
                username=DEFAULT_ADMIN_USERNAME,
                password_hash=hash_password(pwd),
                role="super_admin",
            )
            session.add(admin)
            users.append(admin)
        for user in users:
            user.password_hash = hash_password(pwd)
            user.token_version = (getattr(user, "token_version", 0) or 0) + 1
            session.add(user)
        session.commit()
        result = {
            "password": pwd,
            "admins": [u.username for u in admins] or [DEFAULT_ADMIN_USERNAME],
            "staff": [u.username for u in staff],
        }
    emit_stage("账号密码已重置", 100)
    print(json.dumps(result, ensure_ascii=False, indent=2))


def run_fresh(profile: str = "demo") -> None:
    # run_seed 会先清空业务 + 税控数据，再重新生成。
    run_seed(profile)


def main() -> int:
    parser = argparse.ArgumentParser(description="NOVA POS 演示数据工具（仅限本地开发）")
    sub = parser.add_subparsers(dest="command", required=True)

    p_status = sub.add_parser("status", help="查看当前数据概览")
    p_status.add_argument("--json", action="store_true")
    p_reset = sub.add_parser("reset", help="清空业务与税控，保留账号和配置")
    p_seed = sub.add_parser("seed", help="用演示数据替换当前库")
    p_seed.add_argument("--profile", default="demo", choices=("small", "demo", "standard", "huge"))
    p_fresh = sub.add_parser("fresh", help="清空后重新注入演示数据")
    p_fresh.add_argument("--profile", default="demo", choices=("small", "demo", "standard", "huge"))
    sub.add_parser("accounts", help="重置全部管理员和员工账号密码")

    args = parser.parse_args()
    if args.command == "status":
        snapshot = status_snapshot()
        if args.json:
            print(json.dumps(snapshot, ensure_ascii=False, indent=2))
        else:
            print(f"NOVA POS {snapshot['version']}")
            print(f"数据库：{snapshot['database']}  本地={snapshot['local']}")
            for name, value in snapshot["counts"].items():
                print(f"  {name:<24} {value:>10,}")
        return 0
    if args.command == "reset":
        run_reset()
        return 0
    if args.command == "seed":
        run_seed(args.profile)
        return 0
    if args.command == "fresh":
        run_fresh(args.profile)
        return 0
    if args.command == "accounts":
        run_accounts()
        return 0
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
