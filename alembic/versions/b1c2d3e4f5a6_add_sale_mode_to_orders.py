"""add sale_mode to orders

Revision ID: b1c2d3e4f5a6
Revises: a7c1d2e3f4b5
Create Date: 2026-11-27
"""
from alembic import op
import sqlalchemy as sa

revision = "b1c2d3e4f5a6"
down_revision = "a7c1d2e3f4b5"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "orders",
        sa.Column(
            "sale_mode",
            sa.String(length=20),
            nullable=False,
            server_default="detal",
        ),
    )
    op.create_index("ix_orders_sale_mode", "orders", ["sale_mode"], unique=False)


def downgrade() -> None:
    op.drop_index("ix_orders_sale_mode", table_name="orders")
    op.drop_column("orders", "sale_mode")
