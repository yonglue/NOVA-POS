"""收银管控模式：system_settings.cash_control_mode

Revision ID: c2e4f6a8b9d1
Revises: d4f1a7c9b2e3
Create Date: 2026-12-18

strict（默认）= 旧行为：强制开班 + 设备绑定 + 旧日班次禁售；
simple = 极简：不强制开班/绑定，单据 shift_id 可为空。
老库升级统一落 strict，行为不变。
"""

import sqlalchemy as sa
from alembic import op

revision = "c2e4f6a8b9d1"
down_revision = "d4f1a7c9b2e3"
branch_labels = None
depends_on = None

TABLE = "system_settings"
COLUMN = "cash_control_mode"


def _has_column() -> bool:
    bind = op.get_bind()
    insp = sa.inspect(bind)
    if TABLE not in insp.get_table_names():
        return False
    return COLUMN in {c["name"] for c in insp.get_columns(TABLE)}


def upgrade() -> None:
    if _has_column():
        return
    op.add_column(
        TABLE,
        sa.Column(
            COLUMN,
            sa.String(length=16),
            nullable=False,
            server_default="strict",
        ),
    )


def downgrade() -> None:
    if not _has_column():
        return
    op.drop_column(TABLE, COLUMN)