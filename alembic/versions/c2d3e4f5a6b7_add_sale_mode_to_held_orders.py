"""add sale_mode to held orders

Revision ID: c2d3e4f5a6b7
Revises: b1c2d3e4f5a6
Create Date: 2026-11-27
"""
from alembic import op
import sqlalchemy as sa

revision = "c2d3e4f5a6b7"
down_revision = "b1c2d3e4f5a6"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "held_orders",
        sa.Column("sale_mode", sa.String(length=20), nullable=False, server_default="detal"),
    )


def downgrade() -> None:
    op.drop_column("held_orders", "sale_mode")
