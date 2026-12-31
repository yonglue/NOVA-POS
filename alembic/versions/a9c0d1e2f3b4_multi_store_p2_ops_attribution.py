"""multi-store P2：费用/采购/班次/日结归属门店与账套

Revision ID: a9c0d1e2f3b4
Revises: f8b9c0d1e2f3
Create Date: 2026-12-29
"""

import sqlalchemy as sa
from alembic import op

revision = "a9c0d1e2f3b4"
down_revision = "f8b9c0d1e2f3"
branch_labels = None
depends_on = None

_TABLES = ("expenses", "purchase_orders", "cashregistersession", "cash_daily_settlements")


def upgrade() -> None:
    for table in _TABLES:
        with op.batch_alter_table(table) as batch:
            batch.add_column(sa.Column("store_id", sa.Integer(), nullable=True))
            batch.add_column(sa.Column("ledger_id", sa.Integer(), nullable=True))
        op.create_index(f"ix_{table}_store_id", table, ["store_id"])
        op.create_index(f"ix_{table}_ledger_id", table, ["ledger_id"])
        op.execute(
            f"UPDATE {table} SET "
            "store_id = (SELECT id FROM stores WHERE code = 'S01'), "
            "ledger_id = (SELECT id FROM ledgers WHERE code = 'L-S01') "
            "WHERE store_id IS NULL"
        )


def downgrade() -> None:
    for table in _TABLES:
        op.drop_index(f"ix_{table}_ledger_id", table_name=table)
        op.drop_index(f"ix_{table}_store_id", table_name=table)
        with op.batch_alter_table(table) as batch:
            batch.drop_column("ledger_id")
            batch.drop_column("store_id")
