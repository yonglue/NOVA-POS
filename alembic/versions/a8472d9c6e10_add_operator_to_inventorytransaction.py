"""add operator to inventorytransaction

Revision ID: a8472d9c6e10
Revises: 91be2d5a74c3
Create Date: 2026-11-11
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "a8472d9c6e10"
down_revision: Union[str, None] = "91be2d5a74c3"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def _has_operator_column(bind) -> bool:
    inspector = sa.inspect(bind)
    if "inventorytransaction" not in inspector.get_table_names():
        return False
    return any(
        column["name"] == "operator"
        for column in inspector.get_columns("inventorytransaction")
    )


def upgrade() -> None:
    bind = op.get_bind()
    if not _has_operator_column(bind):
        op.add_column(
            "inventorytransaction",
            sa.Column("operator", sa.String(length=100), nullable=True),
        )


def downgrade() -> None:
    bind = op.get_bind()
    if _has_operator_column(bind):
        op.drop_column("inventorytransaction", "operator")
