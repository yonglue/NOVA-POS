"""Custom payment channels and order channel label snapshot.

Revision ID: f3a9c2d7e1b4
Revises: a7b8c9d0e1f2
Create Date: 2026-12-30
"""

from alembic import op
import sqlalchemy as sa


revision = "f3a9c2d7e1b4"
down_revision = "a7b8c9d0e1f2"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "payment_channels",
        sa.Column("id", sa.Integer(), primary_key=True, nullable=False),
        sa.Column("name", sa.String(length=60), nullable=False),
        sa.Column("currency", sa.String(length=8), nullable=False, server_default="Bs"),
        sa.Column("requires_reference", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column("sort_order", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("created_at", sa.DateTime(), nullable=True),
        sa.Column("updated_at", sa.DateTime(), nullable=True),
    )
    op.add_column(
        "orders",
        sa.Column("custom_payment_labels", sa.Text(), nullable=True),
    )


def downgrade():
    op.drop_column("orders", "custom_payment_labels")
    op.drop_table("payment_channels")
