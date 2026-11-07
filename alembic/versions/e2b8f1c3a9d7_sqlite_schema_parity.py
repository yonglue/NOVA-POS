"""sqlite schema parity: datetime types and foreign keys

Revision ID: e2b8f1c3a9d7
Revises: c9f3a1b7e2d4
Create Date: 2026-11-07

SQLite 不支持 ALTER COLUMN TYPE，也不能直接 ADD CONSTRAINT FOREIGN KEY，
所以 rev3 在 SQLite 上跳过了这两类变更，结果 alembic check 永远报差异。

这里用 batch 模式（重建表 + 拷贝数据）把 SQLite 也拉到与模型一致。
仅对 SQLite 生效；PostgreSQL 上 rev3/rev4 已经处理过，本版本直接跳过。
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "e2b8f1c3a9d7"
down_revision: Union[str, Sequence[str], None] = "c9f3a1b7e2d4"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

# 模型里是 NaiveDatetime，baseline 建表时是 VARCHAR
TYPE_FIXES = [
    ("adminuser", "timestamp"),
    ("client", "timestamp"),
    ("clientpaymentrecord", "timestamp"),
    ("expenses", "created_at"),
    ("inventorytransaction", "timestamp"),
    ("quotationrecord", "timestamp"),
]

# 模型里声明了外键，SQLite 侧一直没建
FOREIGN_KEYS = [
    ("fk_clientpaymentrecord_client_id", "clientpaymentrecord", ["client_id"], "client", ["id"]),
    ("fk_inventorytransaction_part_id", "inventorytransaction", ["part_id"], "autopart", ["id"]),
    ("fk_order_items_part_id", "order_items", ["part_id"], "autopart", ["id"]),
    ("fk_orders_client_id", "orders", ["client_id"], "client", ["id"]),
]

NAMING_CONVENTION = {"fk": "fk_%(table_name)s_%(column_0_name)s"}


def _columns(bind, table):
    insp = sa.inspect(bind)
    if table not in insp.get_table_names():
        return {}
    return {c["name"]: c for c in insp.get_columns(table)}


def _foreign_keys(bind, table):
    """返回 {(本表列..., 引用表)}，用于判断外键是否已存在。

    不能用约束名判断：create_all 建的库外键没有名字（name 是 None），
    按名字比对会误判成「不存在」，重建时就会加出重复外键。
    """
    insp = sa.inspect(bind)
    if table not in insp.get_table_names():
        return set()
    return {
        (tuple(fk.get("constrained_columns") or []), fk.get("referred_table"))
        for fk in insp.get_foreign_keys(table)
    }


def upgrade() -> None:
    bind = op.get_bind()
    if bind.dialect.name != "sqlite":
        return

    for table, column in TYPE_FIXES:
        cols = _columns(bind, table)
        if column not in cols:
            continue
        if isinstance(cols[column]["type"], sa.DateTime):
            continue
        with op.batch_alter_table(
            table, recreate="always", naming_convention=NAMING_CONVENTION
        ) as batch_op:
            batch_op.alter_column(
                column,
                existing_type=sa.String(),
                type_=sa.DateTime(),
                existing_nullable=not cols[column]["nullable"] is False,
            )

    for name, table, cols, ref_table, ref_cols in FOREIGN_KEYS:
        if (tuple(cols), ref_table) in _foreign_keys(bind, table):
            continue
        with op.batch_alter_table(
            table, recreate="always", naming_convention=NAMING_CONVENTION
        ) as batch_op:
            batch_op.create_foreign_key(name, ref_table, cols, ref_cols)


def downgrade() -> None:
    # 类型/外键回退会再次让 SQLite 与模型不一致，这里保持空实现
    pass
