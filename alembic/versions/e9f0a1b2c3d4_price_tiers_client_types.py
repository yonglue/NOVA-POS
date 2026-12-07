"""价格体系：新增第四档 Mayor 3，客户类型统一四档

业务口径（2026-12-06 确认）：
  Precio normal  = products.price
  Precio mayor 1 = products.mayorista_price
  Precio mayor 2 = products.taller_price（历史字段名保留，不改列）
  Precio mayor 3 = products.mayor3_price（本迁移新增）

客户端：
  client.client_type 规范为 Normal / Mayor 1 / Mayor 2 / Mayor 3。
  旧值迁移：Regular→Normal，Mayorista→Mayor 1，Especial/Taller→Mayor 2。

订单明细：
  order_items.price_tier 记录成交时使用的价格档，供审计与小票追溯。

Revision ID: e9f0a1b2c3d4
Revises: b3c4d5e6f7a8
Create Date: 2026-12-06
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "e9f0a1b2c3d4"
down_revision: Union[str, Sequence[str], None] = "b3c4d5e6f7a8"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    with op.batch_alter_table("products") as batch:
        batch.add_column(
            sa.Column("mayor3_price", sa.Float(), nullable=False, server_default="0")
        )

    with op.batch_alter_table("order_items") as batch:
        batch.add_column(sa.Column("price_tier", sa.String(length=32), nullable=True))

    op.execute(
        """
        UPDATE client
        SET client_type = CASE
            WHEN client_type IS NULL OR TRIM(client_type) = '' THEN 'Normal'
            WHEN LOWER(TRIM(client_type)) IN ('regular', 'normal') THEN 'Normal'
            WHEN LOWER(TRIM(client_type)) IN ('mayorista', 'mayor 1', 'mayor1', 'mayorista 1') THEN 'Mayor 1'
            WHEN LOWER(TRIM(client_type)) IN ('especial', 'taller', 'mayor 2', 'mayor2', 'mayorista 2') THEN 'Mayor 2'
            WHEN LOWER(TRIM(client_type)) IN ('mayor 3', 'mayor3', 'mayorista 3') THEN 'Mayor 3'
            ELSE client_type
        END
        """
    )


def downgrade() -> None:
    op.execute(
        """
        UPDATE client
        SET client_type = CASE
            WHEN client_type = 'Normal' THEN 'Regular'
            WHEN client_type = 'Mayor 1' THEN 'Mayorista'
            WHEN client_type IN ('Mayor 2', 'Mayor 3') THEN 'Especial'
            ELSE client_type
        END
        """
    )

    with op.batch_alter_table("order_items") as batch:
        batch.drop_column("price_tier")

    with op.batch_alter_table("products") as batch:
        batch.drop_column("mayor3_price")
