"""add payment_splits and client_id

Revision ID: 6d2af256b9e7
Revises: 8d4738dec4d2
Create Date: 2026-11-06 21:25:48.388234

注意：原实现用了 PostgreSQL 专有的 ADD COLUMN IF NOT EXISTS，
在 SQLite（TK_DATABASE_URL 默认值）上会让 upgrade 直接失败。
现改为「先探针、再变更」，并保持幂等，可安全重跑。
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "6d2af256b9e7"
down_revision: Union[str, Sequence[str], None] = "8d4738dec4d2"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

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

    if "payment_splits" not in _columns(bind, "orders"):
        op.add_column("orders", sa.Column("payment_splits", sa.String(), nullable=True))
    if "client_id" not in _columns(bind, "clientpaymentrecord"):
        op.add_column("clientpaymentrecord", sa.Column("client_id", sa.Integer(), nullable=True))

    for name, table, cols in INDEXES:
        if name not in _indexes(bind, table):
            op.create_index(name, table, cols, unique=False)


def downgrade() -> None:
    bind = op.get_bind()
    for name, table, _cols in reversed(INDEXES):
        if name in _indexes(bind, table):
            op.drop_index(name, table_name=table)
    # SQLite 下 client_id 带外键，普通 DROP COLUMN 会被拒绝，用 batch 重建表
    cols = _columns(bind, "clientpaymentrecord")
    if "client_id" in cols:
        with op.batch_alter_table("clientpaymentrecord") as batch_op:
            batch_op.drop_column("client_id")
    if "payment_splits" in _columns(bind, "orders"):
        op.drop_column("orders", "payment_splits")
