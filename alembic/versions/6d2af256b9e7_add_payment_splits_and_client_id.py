"""add payment_splits and client_id

Revision ID: 6d2af256b9e7
Revises: 8d4738dec4d2
Create Date: 2026-11-06 21:25:48.388234

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '6d2af256b9e7'
down_revision: Union[str, Sequence[str], None] = '8d4738dec4d2'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    # 1. 使用原生 SQL 加列，带 IF NOT EXISTS，防止重复报错
    op.execute('ALTER TABLE orders ADD COLUMN IF NOT EXISTS payment_splits VARCHAR')
    op.execute('ALTER TABLE clientpaymentrecord ADD COLUMN IF NOT EXISTS client_id INTEGER')

    # 2. 创建索引，带 if_not_exists=True
    op.create_index('ix_clientpaymentrecord_client_id', 'clientpaymentrecord', ['client_id'], unique=False, if_not_exists=True)
    op.create_index('ix_order_items_order_id', 'order_items', ['order_id'], unique=False, if_not_exists=True)
    op.create_index('ix_orders_status_created', 'orders', ['status', 'created_at'], unique=False, if_not_exists=True)
    op.create_index('ix_orders_due_date', 'orders', ['due_date'], unique=False, if_not_exists=True)
    op.create_index('ix_orders_client_payment', 'orders', ['client_id', 'payment_status'], unique=False, if_not_exists=True)
    op.create_index('ix_po_supplier_status', 'purchase_orders', ['supplier_id', 'status'], unique=False, if_not_exists=True)


def downgrade() -> None:
    """Downgrade schema."""
    # 这里的 drop 也是带 if_exists 的
    op.execute('DROP INDEX IF EXISTS ix_po_supplier_status')
    op.execute('DROP INDEX IF EXISTS ix_orders_client_payment')
    op.execute('DROP INDEX IF EXISTS ix_orders_due_date')
    op.execute('DROP INDEX IF EXISTS ix_orders_status_created')
    op.execute('DROP INDEX IF EXISTS ix_order_items_order_id')
    op.execute('DROP INDEX IF EXISTS ix_clientpaymentrecord_client_id')

    op.execute('ALTER TABLE clientpaymentrecord DROP COLUMN IF EXISTS client_id')
    op.execute('ALTER TABLE orders DROP COLUMN IF EXISTS payment_splits')
