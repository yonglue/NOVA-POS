"""payroll_ve_advance_void

Revision ID: f8a9b0c1d2e3
Revises: e7f8a9b0c1d2
Create Date: 2026-11-29
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "f8a9b0c1d2e3"
down_revision: Union[str, None] = "e7f8a9b0c1d2"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("payroll_advance", sa.Column("voided_at", sa.String(20), nullable=True))
    op.add_column("payroll_advance", sa.Column("voided_by", sa.String(120), nullable=True))
    op.add_column("payroll_advance", sa.Column("void_reason", sa.String(2000), nullable=True))


def downgrade() -> None:
    op.drop_column("payroll_advance", "void_reason")
    op.drop_column("payroll_advance", "voided_by")
    op.drop_column("payroll_advance", "voided_at")
