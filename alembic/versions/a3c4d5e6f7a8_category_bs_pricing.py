"""category_bs_pricing: 分类级 Bs 汇率与取整

Revision ID: a3c4d5e6f7a8
Revises: f2b3c4d5e6f7
Create Date: 2026-12-29

categories 新增 exchange_rate（Bs/USD 覆盖，0=用全局 BCV）与 bs_rounding_step
（Bs 取整步长，0=取整到分）。分类管理页可编辑，收银 Bs 换算按分类规则执行。
"""

import sqlalchemy as sa
from alembic import op

revision = "a3c4d5e6f7a8"
down_revision = "f2b3c4d5e6f7"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "categories",
        sa.Column("exchange_rate", sa.Float(), server_default="0", nullable=False),
    )
    op.add_column(
        "categories",
        sa.Column("bs_rounding_step", sa.Float(), server_default="0", nullable=False),
    )


def downgrade() -> None:
    op.drop_column("categories", "bs_rounding_step")
    op.drop_column("categories", "exchange_rate")
