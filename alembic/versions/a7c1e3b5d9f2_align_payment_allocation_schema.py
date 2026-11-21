"""align payment allocation schema metadata

Revision ID: a7c1e3b5d9f2
Revises: b4f6a8c0d2e1
Create Date: 2026-11-21
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "a7c1e3b5d9f2"
down_revision: Union[str, Sequence[str], None] = "b4f6a8c0d2e1"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

ALLOCATION_TABLES = (
    ("client_payment_allocations", "ix_cpa_effective"),
    ("supplier_payment_allocations", "ix_spa_effective"),
)


def _existing_tables() -> set[str]:
    return set(sa.inspect(op.get_bind()).get_table_names())


def _existing_indexes(table: str) -> set[str]:
    return {idx["name"] for idx in sa.inspect(op.get_bind()).get_indexes(table)}


def upgrade() -> None:
    tables = _existing_tables()
    bind = op.get_bind()
    for table, extra_index in ALLOCATION_TABLES:
        if table not in tables:
            continue
        # 老库可能允许 NULL；先补值，再收紧约束。
        if bind.dialect.name == "postgresql":
            op.execute(f"UPDATE {table} SET created_at = now() WHERE created_at IS NULL")
        else:
            op.execute(
                f"UPDATE {table} SET created_at = CURRENT_TIMESTAMP WHERE created_at IS NULL"
            )
        if bind.dialect.name == "sqlite":
            with op.batch_alter_table(table) as batch:
                batch.alter_column("created_at", existing_type=sa.DateTime(), nullable=False)
        else:
            op.alter_column(table, "created_at", existing_type=sa.DateTime(), nullable=False)
        if extra_index in _existing_indexes(table):
            op.drop_index(extra_index, table_name=table)


def downgrade() -> None:
    tables = _existing_tables()
    bind = op.get_bind()
    for table, extra_index in ALLOCATION_TABLES:
        if table not in tables:
            continue
        if bind.dialect.name == "sqlite":
            with op.batch_alter_table(table) as batch:
                batch.alter_column("created_at", existing_type=sa.DateTime(), nullable=True)
        else:
            op.alter_column(table, "created_at", existing_type=sa.DateTime(), nullable=True)
        if extra_index not in _existing_indexes(table):
            op.create_index(extra_index, table, ["effective_date"])
