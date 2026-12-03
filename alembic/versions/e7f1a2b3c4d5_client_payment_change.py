"""clientpaymentrecord 记录当场退现（找零）

多收的现金必须能从钱箱退出去，否则欠款、现金抽屉、日结三处对不上。
change_usd 记这笔回款里没有冲抵任何单据的部分，change_method 记退的是
美元现金还是玻利瓦尔现金（只允许这两种现金渠道）。

Revision ID: e7f1a2b3c4d5
Revises: b9c8d7e6f5a4
Create Date: 2026-12-03
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "e7f1a2b3c4d5"
down_revision: Union[str, None] = "b9c8d7e6f5a4"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    with op.batch_alter_table("clientpaymentrecord") as batch_op:
        batch_op.add_column(
            sa.Column("change_usd", sa.Float(), nullable=False, server_default="0")
        )
        batch_op.add_column(
            sa.Column("change_method", sa.String(length=20), nullable=False, server_default="")
        )


def downgrade() -> None:
    with op.batch_alter_table("clientpaymentrecord") as batch_op:
        batch_op.drop_column("change_method")
        batch_op.drop_column("change_usd")
