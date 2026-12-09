"""商品内部编码：products.internal_code

Revision ID: a6b7c8d9e0f1
Revises: e4f5a6b7c8d9
Create Date: 2026-12-08
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "a6b7c8d9e0f1"
down_revision: Union[str, Sequence[str], None] = "e4f5a6b7c8d9"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "products",
        sa.Column("internal_code", sa.String(length=64), nullable=True),
    )
    op.create_index(
        "ix_products_internal_code",
        "products",
        ["internal_code"],
        unique=True,
    )


def downgrade() -> None:
    op.drop_index("ix_products_internal_code", table_name="products")
    op.drop_column("products", "internal_code")
