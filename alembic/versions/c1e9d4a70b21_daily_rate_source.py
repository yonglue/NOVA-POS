"""daily_exchange_rate 记录汇率来源（official / manual）

每日锁定 BCV 官方值后，历史列表要能区分“系统抓取”和“管理员手工覆盖”。
已有 paralelo 行迁移后保留，source 统一回填 official（不影响历史数据）。

Revision ID: c1e9d4a70b21
Revises: e7f1a2b3c4d5
Create Date: 2026-12-04
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "c1e9d4a70b21"
down_revision: Union[str, None] = "e7f1a2b3c4d5"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    with op.batch_alter_table("daily_exchange_rate") as batch_op:
        batch_op.add_column(
            sa.Column(
                "source",
                sa.String(length=16),
                nullable=False,
                server_default="official",
            )
        )


def downgrade() -> None:
    with op.batch_alter_table("daily_exchange_rate") as batch_op:
        batch_op.drop_column("source")
