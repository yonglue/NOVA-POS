"""采购发票税额与供应商 RIF

Revision ID: d1e2f3a4b5c6
Revises: f4c5d6e7a8b9
Create Date: 2026-11-23
"""

from alembic import op
import sqlalchemy as sa

revision = "d1e2f3a4b5c6"
down_revision = "f4c5d6e7a8b9"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("suppliers") as batch:
        batch.add_column(sa.Column("rif_or_cedula", sa.String(length=50), nullable=True))

    with op.batch_alter_table("purchase_orders") as batch:
        batch.add_column(sa.Column("base_amount_usd", sa.Float(), nullable=True))
        batch.add_column(
            sa.Column("iva_amount_usd", sa.Float(), server_default="0", nullable=False)
        )

    # 历史采购单只有不含税总额：IVA 视为 0，底额回填为原总额，成本/应付不变。
    op.execute(
        "UPDATE purchase_orders SET base_amount_usd = total_amount_usd "
        "WHERE base_amount_usd IS NULL"
    )
    with op.batch_alter_table("purchase_orders") as batch:
        batch.alter_column("base_amount_usd", nullable=False)


def downgrade() -> None:
    with op.batch_alter_table("purchase_orders") as batch:
        batch.drop_column("iva_amount_usd")
        batch.drop_column("base_amount_usd")
    with op.batch_alter_table("suppliers") as batch:
        batch.drop_column("rif_or_cedula")
