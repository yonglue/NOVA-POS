"""partial_refunds

Revision ID: e0f1a2b3c4d5
Revises: f9a0b1c2d3e4
Create Date: 2026-11-30
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "e0f1a2b3c4d5"
down_revision: Union[str, None] = "f9a0b1c2d3e4"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # 一张订单可以多次部分退款，不能再按 order_id 唯一。
    op.drop_index("ix_order_refund_records_order_id", table_name="order_refund_records")
    op.create_index(
        "ix_order_refund_records_order_id",
        "order_refund_records",
        ["order_id"],
        unique=False,
    )

    op.add_column(
        "order_items",
        sa.Column("refunded_quantity", sa.Integer(), nullable=False, server_default="0"),
    )
    op.add_column(
        "order_items",
        sa.Column("refunded_base_quantity", sa.Float(), nullable=False, server_default="0"),
    )
    op.add_column(
        "order_items",
        sa.Column("refunded_amount_usd", sa.Float(), nullable=False, server_default="0"),
    )

    op.create_table(
        "order_refund_lines",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "refund_id",
            sa.Integer(),
            sa.ForeignKey("order_refund_records.id"),
            nullable=False,
        ),
        sa.Column(
            "order_item_id",
            sa.Integer(),
            sa.ForeignKey("order_items.id"),
            nullable=False,
        ),
        sa.Column("oem", sa.String(100), nullable=False),
        sa.Column("name", sa.String(150), nullable=False),
        sa.Column("quantity", sa.Integer(), nullable=False),
        sa.Column("base_quantity", sa.Float(), nullable=False),
        sa.Column("amount_usd", sa.Float(), nullable=False),
    )
    op.create_index(
        "ix_order_refund_lines_refund_id", "order_refund_lines", ["refund_id"]
    )
    op.create_index(
        "ix_order_refund_lines_order_item_id", "order_refund_lines", ["order_item_id"]
    )


def downgrade() -> None:
    op.drop_index("ix_order_refund_lines_order_item_id", table_name="order_refund_lines")
    op.drop_index("ix_order_refund_lines_refund_id", table_name="order_refund_lines")
    op.drop_table("order_refund_lines")

    op.drop_column("order_items", "refunded_amount_usd")
    op.drop_column("order_items", "refunded_base_quantity")
    op.drop_column("order_items", "refunded_quantity")

    op.drop_index("ix_order_refund_records_order_id", table_name="order_refund_records")
    op.create_index(
        "ix_order_refund_records_order_id",
        "order_refund_records",
        ["order_id"],
        unique=True,
    )
