"""add batch fields to inventorytransaction

Revision ID: b2c4d6e8f0a1
Revises: a8472d9c6e10
Create Date: 2026-11-11
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "b2c4d6e8f0a1"
down_revision: Union[str, Sequence[str], None] = "a8472d9c6e10"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def _columns(bind, table):
    inspector = sa.inspect(bind)
    if table not in inspector.get_table_names():
        return set()
    return {column["name"] for column in inspector.get_columns(table)}


def upgrade() -> None:
    bind = op.get_bind()
    cols = _columns(bind, "inventorytransaction")
    
    if "batch_no" not in cols:
        op.add_column("inventorytransaction", sa.Column("batch_no", sa.String(length=64), nullable=True))
    if "reason" not in cols:
        op.add_column("inventorytransaction", sa.Column("reason", sa.String(length=100), nullable=True))


def downgrade() -> None:
    bind = op.get_bind()
    cols = _columns(bind, "inventorytransaction")
    
    if "reason" in cols:
        op.drop_column("inventorytransaction", "reason")
    if "batch_no" in cols:
        op.drop_column("inventorytransaction", "batch_no")
