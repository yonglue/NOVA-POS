"""add operator to quotationrecord

Revision ID: 8f2c4a6d9b1e
Revises: 5b8d2e4f1a3c
Create Date: 2026-11-16
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "8f2c4a6d9b1e"
down_revision: Union[str, Sequence[str], None] = "5b8d2e4f1a3c"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def _columns(bind, table):
    inspector = sa.inspect(bind)
    if table not in inspector.get_table_names():
        return set()
    return {column["name"] for column in inspector.get_columns(table)}


def upgrade() -> None:
    bind = op.get_bind()
    if "operator" not in _columns(bind, "quotationrecord"):
        op.add_column(
            "quotationrecord",
            sa.Column("operator", sa.String(length=100), nullable=True),
        )


def downgrade() -> None:
    if "operator" in _columns(op.get_bind(), "quotationrecord"):
        with op.batch_alter_table("quotationrecord") as batch_op:
            batch_op.drop_column("operator")
