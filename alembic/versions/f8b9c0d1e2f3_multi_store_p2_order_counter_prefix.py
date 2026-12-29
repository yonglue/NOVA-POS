"""multi-store P2：订单号计数器前缀支持分店码

Revision ID: f8b9c0d1e2f3
Revises: e7a8b9c0d1e2
Create Date: 2026-12-29
"""

import sqlalchemy as sa
from alembic import op

revision = "f8b9c0d1e2f3"
down_revision = "e7a8b9c0d1e2"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("order_number_counter") as batch:
        batch.alter_column(
            "prefix", existing_type=sa.String(length=4), type_=sa.String(length=40), nullable=False
        )


def downgrade() -> None:
    with op.batch_alter_table("order_number_counter") as batch:
        batch.alter_column(
            "prefix", existing_type=sa.String(length=40), type_=sa.String(length=4), nullable=False
        )
