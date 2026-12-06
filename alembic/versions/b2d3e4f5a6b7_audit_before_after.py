"""auditlog: before/after 结构化快照

背景：审计页原来只有一行 details 文本，写着「修改了客户资料」，
但改之前是什么、改之后是什么，事后无法回答。补两列 JSON 文本，
只存被改动的字段。

Revision ID: b2d3e4f5a6b7
Revises: a1c2e3f4b5d6
Create Date: 2026-12-06
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "b2d3e4f5a6b7"
down_revision: Union[str, Sequence[str], None] = "a1c2e3f4b5d6"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    with op.batch_alter_table("auditlog") as batch:
        batch.add_column(sa.Column("before_json", sa.Text(), nullable=True))
        batch.add_column(sa.Column("after_json", sa.Text(), nullable=True))


def downgrade() -> None:
    with op.batch_alter_table("auditlog") as batch:
        batch.drop_column("after_json")
        batch.drop_column("before_json")
