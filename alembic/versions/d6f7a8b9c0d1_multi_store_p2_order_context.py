"""multi-store P2：orders 归属门店/账套/仓库 + staff_store_access

Revision ID: d6f7a8b9c0d1
Revises: c5e6f7a8b9c0
Create Date: 2026-12-29

- orders 增加 store_id / ledger_id / warehouse_id 并回填默认店 S01；
- 新增 staff_store_access 员工多店授权表。
"""

import sqlalchemy as sa
from alembic import op

revision = "d6f7a8b9c0d1"
down_revision = "c5e6f7a8b9c0"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("orders") as batch:
        batch.add_column(sa.Column("store_id", sa.Integer(), nullable=True))
        batch.add_column(sa.Column("ledger_id", sa.Integer(), nullable=True))
        batch.add_column(sa.Column("warehouse_id", sa.Integer(), nullable=True))
    op.create_index("ix_orders_store_id", "orders", ["store_id"])
    op.create_index("ix_orders_ledger_id", "orders", ["ledger_id"])
    op.create_index("ix_orders_warehouse_id", "orders", ["warehouse_id"])

    op.execute(
        "UPDATE orders SET "
        "store_id = (SELECT id FROM stores WHERE code = 'S01'), "
        "ledger_id = (SELECT id FROM ledgers WHERE code = 'L-S01'), "
        "warehouse_id = (SELECT id FROM warehouses WHERE code = 'W-S01') "
        "WHERE store_id IS NULL"
    )

    op.create_table(
        "staff_store_access",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("staff_id", sa.Integer(), nullable=False),
        sa.Column("store_id", sa.Integer(), nullable=False),
        sa.Column("role", sa.String(length=40), nullable=False, server_default="cashier"),
        sa.Column("permissions_json", sa.Text(), nullable=False, server_default="[]"),
        sa.Column("is_default", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.ForeignKeyConstraint(["staff_id"], ["staffuser.id"]),
        sa.ForeignKeyConstraint(["store_id"], ["stores.id"]),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("staff_id", "store_id", name="uq_staff_store_access_staff_store"),
    )
    op.create_index("ix_staff_store_access_staff_id", "staff_store_access", ["staff_id"])
    op.create_index("ix_staff_store_access_store_id", "staff_store_access", ["store_id"])


def downgrade() -> None:
    op.drop_index("ix_staff_store_access_store_id", table_name="staff_store_access")
    op.drop_index("ix_staff_store_access_staff_id", table_name="staff_store_access")
    op.drop_table("staff_store_access")
    op.drop_index("ix_orders_warehouse_id", table_name="orders")
    op.drop_index("ix_orders_ledger_id", table_name="orders")
    op.drop_index("ix_orders_store_id", table_name="orders")
    with op.batch_alter_table("orders") as batch:
        batch.drop_column("warehouse_id")
        batch.drop_column("ledger_id")
        batch.drop_column("store_id")
