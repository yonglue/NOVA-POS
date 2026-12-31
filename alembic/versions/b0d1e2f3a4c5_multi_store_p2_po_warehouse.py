"""multi-store P2：采购单记录收货仓 warehouse_id

Revision ID: b0d1e2f3a4c5
Revises: a9c0d1e2f3b4
Create Date: 2026-12-29
"""

import sqlalchemy as sa
from alembic import op

revision = "b0d1e2f3a4c5"
down_revision = "a9c0d1e2f3b4"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("purchase_orders") as batch:
        batch.add_column(sa.Column("warehouse_id", sa.Integer(), nullable=True))
    op.create_index("ix_purchase_orders_warehouse_id", "purchase_orders", ["warehouse_id"])
    op.execute(
        "UPDATE purchase_orders SET "
        "warehouse_id = (SELECT id FROM warehouses WHERE code = 'W-S01') "
        "WHERE warehouse_id IS NULL"
    )


def downgrade() -> None:
    op.drop_index("ix_purchase_orders_warehouse_id", table_name="purchase_orders")
    with op.batch_alter_table("purchase_orders") as batch:
        batch.drop_column("warehouse_id")
