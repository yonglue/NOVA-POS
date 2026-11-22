"""add wholesale fields to orders

Revision ID: d7a2f4c9e6b1
Revises: c4d8e2f6a1b9
Create Date: 2026-11-20

批发开单：单据级账期、送货日期/地址、客户订单号。
全部可空，POS 现结单保持 None，历史数据不需要回填。
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "d7a2f4c9e6b1"
down_revision: Union[str, None] = "c4d8e2f6a1b9"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("orders", sa.Column("payment_terms_days", sa.Integer(), nullable=True))
    op.add_column("orders", sa.Column("delivery_date", sa.Date(), nullable=True))
    op.add_column("orders", sa.Column("delivery_address", sa.Text(), nullable=True))
    op.add_column("orders", sa.Column("client_ref", sa.String(length=100), nullable=True))


def downgrade() -> None:
    op.drop_column("orders", "client_ref")
    op.drop_column("orders", "delivery_address")
    op.drop_column("orders", "delivery_date")
    op.drop_column("orders", "payment_terms_days")
