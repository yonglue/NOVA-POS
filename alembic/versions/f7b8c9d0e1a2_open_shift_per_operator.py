"""open shift per operator

收银员固定自己的钱箱：允许多个收银员同时开班，
但同一 operator 最多只能有一个 OPEN 班次。

Revision ID: f7b8c9d0e1a2
Revises: e5f6a7b8c9d0
Create Date: 2026-11-22
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "f7b8c9d0e1a2"
down_revision: Union[str, Sequence[str], None] = "e5f6a7b8c9d0"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.drop_index("ux_cashregistersession_open", table_name="cashregistersession")
    op.create_index(
        "ux_cashregistersession_open",
        "cashregistersession",
        ["operator", "status"],
        unique=True,
        postgresql_where=sa.text("status = 'OPEN'"),
        sqlite_where=sa.text("status = 'OPEN'"),
    )


def downgrade() -> None:
    op.drop_index("ux_cashregistersession_open", table_name="cashregistersession")
    op.create_index(
        "ux_cashregistersession_open",
        "cashregistersession",
        ["status"],
        unique=True,
        postgresql_where=sa.text("status = 'OPEN'"),
        sqlite_where=sa.text("status = 'OPEN'"),
    )
