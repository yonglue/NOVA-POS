#!/usr/bin/env python3
"""Safe database data operations for TOS ERP.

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
    "standard": {
        "orders": 450000,
        "purchase_orders": 32000,
        "products_per_category": 50,
        "clients": 60000,
        "description": "Carga masiva: ~450.000 ventas, 32.000 compras, 600 SKU, 60.000 clientes.",
    },
    "huge": {
        "orders": 30000,
        "purchase_orders": 22000,
        "products_per_category": 100,
        "clients": 45000,
        "description": "Carga extrema: ~30.000 ventas, 22.000 compras, 1.200 SKU, 45.000 clientes.",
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
        print("\nNo hay filas de negocio enlazadas a datos fiscales que deban conservarse.")
        return
    print("\nSe conservarán filas conectadas por clave foránea a datos fiscales:")
    for table, count in sorted(retained_counts.items()):
        print(f"  {table:<32} {count:>10,}")


def _delete_files_in(directory: Path, label: str) -> int:
    if not directory.exists():
        return 0
    removed = 0
    for entry in directory.iterdir():
        if entry.is_file() or entry.is_symlink():
            entry.unlink(missing_ok=True)
            removed += 1
    print(f"  {label}: {removed} archivo(s) eliminado(s)")
    return removed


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
    """Clear business / factory / hard data. Returns True when data was changed."""
    if scope not in {"business", "factory", "hard"}:
        raise ValueError(f"scope inválido: {scope}")
    if purge_files and scope not in {"factory", "hard"}:
        raise ValueError("--purge-files sólo se permite con --scope factory|hard")

    if scope == "hard":
        tables = sorted(set(CLEARABLE_TABLES) | set(FISCAL_TABLES))
    else:
        tables = BUSINESS_TABLES if scope == "business" else CLEARABLE_TABLES
    print(f"Base de datos: {engine.dialect.name}")
    print(f"Alcance: {scope} ({len(tables)} tablas)")
    for table in tables:
        print(f"  - {table}")
    with Session(engine) as session:
        if scope == "hard":
            if not yes:
                _print_counts(session, tables, "Conteo actual (DRY-RUN, no se modificó nada)")
                print(
                    "\nDRY-RUN: scope hard borra TODO, incluidos documentos fiscales. "
                    "Agregue --yes para ejecutar."
                )
                return False
            _truncate_everything(session)
            session.commit()
            retained_counts = {}
        else:
            retained_rows = fiscal_retention_rows(session)
            _print_retained_rows(tables, retained_rows)
            if not yes:
                _print_counts(session, tables, "Conteo actual (DRY-RUN, no se modificó nada)")
                print("\nDRY-RUN: agregue --yes para ejecutar.")
                return False

            retained_counts = clear_model_rows(session, tables, retained_rows)
            session.commit()

    print(f"\nOK: {len(tables)} tabla(s) procesadas y secuencias ajustadas.")
    if retained_counts:
        total_retained = sum(retained_counts.values())
        print(
            f"Se conservaron {total_retained:,} filas enlazadas a datos fiscales "
            f"en {len(retained_counts)} tablas."
        )
    if scope == "hard":
        marker = _write_setup_marker()
        print(f"🔐 已写出首次 Setup 标记: {marker}")
        print("   重启后端后不会再按 .env 自动建管理员，浏览器会进入首次 Setup。")
    if purge_files:
        print("Archivos físicos:")
        _delete_files_in(Path(BACKUP_DIR), "backups")
        _delete_files_in(PROJECT_ROOT / "uploads", "uploads")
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
        raise ValueError(f"profile inválido: {profile}")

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
        ("ventas", target_orders),
        ("compras", target_pos),
        ("SKU", target_products * 12),
        ("clientes", target_clients),
    ):
        if value < 1:
            raise ValueError(f"{label} debe ser >= 1")

    print(f"Perfil: {profile} — {defaults['description']}")
    print(
        f"Objetivo: {target_orders:,} ventas / {target_pos:,} compras / "
        f"{target_products * 12:,} SKU / {target_clients:,} clientes"
    )
    print(
        "Se limpiarán filas no conectadas a datos fiscales; "
        "la inyección se rechaza si hay filas de negocio que deban conservarse."
    )

    with Session(engine) as session:
        retained_rows = fiscal_retention_rows(session)
    try:
        assert_seed_safe(retained_rows)
    except RuntimeError as exc:
        if yes:
            raise
        print(f"\nSEED BLOQUEADO: {exc}")
        return False

    if not yes:
        print("\nDRY-RUN: no se modificó la base. Agregue --yes para ejecutar.")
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
        print(f"Base de datos: {engine.dialect.name}")
        _print_counts(session, BUSINESS_TABLES, "Datos de negocio")
        _print_counts(session, sorted(CONFIG_TABLES), "Configuración / identidad")
        _print_counts(session, sorted(FISCAL_TABLES), "Datos fiscales protegidos")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Limpieza e inyección de datos para TOS ERP. Sin --yes sólo hace dry-run."
    )
    sub = parser.add_subparsers(dest="command", required=True)

    status = sub.add_parser("status", help="Muestra conteos por tabla.")

    clear = sub.add_parser(
        "clear",
        help="Vacía datos de negocio o todas las filas no enlazadas a datos fiscales.",
    )
    clear.add_argument(
        "--scope",
        choices=("business", "factory", "hard"),
        default="business",
        help=(
            "business conserva admin/staff/settings/categories/units; "
            "factory conserva las filas conectadas a datos fiscales; "
            "hard borra TODO (incluidos documentos fiscales) y escribe el marcador "
            "de primera configuración; sólo para máquinas de desarrollo o demostración."
        ),
    )
    clear.add_argument(
        "--purge-files",
        action="store_true",
        help="Sólo con scope=factory|hard: elimina backups/ y uploads/.",
    )
    clear.add_argument("--yes", action="store_true", help="Ejecuta realmente la limpieza.")

    seed = sub.add_parser("seed", help="Inyecta datos de demostración.")
    seed.add_argument("--profile", choices=tuple(PROFILES), default="standard")
    seed.add_argument("--orders", type=int, help="Número de ventas a generar.")
    seed.add_argument("--purchase-orders", type=int, help="Número de compras a generar.")
    seed.add_argument(
        "--products-per-category",
        type=int,
        help="SKU por categoría (12 categorías).",
    )
    seed.add_argument("--clients", type=int, help="Número de clientes.")
    seed.add_argument("--yes", action="store_true", help="Ejecuta realmente la inyección.")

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
