"""rename autopart to products"""
from typing import Sequence, Union
from alembic import op

revision: str = 'd41969b068fa'
down_revision: Union[str, Sequence[str], None] = '45e9fa82d51a'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

def upgrade() -> None:
    # 1. 删除旧索引
    op.drop_index('ix_autopart_oem', table_name='autopart')
    op.drop_index('uq_autopart_barcode', table_name='autopart')
    op.drop_index('uq_autopart_oem_brand', table_name='autopart')

    # 2. 改表名
    op.rename_table('autopart', 'products')

    # 3. 重建新索引
    op.create_index('ix_products_oem', 'products', ['oem'])
    op.create_index('uq_product_barcode', 'products', ['barcode'], unique=True)
    op.create_index('uq_product_oem_brand', 'products', ['oem', 'brand'], unique=True)


def downgrade() -> None:
    op.drop_index('uq_product_oem_brand', table_name='products')
    op.drop_index('uq_product_barcode', table_name='products')
    op.drop_index('ix_products_oem', table_name='products')
    op.rename_table('products', 'autopart')
    op.create_index('uq_autopart_oem_brand', 'autopart', ['oem', 'brand'], unique=True)
    op.create_index('uq_autopart_barcode', 'autopart', ['barcode'], unique=True)
    op.create_index('ix_autopart_oem', 'autopart', ['oem'])
