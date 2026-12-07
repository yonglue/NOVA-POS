"""fiscal: 工位绑定税控机

背景：terminal_id（前端机器码）和 FiscalTerminal（税控机）此前毫无关联，
开票一律取"全店唯一默认终端"。多台收银机共用一台税控机时，谁打的票分不清，
也做不到"这台收银机配这台税控机"。

新增 fiscal_terminal_binding：
  terminal_id        工位机器码（唯一）
  fiscal_terminal_id 绑到哪台税控机
  label              人类可读，如 "Caja 1"
未绑定的工位回落到默认终端，单终端门店行为不变。

Revision ID: f7a6b5c4d3e2
Revises: c3e4f5a6b7c8
Create Date: 2026-12-06
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "f7a6b5c4d3e2"
down_revision: Union[str, Sequence[str], None] = "c3e4f5a6b7c8"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "fiscal_terminal_binding",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("terminal_id", sa.String(length=64), nullable=False),
        sa.Column("label", sa.String(length=100), nullable=False, server_default=""),
        sa.Column("fiscal_terminal_id", sa.Integer(), sa.ForeignKey("fiscal_terminal.id"), nullable=False),
        sa.Column("bound_by", sa.String(length=100), nullable=True),
        sa.Column("bound_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.UniqueConstraint("terminal_id", name="uq_fiscal_binding_terminal"),
    )
    op.create_index("ix_fiscal_terminal_binding_terminal_id", "fiscal_terminal_binding", ["terminal_id"])
    op.create_index("ix_fiscal_terminal_binding_fiscal_terminal_id", "fiscal_terminal_binding", ["fiscal_terminal_id"])


def downgrade() -> None:
    op.drop_index("ix_fiscal_terminal_binding_fiscal_terminal_id", table_name="fiscal_terminal_binding")
    op.drop_index("ix_fiscal_terminal_binding_terminal_id", table_name="fiscal_terminal_binding")
    op.drop_table("fiscal_terminal_binding")
