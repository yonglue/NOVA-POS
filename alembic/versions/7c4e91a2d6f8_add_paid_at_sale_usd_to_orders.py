"""add paid_at_sale_usd to orders

Revision ID: 7c4e91a2d6f8
Revises: b5d9e3f7a1c8
Create Date: 2026-11-11
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "7c4e91a2d6f8"
down_revision: Union[str, Sequence[str], None] = "b5d9e3f7a1c8"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def _columns(bind, table):
    inspector = sa.inspect(bind)
    if table not in inspector.get_table_names():
        return set()
    return {column["name"] for column in inspector.get_columns(table)}


def upgrade() -> None:
    bind = op.get_bind()
    if "paid_at_sale_usd" not in _columns(bind, "orders"):
        op.add_column(
            "orders",
            sa.Column("paid_at_sale_usd", sa.Float(), nullable=True),
        )
        op.execute(
            sa.text(
                "UPDATE orders SET paid_at_sale_usd = paid_amount_usd"
            )
        )
        with op.batch_alter_table("orders") as batch_op:
            batch_op.alter_column(
                "paid_at_sale_usd",
                existing_type=sa.Float(),
                nullable=False,
            )


def downgrade() -> None:
    if "paid_at_sale_usd" in _columns(op.get_bind(), "orders"):
        op.drop_column("orders", "paid_at_sale_usd")
