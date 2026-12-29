"""multi-store P2：分店独立价目 store_prices

Revision ID: e7a8b9c0d1e2
Revises: d6f7a8b9c0d1
Create Date: 2026-12-29
"""

import sqlalchemy as sa
from alembic import op

revision = "e7a8b9c0d1e2"
down_revision = "d6f7a8b9c0d1"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "store_prices",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("store_id", sa.Integer(), nullable=False),
        sa.Column("product_id", sa.Integer(), nullable=False),
        sa.Column("price", sa.Float(), nullable=False, server_default="0"),
        sa.Column("mayorista_price", sa.Float(), nullable=False, server_default="0"),
        sa.Column("mayor2_price", sa.Float(), nullable=False, server_default="0"),
        sa.Column("mayor3_price", sa.Float(), nullable=False, server_default="0"),
        sa.Column("updated_at", sa.String(length=40), nullable=False, server_default=""),
        sa.ForeignKeyConstraint(["store_id"], ["stores.id"]),
        sa.ForeignKeyConstraint(["product_id"], ["products.id"]),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("store_id", "product_id", name="uq_store_price_store_product"),
    )
    op.create_index("ix_store_prices_store_id", "store_prices", ["store_id"])
    op.create_index("ix_store_prices_product_id", "store_prices", ["product_id"])


def downgrade() -> None:
    op.drop_index("ix_store_prices_product_id", table_name="store_prices")
    op.drop_index("ix_store_prices_store_id", table_name="store_prices")
    op.drop_table("store_prices")
