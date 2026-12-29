"""held_order_claim_lock: 挂单跨终端占用锁

Revision ID: f2b3c4d5e6f7
Revises: e9a4b2d6f3c5
Create Date: 2026-12-29

held_orders 新增 locked_by / locked_terminal / locked_at（Text，默认空串）：
一台收银机取回挂单时写入占用者与终端，另一台终端再取回会被 409 拒绝。
"""

import sqlalchemy as sa
from alembic import op

revision = "f2b3c4d5e6f7"
down_revision = "e9a4b2d6f3c5"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "held_orders",
        sa.Column("locked_by", sa.String(length=50), server_default="", nullable=False),
    )
    op.add_column(
        "held_orders",
        sa.Column(
            "locked_terminal", sa.String(length=64), server_default="", nullable=False
        ),
    )
    op.add_column(
        "held_orders",
        sa.Column("locked_at", sa.String(length=40), server_default="", nullable=False),
    )


def downgrade() -> None:
    op.drop_column("held_orders", "locked_at")
    op.drop_column("held_orders", "locked_terminal")
    op.drop_column("held_orders", "locked_by")