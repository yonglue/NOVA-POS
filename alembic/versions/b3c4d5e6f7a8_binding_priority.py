"""fiscal: 工位绑定加优先级（主/备双设备）

一个工位原来只能绑一台税控机。门店常见做法是主税控机 + 备用机（同型号、
换一根串口线就能顶上），主机坏了收银不能停。

  * priority: 1 = 主机，2 = 备机
  * 唯一约束从 terminal_id 改成 (terminal_id, priority)

老数据 priority 全部落 1，行为不变。

Revision ID: b3c4d5e6f7a8
Revises: a2b3c4d5e6f7
Create Date: 2026-12-06
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "b3c4d5e6f7a8"
down_revision: Union[str, Sequence[str], None] = "a2b3c4d5e6f7"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    with op.batch_alter_table("fiscal_terminal_binding", recreate="always") as batch:
        batch.drop_constraint("uq_fiscal_binding_terminal", type_="unique")
        batch.add_column(sa.Column("priority", sa.Integer(), nullable=False, server_default="1"))
        batch.create_unique_constraint(
            "uq_fiscal_binding_terminal_priority", ["terminal_id", "priority"]
        )


def downgrade() -> None:
    with op.batch_alter_table("fiscal_terminal_binding", recreate="always") as batch:
        batch.drop_constraint("uq_fiscal_binding_terminal_priority", type_="unique")
        batch.create_unique_constraint("uq_fiscal_binding_terminal", ["terminal_id"])
        batch.drop_column("priority")
