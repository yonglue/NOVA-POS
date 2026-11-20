"""add token_version to adminuser and staffuser

Revision ID: f1a2b3c4d5e6
Revises: 39ae7a74192d
Create Date: 2026-11-07

历史库（表由 create_all 建的）已经有这两列，直接 ADD COLUMN 会报 duplicate column。
这里改成先探针、再变更，保持幂等。
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "f1a2b3c4d5e6"
down_revision: Union[str, None] = "39ae7a74192d"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def _columns(bind, table):
    insp = sa.inspect(bind)
    if table not in insp.get_table_names():
        return set()
    return {c["name"] for c in insp.get_columns(table)}


def upgrade() -> None:
    bind = op.get_bind()
    for table in ("adminuser", "staffuser"):
        if "token_version" not in _columns(bind, table):
            op.add_column(
                table,
                sa.Column("token_version", sa.Integer(), nullable=False, server_default="0"),
            )


def downgrade() -> None:
    bind = op.get_bind()
    for table in ("staffuser", "adminuser"):
        if "token_version" in _columns(bind, table):
            op.drop_column(table, "token_version")
