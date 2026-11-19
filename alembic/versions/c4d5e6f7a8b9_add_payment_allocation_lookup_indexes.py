"""add single-column lookup indexes for payment allocations

Revision ID: c4d5e6f7a8b9
Revises: a1b2c3d4e5f6
Create Date: 2026-11-18
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "c4d5e6f7a8b9"
down_revision: Union[str, Sequence[str], None] = "a1b2c3d4e5f6"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

# 模型中的 index=True 会生成这些单列索引；旧迁移只建了复合索引，
# 这里补齐，保证 SQLite fresh/roundtrip 与模型 metadata 一致。
INDEXES = (
    ("client_payment_allocations", "ix_client_payment_allocations_payment_id", ["payment_id"]),
    ("client_payment_allocations", "ix_client_payment_allocations_order_id", ["order_id"]),
    ("client_payment_allocations", "ix_client_payment_allocations_effective_date", ["effective_date"]),
    ("supplier_payment_allocations", "ix_supplier_payment_allocations_payment_id", ["payment_id"]),
    ("supplier_payment_allocations", "ix_supplier_payment_allocations_purchase_order_id", ["purchase_order_id"]),
    ("supplier_payment_allocations", "ix_supplier_payment_allocations_effective_date", ["effective_date"]),
)


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    tables = set(inspector.get_table_names())
    for table, name, columns in INDEXES:
        if table not in tables:
            continue
        existing = {idx["name"] for idx in inspector.get_indexes(table)}
        if name not in existing:
            op.create_index(name, table, columns)


def downgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    tables = set(inspector.get_table_names())
    for table, name, _columns in INDEXES:
        if table not in tables:
            continue
        existing = {idx["name"] for idx in inspector.get_indexes(table)}
        if name in existing:
            op.drop_index(name, table_name=table)
