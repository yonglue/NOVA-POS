"""payroll VE dual-currency payment tracking

Revision ID: f2a3b4c5d6e7
Revises: e1f2a3b4c5d6
Create Date: 2026-11-29
"""
from alembic import op
import sqlalchemy as sa

revision = "f2a3b4c5d6e7"
down_revision = "e1f2a3b4c5d6"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "payroll_item",
        sa.Column("paid_ves", sa.Numeric(24, 6), nullable=False, server_default="0"),
    )
    op.add_column(
        "payroll_item",
        sa.Column("paid_usd", sa.Numeric(24, 6), nullable=False, server_default="0"),
    )
    # 兼容升级前按旧字段登记的 VE 付款：paid_amount 当时只可能是 VES。
    op.execute(
        """
        UPDATE payroll_item
        SET paid_ves = paid_amount
        WHERE period_id IN (
            SELECT id FROM payroll_period WHERE calculation_mode = 'VE_LEGAL'
        )
        """
    )


def downgrade() -> None:
    op.drop_column("payroll_item", "paid_usd")
    op.drop_column("payroll_item", "paid_ves")
