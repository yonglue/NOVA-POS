"""add foreign keys and unify datetime fields

Revision ID: 24a553950624
Revises: dda732b170ca
Create Date: 2026-11-06 22:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '24a553950624'
down_revision: Union[str, Sequence[str], None] = 'dda732b170ca'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    # 1. 强制类型转换 (使用 USING 语法)
    tables_to_convert = [
        'adminuser', 'client', 'clientpaymentrecord', 
        'inventorytransaction', 'quotationrecord'
    ]
    for table in tables_to_convert:
        op.execute(f'ALTER TABLE {table} ALTER COLUMN timestamp TYPE timestamp without time zone USING timestamp::timestamp without time zone;')

    # 2. 添加外键关联
    op.execute('ALTER TABLE clientpaymentrecord ADD CONSTRAINT fk_clientpaymentrecord_client_id FOREIGN KEY (client_id) REFERENCES client(id);')
    op.execute('ALTER TABLE inventorytransaction ADD CONSTRAINT fk_inventorytransaction_part_id FOREIGN KEY (part_id) REFERENCES autopart(id);')
    op.execute('ALTER TABLE order_items ADD CONSTRAINT fk_order_items_part_id FOREIGN KEY (part_id) REFERENCES autopart(id);')
    op.execute('ALTER TABLE orders ADD CONSTRAINT fk_orders_client_id FOREIGN KEY (client_id) REFERENCES client(id);')

    # 3. 修复被 Alembic 误删的索引
    op.execute('CREATE INDEX IF NOT EXISTS ix_po_supplier_status ON purchase_orders(supplier_id, status);')


def downgrade() -> None:
    """Downgrade schema."""
    # 这里的降级逻辑为了安全，通常仅做注释，因为类型无法无损退回到字符串
    pass
