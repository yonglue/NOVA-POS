"""Pago Móvil reference dedup and manual verification fields.

Revision ID: a7b8c9d0e1f2
Revises: e9a4b2d6f3c5
Create Date: 2026-12-30
"""

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = "a7b8c9d0e1f2"
down_revision = "e9a4b2d6f3c5"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column(
        "orders",
        sa.Column("pago_movil_reference_norm", sa.String(length=64), nullable=True),
    )
    op.add_column(
        "orders",
        sa.Column(
            "pago_movil_amount_bs",
            sa.Float(),
            nullable=False,
            server_default="0.0",
        ),
    )
    op.add_column(
        "orders",
        sa.Column(
            "pago_movil_verified",
            sa.Boolean(),
            nullable=False,
            server_default=sa.text("false"),
        ),
    )
    op.add_column(
        "orders",
        sa.Column("pago_movil_verified_by", sa.String(length=100), nullable=True),
    )
    op.add_column(
        "orders",
        sa.Column("pago_movil_verified_at", sa.DateTime(), nullable=True),
    )
    op.create_index(
        "ux_orders_pago_movil_reference_norm",
        "orders",
        ["pago_movil_reference_norm"],
        unique=True,
        postgresql_where=sa.text("pago_movil_reference_norm IS NOT NULL"),
        sqlite_where=sa.text("pago_movil_reference_norm IS NOT NULL"),
    )


def downgrade():
    op.drop_index("ux_orders_pago_movil_reference_norm", table_name="orders")
    op.drop_column("orders", "pago_movil_verified_at")
    op.drop_column("orders", "pago_movil_verified_by")
    op.drop_column("orders", "pago_movil_verified")
    op.drop_column("orders", "pago_movil_amount_bs")
    op.drop_column("orders", "pago_movil_reference_norm")
