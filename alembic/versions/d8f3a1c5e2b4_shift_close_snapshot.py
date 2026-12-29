"""shift_close_snapshot: 已关班次冻结展示快照

Revision ID: d8f3a1c5e2b4
Revises: c8e4f0a2d3b5
Create Date: 2026-12-29

新增 cashregistersession.close_snapshot_json（Nullable Text）：
关班时写入 summary / scope_summary / receivable / difference，已关班次的
详情、日结、打印直接回读，不再按当前单据重算。
"""

import sqlalchemy as sa
from alembic import op

revision = "d8f3a1c5e2b4"
down_revision = "c8e4f0a2d3b5"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "cashregistersession",
        sa.Column("close_snapshot_json", sa.Text(), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("cashregistersession", "close_snapshot_json")
