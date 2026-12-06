"""fiscal: 税控打印代理

背景：串口在收银机本地。后端跑在门店服务器上，只用 is_default 一台终端
时没问题；多机时后端根本够不到别台机器的 COM 口。P2 起由每台收银机跑一个
本地 Agent 代打，服务器把单据 HTTP 转给 Agent。

新增 fiscal_agent：工位机器码 → Agent 地址/版本/打印机序列号/最近心跳。
一台工位一行，重复注册覆盖，status 由心跳维护。

Revision ID: a2b3c4d5e6f7
Revises: f7a6b5c4d3e2
Create Date: 2026-12-06
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "a2b3c4d5e6f7"
down_revision: Union[str, Sequence[str], None] = "f7a6b5c4d3e2"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "fiscal_agent",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("terminal_id", sa.String(length=64), nullable=False),
        sa.Column("name", sa.String(length=120), nullable=False, server_default=""),
        sa.Column("base_url", sa.String(length=200), nullable=False, server_default=""),
        sa.Column("version", sa.String(length=40), nullable=False, server_default=""),
        sa.Column("upstream_driver_key", sa.String(length=40), nullable=False, server_default=""),
        sa.Column("printer_serial", sa.String(length=80), nullable=True),
        sa.Column("serial_ports", sa.Text(), nullable=True),
        sa.Column("status", sa.String(length=30), nullable=False, server_default="ONLINE"),
        sa.Column("last_seen", sa.DateTime(), nullable=True),
        sa.Column("last_error", sa.String(length=300), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.UniqueConstraint("terminal_id", name="uq_fiscal_agent_terminal"),
    )
    op.create_index("ix_fiscal_agent_terminal_id", "fiscal_agent", ["terminal_id"])
    op.create_index("ix_fiscal_agent_status", "fiscal_agent", ["status"])
    op.create_index("ix_fiscal_agent_last_seen", "fiscal_agent", ["last_seen"])


def downgrade() -> None:
    op.drop_index("ix_fiscal_agent_last_seen", table_name="fiscal_agent")
    op.drop_index("ix_fiscal_agent_status", table_name="fiscal_agent")
    op.drop_index("ix_fiscal_agent_terminal_id", table_name="fiscal_agent")
    op.drop_table("fiscal_agent")
