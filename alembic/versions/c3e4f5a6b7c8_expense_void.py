"""expenses: 作废字段

背景：开支原来只能删除（DELETE 是物理删除），删完审计里只剩一句
「Gasto eliminado」，钱去哪了无从追溯。改为作废标记：

  * voided_at   作废时间（UTC），NULL = 有效
  * voided_by   谁作废的
  * void_reason 原因（必填，手机端也要填）

所有汇总按 voided_at IS NULL 过滤，作废即回滚抽屉/利润/报表。

Revision ID: c3e4f5a6b7c8
Revises: b2d3e4f5a6b7
Create Date: 2026-12-06
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "c3e4f5a6b7c8"
down_revision: Union[str, Sequence[str], None] = "b2d3e4f5a6b7"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    with op.batch_alter_table("expenses") as batch:
        batch.add_column(sa.Column("voided_at", sa.DateTime(), nullable=True))
        batch.add_column(sa.Column("voided_by", sa.String(length=50), nullable=True))
        batch.add_column(sa.Column("void_reason", sa.String(length=255), nullable=True))
        batch.create_index("ix_expenses_voided_at", ["voided_at"])


def downgrade() -> None:
    with op.batch_alter_table("expenses") as batch:
        batch.drop_index("ix_expenses_voided_at")
        batch.drop_column("void_reason")
        batch.drop_column("voided_by")
        batch.drop_column("voided_at")
