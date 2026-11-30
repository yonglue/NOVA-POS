"""payroll_ve_settlement_payment_reversal

Revision ID: e7f8a9b0c1d2
Revises: d6e7f8a9b0c1
Create Date: 2026-11-29
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "e7f8a9b0c1d2"
down_revision: Union[str, None] = "d6e7f8a9b0c1"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("payroll_settlement_payment", sa.Column("reversed_at", sa.String(20), nullable=True))
    op.add_column("payroll_settlement_payment", sa.Column("reversed_by", sa.String(120), nullable=True))
    op.add_column("payroll_settlement_payment", sa.Column("reversal_reason", sa.String(2000), nullable=True))


def downgrade() -> None:
    op.drop_column("payroll_settlement_payment", "reversal_reason")
    op.drop_column("payroll_settlement_payment", "reversed_by")
    op.drop_column("payroll_settlement_payment", "reversed_at")
