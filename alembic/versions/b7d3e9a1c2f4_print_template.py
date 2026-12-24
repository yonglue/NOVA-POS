"""print templates: 单据 × 纸张 × 渲染器的打印格式模板

Revision ID: b7d3e9a1c2f4
Revises: e7a2b4c6d8f0
Create Date: 2026-12-23

新增 print_template 表；空表 = 全部走内置默认模板（与升级前版式一致）。
"""

import sqlalchemy as sa
import sqlmodel
from alembic import op

revision = "b7d3e9a1c2f4"
down_revision = "e7a2b4c6d8f0"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "print_template",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("doc_type", sqlmodel.sql.sqltypes.AutoString(length=64), nullable=False),
        sa.Column("paper", sqlmodel.sql.sqltypes.AutoString(length=64), nullable=False),
        sa.Column("renderer", sqlmodel.sql.sqltypes.AutoString(length=16), nullable=False),
        sa.Column("store_id", sa.Integer(), nullable=True),
        sa.Column("version", sa.Integer(), nullable=False, server_default="1"),
        sa.Column(
            "status",
            sqlmodel.sql.sqltypes.AutoString(length=16),
            nullable=False,
            server_default="draft",
        ),
        sa.Column("name", sqlmodel.sql.sqltypes.AutoString(length=120), nullable=False, server_default=""),
        sa.Column("body", sa.Text(), nullable=False, server_default="{}"),
        sa.Column("note", sqlmodel.sql.sqltypes.AutoString(length=255), nullable=False, server_default=""),
        sa.Column("updated_by", sqlmodel.sql.sqltypes.AutoString(length=64), nullable=False, server_default=""),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_print_template_key",
        "print_template",
        ["doc_type", "paper", "renderer", "store_id", "version"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index("ix_print_template_key", table_name="print_template")
    op.drop_table("print_template")