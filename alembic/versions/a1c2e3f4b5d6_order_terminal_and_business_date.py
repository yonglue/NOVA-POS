"""orders: terminal_id + business_date（每笔交易都有归属）

背景：订单原来只有 operator 与可空 shift_id，没班次就查不到"哪台机开的单"。
本次给 orders 补两个归属字段，把"归属"与"钱箱"解耦：

  * terminal_id   来自请求头 X-Terminal-Id，旧客户端为空串（等同单终端）；
  * business_date 委内瑞拉时区的营业日，与 Order.created_at 同源。

历史数据回填：按 created_at 截日期。created_at 本身就是委内瑞拉本地 naive
时间，直接取日期即可，不需要再做时区换算。

shift_id 保持可空不变：班次只负责现金对账，不负责"有没有归属"。

Revision ID: a1c2e3f4b5d6
Revises: 8a95c882ca65
Create Date: 2026-12-06
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "a1c2e3f4b5d6"
down_revision: Union[str, Sequence[str], None] = "8a95c882ca65"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    with op.batch_alter_table("orders") as batch:
        batch.add_column(
            sa.Column("terminal_id", sa.String(length=64), nullable=False, server_default="")
        )
        batch.add_column(
            sa.Column("business_date", sa.String(length=10), nullable=False, server_default="")
        )
        batch.create_index("ix_orders_terminal_id", ["terminal_id"])
        batch.create_index("ix_orders_business_date", ["business_date"])

    conn = op.get_bind()
    dialect = conn.dialect.name
    if dialect == "postgresql":
        conn.exec_driver_sql(
            "UPDATE orders SET business_date = to_char(created_at, 'YYYY-MM-DD') "
            "WHERE business_date = '' AND created_at IS NOT NULL"
        )
    else:
        conn.exec_driver_sql(
            "UPDATE orders SET business_date = strftime('%Y-%m-%d', created_at) "
            "WHERE business_date = '' AND created_at IS NOT NULL"
        )

    # 日结按「营业日 + 终端」查询，这条组合索引是主查询路径。
    op.create_index(
        "ix_orders_bizdate_terminal",
        "orders",
        ["business_date", "terminal_id"],
    )


def downgrade() -> None:
    op.drop_index("ix_orders_bizdate_terminal", table_name="orders")
    with op.batch_alter_table("orders") as batch:
        batch.drop_index("ix_orders_business_date")
        batch.drop_index("ix_orders_terminal_id")
        batch.drop_column("business_date")
        batch.drop_column("terminal_id")
