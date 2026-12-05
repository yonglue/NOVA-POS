"""cash_register_session 增加 Biopago 渠道（系统/实盘，Bs）

Biopago 是委内瑞拉生物识别卡支付，走 Bs 渠道，和 Card POS / Pago Móvil
一样需要日结实盘核对。旧班次默认 0，不影响历史数据。

Revision ID: d2f8a6b93c47
Revises: c1e9d4a70b21
Create Date: 2026-12-04
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "d2f8a6b93c47"
down_revision: Union[str, None] = "c1e9d4a70b21"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

_COLUMNS = ("system_biopago", "actual_biopago")


def upgrade() -> None:
    with op.batch_alter_table("cashregistersession") as batch_op:
        for name in _COLUMNS:
            batch_op.add_column(
                sa.Column(name, sa.Float(), nullable=False, server_default="0")
            )


def downgrade() -> None:
    with op.batch_alter_table("cashregistersession") as batch_op:
        for name in reversed(_COLUMNS):
            batch_op.drop_column(name)
