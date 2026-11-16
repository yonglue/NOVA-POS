"""reconcile schema: restore dropped indexes and missing columns

Revision ID: c9f3a1b7e2d4
Revises: f1a2b3c4d5e6
Create Date: 2026-11-07

为什么需要这一版：
    历史迁移里 rev1 建了 5 个性能索引，rev2 又把它们 drop 掉了；
    PostgreSQL 上已经跑过 rev2 的库，索引是真的没了。
    本版本按「缺什么补什么」的方式收敛，SQLite / PostgreSQL 均可执行，
    并且可重复执行。
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "c9f3a1b7e2d4"
down_revision: Union[str, Sequence[str], None] = "f1a2b3c4d5e6"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

COLUMNS = [
    ("orders", "payment_splits", sa.String(), dict(nullable=True)),
    ("clientpaymentrecord", "client_id", sa.Integer(), dict(nullable=True)),
    ("inventorytransaction", "part_id", sa.Integer(), dict(nullable=True)),
    ("inventorytransaction", "balance_after", sa.Integer(), dict(nullable=True)),
    ("adminuser", "token_version", sa.Integer(), dict(nullable=False, server_default="0")),
    ("staffuser", "token_version", sa.Integer(), dict(nullable=False, server_default="0")),
]

INDEXES = [
    ("ix_clientpaymentrecord_client_id", "clientpaymentrecord", ["client_id"]),
    ("ix_order_items_order_id", "order_items", ["order_id"]),
    ("ix_orders_status_created", "orders", ["status", "created_at"]),
    ("ix_orders_due_date", "orders", ["due_date"]),
    ("ix_orders_client_payment", "orders", ["client_id", "payment_status"]),
    ("ix_po_supplier_status", "purchase_orders", ["supplier_id", "status"]),
]


def _columns(bind, table):
    insp = sa.inspect(bind)
    if table not in insp.get_table_names():
        return set()
    return {c["name"] for c in insp.get_columns(table)}


def _indexes(bind, table):
    insp = sa.inspect(bind)
    if table not in insp.get_table_names():
        return set()
    return {i["name"] for i in insp.get_indexes(table)}


def upgrade() -> None:
    bind = op.get_bind()

    for table, column, type_, kwargs in COLUMNS:
        if column not in _columns(bind, table):
            op.add_column(table, sa.Column(column, type_, **kwargs))

    for name, table, cols in INDEXES:
        if name not in _indexes(bind, table):
            op.create_index(name, table, cols, unique=False)


def downgrade() -> None:
    # 收敛型迁移：不主动回退（回退会重新制造索引缺失）
    pass
