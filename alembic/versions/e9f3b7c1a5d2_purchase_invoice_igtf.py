"""采购发票 IGTF

Revision ID: e9f3b7c1a5d2
Revises: d1e2f3a4b5c6
Create Date: 2026-11-23
"""

from alembic import op
import sqlalchemy as sa

revision = "e9f3b7c1a5d2"
down_revision = "d1e2f3a4b5c6"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("purchase_orders") as batch:
        batch.add_column(
            sa.Column("igtf_amount_usd", sa.Float(), server_default="0", nullable=False)
        )


def downgrade() -> None:
    with op.batch_alter_table("purchase_orders") as batch:
        batch.drop_column("igtf_amount_usd")
