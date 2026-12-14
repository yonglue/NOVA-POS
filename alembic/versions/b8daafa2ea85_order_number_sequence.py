"""订单号流水：D-00001 / M-00001

Revision ID: b8daafa2ea85
Revises: e1d2c3b4a596
Create Date: 2026-12-14

新单号改为按前缀单调递增的 5 位流水（D=Detal，M=Mayor），
删除不回收。FAC 税控单不在本表内，仍走税控票据序列。
"""

import sqlalchemy as sa
from alembic import op

revision = "b8daafa2ea85"
down_revision = "e1d2c3b4a596"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "order_number_counter",
        sa.Column("prefix", sa.String(length=4), primary_key=True, nullable=False),
        sa.Column("next_value", sa.Integer(), nullable=False, server_default="1"),
    )
    op.execute("INSERT INTO order_number_counter (prefix, next_value) VALUES ('D', 1)")
    op.execute("INSERT INTO order_number_counter (prefix, next_value) VALUES ('M', 1)")


def downgrade() -> None:
    op.drop_table("order_number_counter")
