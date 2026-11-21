#!/usr/bin/env python3
"""Alias seguro para la carga grande de TOS ERP.

Ya no genera datos con la implementación antigua (AutoPart + session.query),
porque quedó desalineada con los modelos actuales. Delega al generador
`seed_year_standard.py`, que conoce el esquema vigente y las tablas FMCG.

Uso:
    .venv/bin/python scripts/seed_huge_data.py            # dry-run
    .venv/bin/python scripts/seed_huge_data.py --yes      # escritura real
"""
import argparse
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from scripts.db_data import seed_data


def seed_huge_data(
    *,
    yes: bool = False,
    orders: int | None = None,
    purchase_orders: int | None = None,
    products_per_category: int | None = None,
    clients: int | None = None,
) -> bool:
    return seed_data(
        profile="huge",
        orders=orders,
        purchase_orders=purchase_orders,
        products_per_category=products_per_category,
        clients=clients,
        yes=yes,
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Carga grande de demostración.")
    parser.add_argument("--yes", action="store_true", help="Ejecuta realmente la carga.")
    parser.add_argument("--orders", type=int, default=30000)
    parser.add_argument("--purchase-orders", type=int, default=300)
    parser.add_argument("--products-per-category", type=int, default=100)
    parser.add_argument("--clients", type=int, default=200)
    args = parser.parse_args()
    seed_huge_data(
        yes=args.yes,
        orders=args.orders,
        purchase_orders=args.purchase_orders,
        products_per_category=args.products_per_category,
        clients=args.clients,
    )
