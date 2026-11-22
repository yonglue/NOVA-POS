"""shift auto-open and pending opening float

显式开班为主；第一笔销售自动开班时标记 opened_automatically 与
opening_float_pending，收银员补录期初备用金后清除待补标记。

Revision ID: a8b9c0d1e2f3
Revises: f7b8c9d0e1a2
Create Date: 2026-11-22
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "a8b9c0d1e2f3"
down_revision: Union[str, Sequence[str], None] = "f7b8c9d0e1a2"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "cashregistersession",
        sa.Column("opened_automatically", sa.Boolean(), nullable=False, server_default=sa.false()),
    )
    op.add_column(
        "cashregistersession",
        sa.Column("opening_float_pending", sa.Boolean(), nullable=False, server_default=sa.false()),
    )


def downgrade() -> None:
    op.drop_column("cashregistersession", "opening_float_pending")
    op.drop_column("cashregistersession", "opened_automatically")
