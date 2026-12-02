#!/usr/bin/env python3
"""金额精度对账：扫描 Float 金额列的尾差与核心勾稽关系。

用法：
    .venv/bin/python scripts/audit_money_precision.py
"""

from __future__ import annotations

import sys
from decimal import Decimal
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from sqlalchemy import Float, inspect, text
from sqlmodel import Session

from app.database import engine
import app.models  # noqa: F401
from app.services.money import is_money_column


def _drift(value: object) -> Decimal:
    return abs(Decimal(str(value)) - Decimal(str(round(float(value), 4))))


def scan_columns(session: Session) -> list[str]:
    issues: list[str] = []
    inspector = inspect(engine)
    for table in sorted(inspector.get_table_names()):
        for column in inspector.get_columns(table):
            if not isinstance(column["type"], Float) or not is_money_column(column["name"]):
                continue
            name = column["name"]
            rows = session.execute(
                text(f'SELECT COUNT(*) FROM "{table}" WHERE "{name}" IS NOT NULL')
            ).scalar_one()
            if not rows:
                continue
            values = session.execute(
                text(f'SELECT "{name}" FROM "{table}" WHERE "{name}" IS NOT NULL')
            ).scalars()
            bad = sum(1 for value in values if _drift(value) > Decimal("0.000001"))
            if bad:
                issues.append(f"{table}.{name}: {bad}/{rows} 行超过 4 位小数")
    return issues


def scan_invariants(session: Session) -> list[str]:
    checks = [
        (
            "orders 合计",
            "SELECT COUNT(*) FROM orders WHERE ABS(total_usd - "
            "(base_amount_usd + tax_amount_usd + igtf_amount_usd)) > 0.0001",
        ),
        (
            "order_items 小计",
            "SELECT COUNT(*) FROM order_items WHERE ABS(subtotal_usd - "
            "(base_subtotal_usd + tax_subtotal_usd)) > 0.0001",
        ),
        (
            "purchase_orders 合计",
            "SELECT COUNT(*) FROM purchase_orders WHERE ABS(total_amount_usd - "
            "(base_amount_usd + iva_amount_usd + igtf_amount_usd)) > 0.0001",
        ),
        (
            "payroll_item 应发",
            "SELECT COUNT(*) FROM payroll_item WHERE ABS(net_salary - "
            "(gross_salary - deductions)) > 0.0001",
        ),
    ]
    issues: list[str] = []
    for label, sql in checks:
        count = session.execute(text(sql)).scalar_one()
        if count:
            issues.append(f"{label}: {count} 行勾稽不平")
    return issues


def main() -> int:
    with Session(engine) as session:
        issues = scan_columns(session) + scan_invariants(session)
    if not issues:
        print("OK: 金额尾差与核心勾稽检查通过")
        return 0
    print("发现金额问题：")
    for issue in issues:
        print(f"- {issue}")
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
