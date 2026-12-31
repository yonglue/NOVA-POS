"""multi-store P3：库存调拨单表 stock_transfers

Revision ID: tr4nsf3r5a6b7
Revises: x9y8z7w6v5u4
Create Date: 2026-12-29
"""

import sqlalchemy as sa
from alembic import op

revision = "tr4nsf3r5a6b7"
down_revision = "x9y8z7w6v5u4"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "stock_transfers",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("transfer_no", sa.String(length=60), nullable=False),
        sa.Column("from_warehouse_id", sa.Integer(), nullable=False),
        sa.Column("to_warehouse_id", sa.Integer(), nullable=False),
        sa.Column("status", sa.String(length=20), nullable=False, server_default="REQUESTED"),
        sa.Column("items_json", sa.Text(), nullable=False, server_default="[]"),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("total_cost_usd", sa.Float(), nullable=False, server_default="0"),
        sa.Column("requested_by", sa.String(length=100), nullable=False, server_default=""),
        sa.Column("requested_at", sa.String(length=40), nullable=False, server_default=""),
        sa.Column("approved_by", sa.String(length=100), nullable=False, server_default=""),
        sa.Column("approved_at", sa.String(length=40), nullable=False, server_default=""),
        sa.Column("dispatched_by", sa.String(length=100), nullable=False, server_default=""),
        sa.Column("dispatched_at", sa.String(length=40), nullable=False, server_default=""),
        sa.Column("received_by", sa.String(length=100), nullable=False, server_default=""),
        sa.Column("received_at", sa.String(length=40), nullable=False, server_default=""),
        sa.Column("rejected_by", sa.String(length=100), nullable=False, server_default=""),
        sa.Column("rejected_at", sa.String(length=40), nullable=False, server_default=""),
        sa.Column("rejected_reason", sa.String(length=500), nullable=False, server_default=""),
        sa.Column("cancelled_by", sa.String(length=100), nullable=False, server_default=""),
        sa.Column("cancelled_at", sa.String(length=40), nullable=False, server_default=""),
        sa.Column("created_at", sa.String(length=40), nullable=False, server_default=""),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_stock_transfers_transfer_no", "stock_transfers", ["transfer_no"], unique=True)
    op.create_index("ix_stock_transfers_from_warehouse_id", "stock_transfers", ["from_warehouse_id"])
    op.create_index("ix_stock_transfers_to_warehouse_id", "stock_transfers", ["to_warehouse_id"])
    op.create_index("ix_stock_transfers_status", "stock_transfers", ["status"])


def downgrade() -> None:
    op.drop_index("ix_stock_transfers_status", table_name="stock_transfers")
    op.drop_index("ix_stock_transfers_to_warehouse_id", table_name="stock_transfers")
    op.drop_index("ix_stock_transfers_from_warehouse_id", table_name="stock_transfers")
    op.drop_index("ix_stock_transfers_transfer_no", table_name="stock_transfers")
    op.drop_table("stock_transfers")
