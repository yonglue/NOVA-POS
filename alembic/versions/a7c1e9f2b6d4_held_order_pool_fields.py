"""held_orders 增加全店挂单池来源字段

Revision ID: a7c1e9f2b6d4
Revises: d2f8a6b93c47
Create Date: 2026-12-04
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "a7c1e9f2b6d4"
down_revision: Union[str, None] = "d2f8a6b93c47"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    with op.batch_alter_table("held_orders") as batch_op:
        batch_op.add_column(
            sa.Column(
                "sales_channel",
                sa.String(length=20),
                nullable=False,
                server_default="detal",
            )
        )
        batch_op.add_column(
            sa.Column(
                "created_by",
                sa.String(length=50),
                nullable=False,
                server_default="",
            )
        )

    # 旧挂单按原有 sale_mode 回填来源，Mayor 的历史单不会被误标成 Detal。
    op.execute(
        "UPDATE held_orders SET sales_channel = sale_mode "
        "WHERE sale_mode IS NOT NULL AND sale_mode <> ''"
    )


def downgrade() -> None:
    with op.batch_alter_table("held_orders") as batch_op:
        batch_op.drop_column("created_by")
        batch_op.drop_column("sales_channel")
