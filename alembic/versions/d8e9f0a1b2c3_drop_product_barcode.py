"""删除商品条码字段

Revision ID: d8e9f0a1b2c3
Revises: c7d8e9f0a1b2
Create Date: 2026-12-08

商品只保留 OEM 作为业务编码；标签上的条码由 OEM 生成。
删除前请先备份 products.id / oem / barcode。
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "d8e9f0a1b2c3"
down_revision: Union[str, Sequence[str], None] = "c7d8e9f0a1b2"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

INDEX_NAME = "uq_product_barcode"


def _index_exists(name: str, table: str) -> bool:
    inspector = sa.inspect(op.get_bind())
    return any(index.get("name") == name for index in inspector.get_indexes(table))


def upgrade() -> None:
    if _index_exists(INDEX_NAME, "products"):
        op.drop_index(INDEX_NAME, table_name="products")
    with op.batch_alter_table("products") as batch_op:
        batch_op.drop_column("barcode")


def downgrade() -> None:
    with op.batch_alter_table("products") as batch_op:
        batch_op.add_column(sa.Column("barcode", sa.String(), nullable=True))
    op.create_index(INDEX_NAME, "products", ["barcode"], unique=True)
