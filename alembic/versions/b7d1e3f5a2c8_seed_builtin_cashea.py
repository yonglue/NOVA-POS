"""Seed fixed built-in Cashea payment channel.

Revision ID: b7d1e3f5a2c8
Revises: d5f7b9c1e2a4
Create Date: 2026-12-30
"""

from datetime import datetime
from alembic import op
import sqlalchemy as sa


revision = "b7d1e3f5a2c8"
down_revision = "d5f7b9c1e2a4"
branch_labels = None
depends_on = None


def _table():
    return sa.table(
        "payment_channels",
        sa.column("id", sa.Integer),
        sa.column("name", sa.String),
        sa.column("currency", sa.String),
        sa.column("requires_reference", sa.Boolean),
        sa.column("is_active", sa.Boolean),
        sa.column("sort_order", sa.Integer),
        sa.column("created_at", sa.DateTime),
        sa.column("updated_at", sa.DateTime),
    )


def upgrade():
    bind = op.get_bind()
    table = _table()
    row = bind.execute(
        sa.select(table.c.id).where(sa.func.lower(table.c.name) == "cashea")
    ).first()
    now = datetime.utcnow()
    if row is None:
        bind.execute(
            table.insert().values(
                name="Cashea",
                currency="Bs",
                requires_reference=True,
                is_active=True,
                sort_order=0,
                created_at=now,
                updated_at=now,
            )
        )
    else:
        bind.execute(
            table.update()
            .where(table.c.id == row[0])
            .values(
                name="Cashea",
                currency="Bs",
                requires_reference=True,
                is_active=True,
                sort_order=0,
                updated_at=now,
            )
        )


def downgrade():
    # 渠道属于业务基础数据，降级不删除，避免历史订单快照失去对应记录。
    pass
