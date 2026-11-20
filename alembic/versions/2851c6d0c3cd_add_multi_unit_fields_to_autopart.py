"""add multi-unit fields to autopart

Revision ID: 2851c6d0c3cd
Revises: b2c4d6e8f0a1
Create Date: 2026-11-11 20:27:30.065610

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
import sqlmodel


# revision identifiers, used by Alembic.
revision: str = '2851c6d0c3cd'
down_revision: Union[str, Sequence[str], None] = 'b2c4d6e8f0a1'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    columns = {
        column["name"] for column in sa.inspect(op.get_bind()).get_columns("autopart")
    }
    new_columns = (
        sa.Column("base_unit", sa.String(length=50), nullable=False, server_default="个"),
        sa.Column("packaging_unit", sa.String(length=50), nullable=False, server_default="箱"),
        sa.Column("packaging_qty", sa.Integer(), nullable=False, server_default="1"),
    )
    for column in new_columns:
        if column.name not in columns:
            op.add_column("autopart", column)


def downgrade() -> None:
    """Downgrade schema."""
    columns = {
        column["name"] for column in sa.inspect(op.get_bind()).get_columns("autopart")
    }
    for column in ("packaging_qty", "packaging_unit", "base_unit"):
        if column in columns:
            op.drop_column("autopart", column)
