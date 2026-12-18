"""客户回款作废（红冲）：voided_at / voided_by / void_reason

Revision ID: d4f1a7c9b2e3
Revises: b8daafa2ea85
Create Date: 2026-12-18

回款记录只打作废标记，不物理删除；所有汇总按 voided_at IS NULL 过滤。
"""

import sqlalchemy as sa
from alembic import op

revision = "d4f1a7c9b2e3"
down_revision = "b8daafa2ea85"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "clientpaymentrecord",
        sa.Column("voided_at", sa.DateTime(), nullable=True),
    )
    op.create_index(
        "ix_clientpaymentrecord_voided_at",
        "clientpaymentrecord",
        ["voided_at"],
        unique=False,
    )
    op.add_column(
        "clientpaymentrecord",
        sa.Column("voided_by", sa.String(length=50), nullable=True),
    )
    op.add_column(
        "clientpaymentrecord",
        sa.Column("void_reason", sa.String(length=255), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("clientpaymentrecord", "void_reason")
    op.drop_column("clientpaymentrecord", "voided_by")
    op.drop_index(
        "ix_clientpaymentrecord_voided_at",
        table_name="clientpaymentrecord",
    )
    op.drop_column("clientpaymentrecord", "voided_at")