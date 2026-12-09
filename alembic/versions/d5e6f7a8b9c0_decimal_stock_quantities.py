"""库存/销售数量改为 NUMERIC(14,4)，支持 Litro / Metro 小数。

Revision ID: d5e6f7a8b9c0
Revises: c3a1f7b2d9e4
Create Date: 2026-12-09
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "d5e6f7a8b9c0"
down_revision: Union[str, Sequence[str], None] = "c3a1f7b2d9e4"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

# (表, 列, 现有类型, 是否可空)
_QUANTITY_COLUMNS = [
    ("products", "stock", sa.Integer(), False),
    ("products", "min_stock", sa.Integer(), False),
    ("products", "max_stock", sa.Integer(), False),
    ("inventorytransaction", "quantity", sa.Integer(), False),
    ("inventorytransaction", "balance_after", sa.Integer(), True),
    ("initial_stock_correction", "original_quantity", sa.Integer(), False),
    ("initial_stock_correction", "new_quantity", sa.Integer(), False),
    ("initial_stock_correction", "delta", sa.Integer(), False),
    ("initial_stock_correction", "new_stock_after", sa.Integer(), False),
    ("order_items", "quantity", sa.Integer(), False),
    ("order_items", "base_quantity", sa.Integer(), False),
    ("order_items", "refunded_quantity", sa.Integer(), False),
    ("order_items", "refunded_base_quantity", sa.Float(), False),
    ("order_refund_lines", "quantity", sa.Integer(), False),
    ("order_refund_lines", "base_quantity", sa.Float(), False),
]


def upgrade() -> None:
    with op.batch_alter_table("units") as batch:
        batch.add_column(
            sa.Column(
                "allows_decimal",
                sa.Boolean(),
                nullable=False,
                server_default=sa.false(),
            )
        )
    op.execute(
        "UPDATE units SET allows_decimal = TRUE "
        "WHERE lower(trim(name)) IN ('litro', 'litros', 'metro', 'metros')"
    )

    for table, column, existing_type, nullable in _QUANTITY_COLUMNS:
        with op.batch_alter_table(table) as batch:
            batch.alter_column(
                column,
                existing_type=existing_type,
                type_=sa.Numeric(14, 4),
                existing_nullable=nullable,
                nullable=nullable,
            )


def downgrade() -> None:
    # 只有确认没有任何小数数量时才允许降级；否则显式失败，避免静默截断。
    conn = op.get_bind()
    fractionals = []
    for table, column, _existing_type, _nullable in _QUANTITY_COLUMNS:
        hit = conn.execute(
            sa.text(
                f"SELECT 1 FROM {table} "
                f"WHERE {column} IS NOT NULL "
                f"AND {column} != CAST({column} AS INTEGER) LIMIT 1"
            )
        ).first()
        if hit:
            fractionals.append(f"{table}.{column}")
    if fractionals:
        raise RuntimeError(
            "cannot downgrade decimal stock with fractional quantities: "
            + ", ".join(fractionals)
        )

    for table, column, existing_type, nullable in _QUANTITY_COLUMNS:
        with op.batch_alter_table(table) as batch:
            batch.alter_column(
                column,
                existing_type=sa.Numeric(14, 4),
                type_=existing_type,
                existing_nullable=nullable,
                nullable=nullable,
            )

    with op.batch_alter_table("units") as batch:
        batch.drop_column("allows_decimal")
