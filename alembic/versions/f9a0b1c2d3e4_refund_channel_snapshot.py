"""refund_channel_snapshot

Revision ID: f9a0b1c2d3e4
Revises: d3e4f5a6b7c8
Create Date: 2026-11-30
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "f9a0b1c2d3e4"
down_revision: Union[str, None] = "d3e4f5a6b7c8"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "order_refund_records",
        sa.Column("refund_method", sa.String(50), nullable=True),
    )
    op.add_column(
        "order_refund_records",
        sa.Column("refund_reference", sa.String(100), nullable=True),
    )
    op.add_column(
        "order_refund_records",
        sa.Column("refund_bcv_rate", sa.Float(), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("order_refund_records", "refund_bcv_rate")
    op.drop_column("order_refund_records", "refund_reference")
    op.drop_column("order_refund_records", "refund_method")
