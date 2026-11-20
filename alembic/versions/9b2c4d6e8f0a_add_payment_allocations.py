"""add AR/AP payment allocations

Revision ID: 9b2c4d6e8f0a
Revises: 8f2c4a6d9b1e
Create Date: 2026-11-18
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "9b2c4d6e8f0a"
down_revision: Union[str, Sequence[str], None] = "8f2c4a6d9b1e"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def _tables(bind):
    return set(sa.inspect(bind).get_table_names())


def upgrade() -> None:
    bind = op.get_bind()
    tables = _tables(bind)

    if "client_payment_allocations" not in tables:
        op.create_table(
            "client_payment_allocations",
            sa.Column("id", sa.Integer(), primary_key=True, nullable=False),
            sa.Column("payment_id", sa.Integer(), sa.ForeignKey("clientpaymentrecord.id"), nullable=False),
            sa.Column("order_id", sa.Integer(), sa.ForeignKey("orders.id"), nullable=False),
            sa.Column("amount_usd", sa.Float(), nullable=False),
            sa.Column("effective_date", sa.Date(), nullable=False),
            sa.Column("allocation_type", sa.String(length=20), nullable=False, server_default="FIFO"),
            sa.Column("reconstructed", sa.Boolean(), nullable=False, server_default=sa.text("false")),
            sa.Column("created_at", sa.DateTime(), nullable=True),
        )
        op.create_index("ix_cpa_order_effective", "client_payment_allocations", ["order_id", "effective_date"])
        op.create_index("ix_cpa_payment", "client_payment_allocations", ["payment_id"])
        op.create_index("ix_cpa_effective", "client_payment_allocations", ["effective_date"])

    if "supplier_payment_allocations" not in tables:
        op.create_table(
            "supplier_payment_allocations",
            sa.Column("id", sa.Integer(), primary_key=True, nullable=False),
            sa.Column("payment_id", sa.Integer(), sa.ForeignKey("supplierpaymentrecord.id"), nullable=False),
            sa.Column("purchase_order_id", sa.Integer(), sa.ForeignKey("purchase_orders.id"), nullable=False),
            sa.Column("amount_usd", sa.Float(), nullable=False),
            sa.Column("effective_date", sa.Date(), nullable=False),
            sa.Column("allocation_type", sa.String(length=20), nullable=False, server_default="FIFO"),
            sa.Column("reconstructed", sa.Boolean(), nullable=False, server_default=sa.text("false")),
            sa.Column("created_at", sa.DateTime(), nullable=True),
        )
        op.create_index("ix_spa_po_effective", "supplier_payment_allocations", ["purchase_order_id", "effective_date"])
        op.create_index("ix_spa_payment", "supplier_payment_allocations", ["payment_id"])
        op.create_index("ix_spa_effective", "supplier_payment_allocations", ["effective_date"])


def downgrade() -> None:
    bind = op.get_bind()
    tables = _tables(bind)
    if "supplier_payment_allocations" in tables:
        op.drop_table("supplier_payment_allocations")
    if "client_payment_allocations" in tables:
        op.drop_table("client_payment_allocations")
