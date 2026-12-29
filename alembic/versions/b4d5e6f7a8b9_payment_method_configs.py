"""payment_method_configs: 支付方式级配置表

Revision ID: b4d5e6f7a8b9
Revises: a3c4d5e6f7a8
Create Date: 2026-12-29

新增 payment_method_configs：每种支付方式的名称、币种（USD/BS）、
是否计 IGTF、是否启用与排序；种子数据由服务层按需补齐。
"""

import sqlalchemy as sa
from alembic import op

revision = "b4d5e6f7a8b9"
down_revision = "a3c4d5e6f7a8"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "payment_method_configs",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("code", sa.String(length=40), nullable=False),
        sa.Column("name", sa.String(length=100), nullable=False, server_default=""),
        sa.Column("currency", sa.String(length=8), nullable=False, server_default="BS"),
        sa.Column(
            "igtf_enabled", sa.Boolean(), nullable=False, server_default=sa.false()
        ),
        sa.Column("enabled", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("sort_order", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("updated_at", sa.String(length=40), nullable=False, server_default=""),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("code"),
    )
    op.create_index(
        "ix_payment_method_configs_code",
        "payment_method_configs",
        ["code"],
        unique=True,
    )


def downgrade() -> None:
    op.drop_index("ix_payment_method_configs_code", table_name="payment_method_configs")
    op.drop_table("payment_method_configs")
