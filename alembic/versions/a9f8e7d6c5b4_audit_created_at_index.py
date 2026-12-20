"""auditlog: created_at 索引，加速按日期范围筛选

Revision ID: a9f8e7d6c5b4
Revises: c2e4f6a8b9d1
Create Date: 2026-12-19
"""

import sqlalchemy as sa
from alembic import op

revision = "a9f8e7d6c5b4"
down_revision = "c2e4f6a8b9d1"
branch_labels = None
depends_on = None

TABLE = "auditlog"
INDEX = "ix_auditlog_created_at"


def _has_index() -> bool:
    bind = op.get_bind()
    insp = sa.inspect(bind)
    if TABLE not in insp.get_table_names():
        return False
    return any(idx["name"] == INDEX for idx in insp.get_indexes(TABLE))


def upgrade() -> None:
    if _has_index():
        return
    op.create_index(INDEX, TABLE, ["created_at"], unique=False)


def downgrade() -> None:
    if not _has_index():
        return
    op.drop_index(INDEX, table_name=TABLE)
