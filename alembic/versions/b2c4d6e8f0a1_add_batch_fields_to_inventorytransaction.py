"""add batch movement fields to inventorytransaction

Revision ID: b2c4d6e8f0a1
Revises: a8472d9c6e10
Create Date: 2026-11-11
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "b2c4d6e8f0a1"
down_revision: Union[str, None] = "a8472d9c6e10"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "inventorytransaction",
        sa.Column("batch_no", sa.String(length=64), nullable=True),
    )
    op.add_column(
        "inventorytransaction",
        sa.Column("reason", sa.String(length=100), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("inventorytransaction", "reason")
    op.drop_column("inventorytransaction", "batch_no")
