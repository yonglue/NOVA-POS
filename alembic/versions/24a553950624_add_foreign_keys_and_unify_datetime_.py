"""add foreign keys and unify datetime fields (PostgreSQL only)

Revision ID: 24a553950624
Revises: dda732b170ca
Create Date: 2026-11-06 22:00:00.000000

原实现全部是 PostgreSQL 语法（ALTER COLUMN ... USING / ADD CONSTRAINT），
在 SQLite 上会让 upgrade 直接失败。这里按方言分流：SQLite 跳过（它本身
不强制外键，且不支持改列类型），PostgreSQL 上重复执行也安全。
"""
from typing import Sequence, Union

from alembic import op

revision: str = "24a553950624"
down_revision: Union[str, Sequence[str], None] = "dda732b170ca"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

TABLES_TO_CONVERT = [
    "adminuser",
    "client",
    "clientpaymentrecord",
    "inventorytransaction",
    "quotationrecord",
]

FOREIGN_KEYS = [
    ("fk_clientpaymentrecord_client_id", "clientpaymentrecord", "client_id", "client"),
    ("fk_inventorytransaction_part_id", "inventorytransaction", "part_id", "autopart"),
    ("fk_order_items_part_id", "order_items", "part_id", "autopart"),
    ("fk_orders_client_id", "orders", "client_id", "client"),
]


def upgrade() -> None:
    if op.get_bind().dialect.name != "postgresql":
        return

    for table in TABLES_TO_CONVERT:
        op.execute(
            "ALTER TABLE %s ALTER COLUMN timestamp TYPE timestamp without time zone "
            "USING timestamp::timestamp without time zone" % table
        )

    for name, table, column, ref in FOREIGN_KEYS:
        op.execute(
            "DO $$ BEGIN "
            "ALTER TABLE %s ADD CONSTRAINT %s FOREIGN KEY (%s) REFERENCES %s(id); "
            "EXCEPTION WHEN duplicate_object THEN NULL; END $$;" % (table, name, column, ref)
        )

    op.execute(
        "CREATE INDEX IF NOT EXISTS ix_po_supplier_status "
        "ON purchase_orders(supplier_id, status)"
    )


def downgrade() -> None:
    # 类型/外键无法无损回退，保持空实现
    pass
