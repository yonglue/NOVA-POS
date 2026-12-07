"""库存流水落库 kind，支撑合并读视图的 SQL 筛选。

Revision ID: b8c9d0e1f2a3
Revises: e9f0a1b2c3d4
Create Date: 2026-12-06

kind 是业务类型（sale / purchase / mobile_in / adjust / refund / in / out），
不是 type 的副本。回填规则必须与 app/services/inventory_kind.py 保持一致。
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "b8c9d0e1f2a3"
down_revision: Union[str, Sequence[str], None] = "e9f0a1b2c3d4"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    with op.batch_alter_table("inventorytransaction") as batch:
        batch.add_column(sa.Column("kind", sa.String(length=24), nullable=True))

    op.execute(
        """
        UPDATE inventorytransaction
        SET kind = CASE
            WHEN "type" = 'REFUND' THEN 'refund'
            WHEN "type" = 'PURCHASE_RECEIVE'
                 AND TRIM(COALESCE(customer_or_supplier, '')) LIKE 'Ingreso rápido móvil%'
                THEN 'mobile_in'
            WHEN "type" = 'PURCHASE_RECEIVE' THEN 'purchase'
            WHEN TRIM(COALESCE(customer_or_supplier, '')) LIKE 'Ajuste de inventario%'
                 OR TRIM(COALESCE(batch_no, '')) LIKE 'AUDIT-%'
                THEN 'adjust'
            WHEN "type" = 'OUT' AND TRIM(COALESCE(reason, '')) LIKE 'POS%' THEN 'sale'
            WHEN "type" = 'IN' THEN 'in'
            ELSE 'out'
        END
        """
    )

    op.create_index(
        "ix_inventorytransaction_kind_timestamp",
        "inventorytransaction",
        ["kind", "timestamp", "id"],
    )


def downgrade() -> None:
    op.drop_index(
        "ix_inventorytransaction_kind_timestamp",
        table_name="inventorytransaction",
    )
    with op.batch_alter_table("inventorytransaction") as batch:
        batch.drop_column("kind")
