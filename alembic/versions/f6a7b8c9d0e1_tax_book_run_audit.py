"""税务账本头表补生成信息与备注

Revision ID: f6a7b8c9d0e1
Revises: a9b8c7d6e5f4
Create Date: 2026-12-08
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "f6a7b8c9d0e1"
down_revision: Union[str, Sequence[str], None] = "a9b8c7d6e5f4"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("tax_book_run", sa.Column("generated_at", sa.DateTime(), nullable=True))
    op.add_column(
        "tax_book_run",
        sa.Column("generated_by", sa.String(length=100), nullable=True),
    )
    op.add_column("tax_book_run", sa.Column("notes", sa.Text(), nullable=True))


def downgrade() -> None:
    op.drop_column("tax_book_run", "notes")
    op.drop_column("tax_book_run", "generated_by")
    op.drop_column("tax_book_run", "generated_at")
