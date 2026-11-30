"""payroll_ve_settlement_paid_equiv

Revision ID: d6e7f8a9b0c1
Revises: c5d6e7f8a9b0
Create Date: 2026-11-29
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "d6e7f8a9b0c1"
down_revision: Union[str, None] = "c5d6e7f8a9b0"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "payroll_settlement",
        sa.Column("paid_equiv_ves", sa.Numeric(24, 6), nullable=False, server_default="0"),
    )


def downgrade() -> None:
    op.drop_column("payroll_settlement", "paid_equiv_ves")
