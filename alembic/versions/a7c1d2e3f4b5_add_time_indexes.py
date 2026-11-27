"""时间查询索引

Revision ID: a7c1d2e3f4b5
Revises: e9f3b7c1a5d2
Create Date: 2026-11-26

回款/库存流水/采购单按时间过滤在真实库已出现明显 seq scan，补单列索引。
"""

from alembic import op

revision = "a7c1d2e3f4b5"
down_revision = "e9f3b7c1a5d2"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_index(
        "ix_clientpaymentrecord_timestamp",
        "clientpaymentrecord",
        ["timestamp"],
        unique=False,
    )
    op.create_index(
        "ix_inventorytransaction_timestamp",
        "inventorytransaction",
        ["timestamp"],
        unique=False,
    )
    op.create_index(
        "ix_purchase_orders_created_at",
        "purchase_orders",
        ["created_at"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index("ix_purchase_orders_created_at", table_name="purchase_orders")
    op.drop_index("ix_inventorytransaction_timestamp", table_name="inventorytransaction")
    op.drop_index("ix_clientpaymentrecord_timestamp", table_name="clientpaymentrecord")
