"""client discount closure

Revision ID: b2c3d4e5f6a7
Revises: c2d3e4f5a6b7
Create Date: 2026-11-28

客户折扣闭环：
- client.discount_percent：客户默认折扣率
- orders/order_items：折扣前后快照，历史订单、退款和报表不随档案变化
- quotationrecord：报价折扣快照
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "b2c3d4e5f6a7"
down_revision: Union[str, Sequence[str], None] = "c2d3e4f5a6b7"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "client",
        sa.Column("discount_percent", sa.Float(), nullable=False, server_default="0"),
    )

    op.add_column(
        "orders",
        sa.Column("gross_amount_usd", sa.Float(), nullable=False, server_default="0"),
    )
    op.add_column(
        "orders",
        sa.Column("discount_amount_usd", sa.Float(), nullable=False, server_default="0"),
    )
    op.add_column(
        "orders",
        sa.Column("client_discount_percent", sa.Float(), nullable=False, server_default="0"),
    )

    op.add_column(
        "order_items",
        sa.Column("list_price_usd", sa.Float(), nullable=False, server_default="0"),
    )
    op.add_column(
        "order_items",
        sa.Column("gross_subtotal_usd", sa.Float(), nullable=False, server_default="0"),
    )
    op.add_column(
        "order_items",
        sa.Column("discount_percent", sa.Float(), nullable=False, server_default="0"),
    )
    op.add_column(
        "order_items",
        sa.Column("discount_amount_usd", sa.Float(), nullable=False, server_default="0"),
    )

    op.add_column(
        "quotationrecord",
        sa.Column("gross_total_usd", sa.Float(), nullable=False, server_default="0"),
    )
    op.add_column(
        "quotationrecord",
        sa.Column("discount_amount_usd", sa.Float(), nullable=False, server_default="0"),
    )
    op.add_column(
        "quotationrecord",
        sa.Column("client_discount_percent", sa.Float(), nullable=False, server_default="0"),
    )


def downgrade() -> None:
    op.drop_column("quotationrecord", "client_discount_percent")
    op.drop_column("quotationrecord", "discount_amount_usd")
    op.drop_column("quotationrecord", "gross_total_usd")

    op.drop_column("order_items", "discount_amount_usd")
    op.drop_column("order_items", "discount_percent")
    op.drop_column("order_items", "gross_subtotal_usd")
    op.drop_column("order_items", "list_price_usd")

    op.drop_column("orders", "client_discount_percent")
    op.drop_column("orders", "discount_amount_usd")
    op.drop_column("orders", "gross_amount_usd")

    op.drop_column("client", "discount_percent")
