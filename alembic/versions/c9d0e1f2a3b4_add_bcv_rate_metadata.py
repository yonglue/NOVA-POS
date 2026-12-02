"""BCV rate metadata: auto official mode, source and freshness.

Revision ID: c9d0e1f2a3b4
Revises: b7c8d9e0f1a2
Create Date: 2026-11-29
"""

from alembic import op
import sqlalchemy as sa
import sqlmodel


revision = "c9d0e1f2a3b4"
down_revision = "b7c8d9e0f1a2"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "system_settings",
        sa.Column(
            "bcv_rate_mode",
            sqlmodel.sql.sqltypes.AutoString(length=16),
            nullable=False,
            server_default="auto",
        ),
    )
    op.add_column(
        "system_settings",
        sa.Column(
            "bcv_rate_source",
            sqlmodel.sql.sqltypes.AutoString(length=64),
            nullable=False,
            server_default="legacy",
        ),
    )
    op.add_column(
        "system_settings",
        sa.Column("bcv_rate_updated_at", sa.DateTime(), nullable=True),
    )
    # 旧库里已有的 36.5/手工值没有可信时间戳，先标记 legacy；
    # 第一次成功抓取官方汇率后会自动改成 official + 当前时间。
    op.execute(
        "UPDATE system_settings SET bcv_rate_mode = 'auto', "
        "bcv_rate_source = 'legacy', bcv_rate_updated_at = NULL"
    )


def downgrade() -> None:
    op.drop_column("system_settings", "bcv_rate_updated_at")
    op.drop_column("system_settings", "bcv_rate_source")
    op.drop_column("system_settings", "bcv_rate_mode")
