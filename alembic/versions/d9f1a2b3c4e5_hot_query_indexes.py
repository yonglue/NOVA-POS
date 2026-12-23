"""add missing hot-query single-column indexes

Revision ID: d9f1a2b3c4e5
Revises: c8e4d2a1f9b7
Create Date: 2026-12-23
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "d9f1a2b3c4e5"
down_revision: Union[str, None] = "c8e4d2a1f9b7"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

_INDEXES = (
    ("purchase_orders", "ix_purchase_orders_due_date", ["due_date"]),
    ("order_refund_records", "ix_order_refund_records_created_at", ["created_at"]),
    ("cashregistersession", "ix_cashregistersession_status", ["status"]),
    ("expenses", "ix_expenses_expense_date", ["expense_date"]),
    ("auditlog", "ix_auditlog_action", ["action"]),
)


def _has_index(table: str, index_name: str) -> bool:
    bind = op.get_bind()
    insp = sa.inspect(bind)
    if not insp.has_table(table):
        return False
    return any(idx["name"] == index_name for idx in insp.get_indexes(table))


def upgrade() -> None:
    for table, index_name, columns in _INDEXES:
        if not _has_index(table, index_name):
            op.create_index(index_name, table, columns, unique=False)


def downgrade() -> None:
    for table, index_name, _columns in reversed(_INDEXES):
        if _has_index(table, index_name):
            op.drop_index(index_name, table_name=table)
