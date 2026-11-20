"""normalize received purchase-order status

Revision ID: c8d7f0a3b91e
Revises: a6d13f8b2c47
Create Date: 2026-11-13
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "c8d7f0a3b91e"
down_revision: Union[str, Sequence[str], None] = "a6d13f8b2c47"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    bind = op.get_bind()
    if sa.inspect(bind).has_table("purchase_orders"):
        op.execute(
            sa.text(
                "UPDATE purchase_orders SET status = 'RECEIVED' "
                "WHERE status = 'received'"
            )
        )


def downgrade() -> None:
    bind = op.get_bind()
    if sa.inspect(bind).has_table("purchase_orders"):
        op.execute(
            sa.text(
                "UPDATE purchase_orders SET status = 'received' "
                "WHERE status = 'RECEIVED'"
            )
        )
