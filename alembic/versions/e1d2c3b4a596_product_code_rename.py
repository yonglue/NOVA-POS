"""去汽配化：products.oem → products.code

Revision ID: e1d2c3b4a596
Revises: f9e8d7c6b5a4
Create Date: 2026-12-13

同时重命名两个索引：
- ix_products_oem → ix_products_code
- uq_product_oem_brand → uq_product_code_brand

SQLite 不支持 ALTER COLUMN，统一走 batch_alter_table（会重建表并保留数据）。
"""

from alembic import op

revision = "e1d2c3b4a596"
down_revision = "f9e8d7c6b5a4"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.drop_index("uq_product_oem_brand", table_name="products")
    op.drop_index("ix_products_oem", table_name="products")
    with op.batch_alter_table("products") as batch:
        batch.alter_column("oem", new_column_name="code")
    op.create_index("ix_products_code", "products", ["code"], unique=False)
    op.create_index(
        "uq_product_code_brand", "products", ["code", "brand"], unique=True
    )


def downgrade() -> None:
    op.drop_index("uq_product_code_brand", table_name="products")
    op.drop_index("ix_products_code", table_name="products")
    with op.batch_alter_table("products") as batch:
        batch.alter_column("code", new_column_name="oem")
    op.create_index("ix_products_oem", "products", ["oem"], unique=False)
    op.create_index(
        "uq_product_oem_brand", "products", ["oem", "brand"], unique=True
    )
