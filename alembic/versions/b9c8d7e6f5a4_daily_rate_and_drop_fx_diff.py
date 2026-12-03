"""daily_exchange_rate 表 + 移除 clientpaymentrecord.fx_diff_bs

paralelo（黑市价）改为每日人工填一条（日期 + 数值 + 填写人）。
fx_diff_bs 是把 USD 现金部分也折算进去的虚数，且只写不读，整列删除。

Revision ID: d2e3f4a5b6c7
Revises: c1a2b3d4e5f7
Create Date: 2026-12-02
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "b9c8d7e6f5a4"
down_revision: Union[str, None] = "c1a2b3d4e5f7"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "daily_exchange_rate",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("rate_date", sa.String(length=10), nullable=False),
        sa.Column("kind", sa.String(length=16), nullable=False, server_default="paralelo"),
        sa.Column("rate", sa.Float(), nullable=False),
        sa.Column("operator", sa.String(length=64), nullable=False, server_default=""),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("rate_date", "kind", name="uq_daily_exchange_rate_date_kind"),
    )
    op.create_index("ix_daily_exchange_rate_rate_date", "daily_exchange_rate", ["rate_date"])

    with op.batch_alter_table("clientpaymentrecord") as batch_op:
        batch_op.drop_column("fx_diff_bs")


def downgrade() -> None:
    with op.batch_alter_table("clientpaymentrecord") as batch_op:
        batch_op.add_column(
            sa.Column("fx_diff_bs", sa.Float(), nullable=False, server_default="0")
        )

    op.drop_index("ix_daily_exchange_rate_rate_date", table_name="daily_exchange_rate")
    op.drop_table("daily_exchange_rate")
