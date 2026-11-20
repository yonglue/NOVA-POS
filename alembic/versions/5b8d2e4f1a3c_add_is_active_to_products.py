"""add is_active to products

Revision ID: 5b8d2e4f1a3c
Revises: 3a7c9f1b2d4e
Create Date: 2026-11-16
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "5b8d2e4f1a3c"
down_revision: Union[str, Sequence[str], None] = "3a7c9f1b2d4e"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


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
    if "is_active" not in _columns(bind, "products"):
        op.add_column(
            "products",
            sa.Column(
                "is_active",
                sa.Boolean(),
                nullable=False,
                server_default=sa.text("true"),
            ),
        )
    if "ix_products_is_active" not in _indexes(bind, "products"):
        op.create_index(
            "ix_products_is_active", "products", ["is_active"], unique=False
        )


def downgrade() -> None:
    bind = op.get_bind()
    if "ix_products_is_active" in _indexes(bind, "products"):
        op.drop_index("ix_products_is_active", table_name="products")
    if "is_active" in _columns(bind, "products"):
        with op.batch_alter_table("products") as batch_op:
            batch_op.drop_column("is_active")
