"""add bcv_rate snapshot to purchase_orders

Revision ID: e3c9b1d4f2a7
Revises: d7e8f9a0b1c2
Create Date: 2026-11-19
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "e3c9b1d4f2a7"
down_revision: Union[str, Sequence[str], None] = "d7e8f9a0b1c2"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    if "purchase_orders" not in set(inspector.get_table_names()):
        return
    existing = {col["name"] for col in inspector.get_columns("purchase_orders")}
    if "bcv_rate" in existing:
        return
    op.add_column("purchase_orders", sa.Column("bcv_rate", sa.Float(), nullable=True))


def downgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    if "purchase_orders" not in set(inspector.get_table_names()):
        return
    existing = {col["name"] for col in inspector.get_columns("purchase_orders")}
    if "bcv_rate" not in existing:
        return
    with op.batch_alter_table("purchase_orders") as batch:
        batch.drop_column("bcv_rate")
