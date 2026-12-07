"""对齐模型与迁移链的 schema 漂移

CI 的 ``alembic check`` 暴露了三处历史漂移：

  * cash_daily_settlements.created_at 模型为非空，迁移建表时却是 nullable；
  * cashregistersession.handover_from_id 模型有外键，迁移只加了列没加约束；
  * 两个查询索引已经在迁移中创建，但模型没有声明，autogenerate 会误判为
    “数据库多出来的索引”。

本迁移只补数据库约束；索引在 models.py 中补声明，不改已有数据。

Revision ID: d9e0f1a2b3c4
Revises: b8c9d0e1f2a3
Create Date: 2026-12-07
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "d9e0f1a2b3c4"
down_revision: Union[str, Sequence[str], None] = "b8c9d0e1f2a3"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # 业务代码始终写入 created_at；历史上表为空，可安全收紧。
    with op.batch_alter_table("cash_daily_settlements") as batch:
        batch.alter_column("created_at", existing_type=sa.DateTime(), nullable=False)

    # handover_from_id 由班次服务写入，旧数据为空；补上模型已声明的自引用外键。
    with op.batch_alter_table("cashregistersession") as batch:
        batch.create_foreign_key(
            "fk_cashregistersession_handover_from_id",
            "cashregistersession",
            ["handover_from_id"],
            ["id"],
        )


def downgrade() -> None:
    with op.batch_alter_table("cashregistersession") as batch:
        batch.drop_constraint(
            "fk_cashregistersession_handover_from_id", type_="foreignkey"
        )

    with op.batch_alter_table("cash_daily_settlements") as batch:
        batch.alter_column("created_at", existing_type=sa.DateTime(), nullable=True)
