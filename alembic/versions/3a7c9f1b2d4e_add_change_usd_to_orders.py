"""add change_usd to orders

Revision ID: 3a7c9f1b2d4e
Revises: c8d7f0a3b91e
Create Date: 2026-11-16
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "3a7c9f1b2d4e"
down_revision: Union[str, Sequence[str], None] = "c8d7f0a3b91e"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def _columns(bind, table):
    inspector = sa.inspect(bind)
    if table not in inspector.get_table_names():
        return set()
    return {column["name"] for column in inspector.get_columns(table)}


def upgrade() -> None:
    bind = op.get_bind()
    if "change_usd" not in _columns(bind, "orders"):
        op.add_column(
            "orders",
            sa.Column(
                "change_usd",
                sa.Float(),
                nullable=False,
                server_default="0.0",
            ),
        )


def downgrade() -> None:
    if "change_usd" in _columns(op.get_bind(), "orders"):
        with op.batch_alter_table("orders") as batch_op:
            batch_op.drop_column("change_usd")
