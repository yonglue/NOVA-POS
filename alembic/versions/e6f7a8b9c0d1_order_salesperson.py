"""orders: salesperson 字段，区分协作挂单的录单业绩与收银出单人

Revision ID: e6f7a8b9c0d1
Revises: a9f8e7d6c5b4
Create Date: 2026-12-20
"""

import sqlalchemy as sa
from alembic import op

revision = "e6f7a8b9c0d1"
down_revision = "a9f8e7d6c5b4"
branch_labels = None
depends_on = None

TABLE = "orders"
COLUMN = "salesperson"
INDEX = "ix_orders_salesperson"


def _has_column() -> bool:
    insp = sa.inspect(op.get_bind())
    if TABLE not in insp.get_table_names():
        return False
    return any(col["name"] == COLUMN for col in insp.get_columns(TABLE))


def _has_index() -> bool:
    insp = sa.inspect(op.get_bind())
    if TABLE not in insp.get_table_names():
        return False
    return any(idx["name"] == INDEX for idx in insp.get_indexes(TABLE))


def upgrade() -> None:
    if not _has_column():
        op.add_column(TABLE, sa.Column(COLUMN, sa.String(length=100), nullable=True))
    if not _has_index():
        op.create_index(INDEX, TABLE, [COLUMN], unique=False)


def downgrade() -> None:
    if _has_index():
        op.drop_index(INDEX, table_name=TABLE)
    if _has_column():
        op.drop_column(TABLE, COLUMN)
