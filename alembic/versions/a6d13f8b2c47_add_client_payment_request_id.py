"""add idempotency key to client payments

Revision ID: a6d13f8b2c47
Revises: d41969b068fa
Create Date: 2026-11-13
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "a6d13f8b2c47"
down_revision: Union[str, Sequence[str], None] = "d41969b068fa"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def _tables(bind):
    return set(sa.inspect(bind).get_table_names())


def _columns(bind, table):
    inspector = sa.inspect(bind)
    if table not in inspector.get_table_names():
        return set()
    return {column["name"] for column in inspector.get_columns(table)}


def _indexes(bind, table):
    inspector = sa.inspect(bind)
    if table not in inspector.get_table_names():
        return set()
    return {index["name"] for index in inspector.get_indexes(table)}


def upgrade() -> None:
    bind = op.get_bind()
    table = "clientpaymentrecord"
    if table not in _tables(bind):
        return

    if "request_id" not in _columns(bind, table):
        op.add_column(table, sa.Column("request_id", sa.String(length=64), nullable=True))
    if "ix_clientpaymentrecord_request_id" not in _indexes(bind, table):
        op.create_index(
            "ix_clientpaymentrecord_request_id",
            table,
            ["request_id"],
            unique=True,
        )


def downgrade() -> None:
    bind = op.get_bind()
    table = "clientpaymentrecord"
    if table not in _tables(bind):
        return

    if "ix_clientpaymentrecord_request_id" in _indexes(bind, table):
        op.drop_index("ix_clientpaymentrecord_request_id", table_name=table)
    if "request_id" in _columns(bind, table):
        op.drop_column(table, "request_id")
