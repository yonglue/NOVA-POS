#!/usr/bin/env python3
"""Safe database data operations for TOS ERP.

Usage:
    .venv/bin/python scripts/db_data.py status
    .venv/bin/python scripts/db_data.py clear --scope business
    .venv/bin/python scripts/db_data.py clear --scope business --yes
    .venv/bin/python scripts/db_data.py clear --scope factory --purge-files
    .venv/bin/python scripts/db_data.py clear --scope factory --purge-files --yes

    .venv/bin/python scripts/db_data.py seed --profile standard
    .venv/bin/python scripts/db_data.py seed --profile standard --yes
    .venv/bin/python scripts/db_data.py seed --profile huge --yes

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
from sqlmodel import Session, SQLModel

import app.models  # noqa: F401
import app.plugins.fmcg.models  # noqa: F401
from app.database import engine
from app.services.backup import BACKUP_DIR

# These tables are configuration/identity, not business history.
# "clear --scope business" keeps them so the app remains usable after a reset.
CONFIG_TABLES = {
    "adminuser",
    "staffuser",
    "system_settings",
    "categories",
    "units",
}

ALL_TABLES = sorted(SQLModel.metadata.tables.keys())
BUSINESS_TABLES = [name for name in ALL_TABLES if name not in CONFIG_TABLES]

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


def clear_data(*, scope: str, yes: bool, purge_files: bool = False) -> bool:
    """Clear business or factory data. Returns True when data was changed."""
    if scope not in {"business", "factory"}:
        raise ValueError(f"scope inválido: {scope}")
    if purge_files and scope != "factory":
        raise ValueError("--purge-files sólo se permite con --scope factory")

    tables = BUSINESS_TABLES if scope == "business" else ALL_TABLES
    print(f"Base de datos: {engine.dialect.name}")
    print(f"Alcance: {scope} ({len(tables)} tablas)")
    for table in tables:
        print(f"  - {table}")

    if not yes:
        with Session(engine) as session:
            _print_counts(session, tables, "Conteo actual (DRY-RUN, no se modificó nada)")
        print("\nDRY-RUN: agregue --yes para ejecutar.")
        return False

    with Session(engine) as session:
        if engine.dialect.name == "postgresql":
            quoted = ", ".join(_quote(table) for table in tables)
            session.execute(text(
                f"TRUNCATE TABLE {quoted} RESTART IDENTITY CASCADE;"
            ))
        else:
            session.execute(text("PRAGMA foreign_keys = OFF"))
            for table in tables:
                session.execute(text(f"DELETE FROM {_quote(table)}"))
            session.execute(text("PRAGMA foreign_keys = ON"))
        session.commit()

    print(f"\nOK: {len(tables)} tabla(s) vaciadas y secuencias reiniciadas.")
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
    print("Se vaciarán primero las tablas de negocio; se conservan admin/staff/settings/categories/units.")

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


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Limpieza e inyección de datos para TOS ERP. Sin --yes sólo hace dry-run."
    )
    sub = parser.add_subparsers(dest="command", required=True)

    status = sub.add_parser("status", help="Muestra conteos por tabla.")

    clear = sub.add_parser("clear", help="Vacía datos de negocio o toda la base.")
    clear.add_argument(
        "--scope",
        choices=("business", "factory"),
        default="business",
        help="business conserva admin/staff/settings/categories/units; factory vacía las 27 tablas.",
    )
    clear.add_argument(
        "--purge-files",
        action="store_true",
        help="Sólo con scope=factory: elimina backups/ y uploads/.",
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
