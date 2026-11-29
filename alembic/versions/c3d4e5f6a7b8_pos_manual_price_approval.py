"""pos manual price approval

Revision ID: c3d4e5f6a7b8
Revises: b2c3d4e5f6a7
Create Date: 2026-11-28

手工改价审批闭环：
- orders：整单是否含手工价、授权管理员、原因
- order_items：目录价快照与手工价标记
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "c3d4e5f6a7b8"
down_revision: Union[str, Sequence[str], None] = "b2c3d4e5f6a7"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "orders",
        sa.Column("has_manual_price", sa.Boolean(), nullable=False, server_default="false"),
    )
    op.add_column(
        "orders",
        sa.Column("manual_price_approved_by", sa.String(length=100), nullable=True),
    )
    op.add_column(
        "orders",
        sa.Column("manual_price_reason", sa.String(length=300), nullable=True),
    )

    op.add_column(
        "order_items",
        sa.Column("catalog_price_usd", sa.Float(), nullable=False, server_default="0"),
    )
    op.add_column(
        "order_items",
        sa.Column("is_price_override", sa.Boolean(), nullable=False, server_default="false"),
    )


def downgrade() -> None:
    op.drop_column("order_items", "is_price_override")
    op.drop_column("order_items", "catalog_price_usd")

    op.drop_column("orders", "manual_price_reason")
    op.drop_column("orders", "manual_price_approved_by")
    op.drop_column("orders", "has_manual_price")
