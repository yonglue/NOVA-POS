"""供应商付款作废（红冲）：voided_at / voided_by / void_reason

Revision ID: e7a2b4c6d8f0
Revises: d9f1a2b3c4e5
Create Date: 2026-12-23

付款记录只打作废标记，不物理删除；所有汇总与账龄按 voided_at IS NULL 过滤。
"""

import sqlalchemy as sa
from alembic import op

revision = "e7a2b4c6d8f0"
down_revision = "d9f1a2b3c4e5"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "supplierpaymentrecord",
        sa.Column("voided_at", sa.DateTime(), nullable=True),
    )
    op.create_index(
        "ix_supplierpaymentrecord_voided_at",
        "supplierpaymentrecord",
        ["voided_at"],
        unique=False,
    )
    op.add_column(
        "supplierpaymentrecord",
        sa.Column("voided_by", sa.String(length=50), nullable=True),
    )
    op.add_column(
        "supplierpaymentrecord",
        sa.Column("void_reason", sa.String(length=255), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("supplierpaymentrecord", "void_reason")
    op.drop_column("supplierpaymentrecord", "voided_by")
    op.drop_index(
        "ix_supplierpaymentrecord_voided_at",
        table_name="supplierpaymentrecord",
    )
    op.drop_column("supplierpaymentrecord", "voided_at")
