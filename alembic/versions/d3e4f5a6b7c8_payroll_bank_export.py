"""payroll_bank_export

Revision ID: d3e4f5a6b7c8
Revises: b0c1d2e3f4a5
Create Date: 2026-11-29
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "d3e4f5a6b7c8"
down_revision: Union[str, None] = "b0c1d2e3f4a5"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "payroll_bank_export",
        sa.Column("id", sa.Integer(), primary_key=True, nullable=False),
        sa.Column("period_id", sa.Integer(), sa.ForeignKey("payroll_period.id"), nullable=False),
        sa.Column("currency", sa.String(8), nullable=False, server_default="VES"),
        sa.Column("filename", sa.String(160), nullable=False),
        sa.Column("sha256", sa.String(64), nullable=False, server_default=""),
        sa.Column("row_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column(
            "total_amount",
            sa.Numeric(24, 6),
            nullable=False,
            server_default="0",
        ),
        sa.Column("exported_at", sa.String(20), nullable=False),
        sa.Column("exported_by", sa.String(120), nullable=True),
    )
    op.create_index("ix_payroll_bank_export_period_id", "payroll_bank_export", ["period_id"])


def downgrade() -> None:
    op.drop_index("ix_payroll_bank_export_period_id", table_name="payroll_bank_export")
    op.drop_table("payroll_bank_export")
