"""Separate operational sales channel from sale_mode.

Facturación history/cierre must be isolated, while Detal/Mayor history includes
fiscal orders. sale_mode stays retail/wholesale for pricing and stock; the new
sales_channel records which workstation/ledger owns the order.
"""
from alembic import op
import sqlalchemy as sa

revision = "b5a6c7d8e9f0"
down_revision = "e0f1a2b3c4d5"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "orders",
        sa.Column("sales_channel", sa.String(length=20), nullable=False, server_default="detal"),
    )
    op.create_index("ix_orders_sales_channel", "orders", ["sales_channel"])
    # Backfill historical data: fiscal invoice first, then wholesale/retail.
    op.execute(
        """
        UPDATE orders
        SET sales_channel = CASE
            WHEN document_kind = 'FISCAL_INVOICE' THEN 'fiscal'
            WHEN sale_mode = 'mayor' THEN 'mayor'
            ELSE 'detal'
        END
        """
    )


def downgrade() -> None:
    op.drop_index("ix_orders_sales_channel", table_name="orders")
    op.drop_column("orders", "sales_channel")
