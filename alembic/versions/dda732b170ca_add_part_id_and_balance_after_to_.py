"""add part_id and balance_after to inventorytransaction

Revision ID: dda732b170ca
Revises: 6d2af256b9e7
Create Date: 2026-11-06 21:46:19.786858

原版本是 autogenerate 产物，末尾把 rev1 刚建的 5 个索引又 drop 掉了
（因为当时模型里还没声明这些索引）。这里去掉那些 drop，并保持幂等。
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "dda732b170ca"
down_revision: Union[str, Sequence[str], None] = "6d2af256b9e7"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def _columns(bind, table):
    insp = sa.inspect(bind)
    if table not in insp.get_table_names():
        return set()
    return {c["name"] for c in insp.get_columns(table)}


def _indexes(bind, table):
    insp = sa.inspect(bind)
    if table not in insp.get_table_names():
        return set()
    return {i["name"] for i in insp.get_indexes(table)}


def upgrade() -> None:
    bind = op.get_bind()

    if "part_id" not in _columns(bind, "inventorytransaction"):
        op.add_column("inventorytransaction", sa.Column("part_id", sa.Integer(), nullable=True))
    if "balance_after" not in _columns(bind, "inventorytransaction"):
        op.add_column("inventorytransaction", sa.Column("balance_after", sa.Integer(), nullable=True))

    if "ix_inventorytransaction_part_id" not in _indexes(bind, "inventorytransaction"):
        op.create_index(
            "ix_inventorytransaction_part_id",
            "inventorytransaction",
            ["part_id"],
            unique=False,
        )


def downgrade() -> None:
    bind = op.get_bind()
    if "ix_inventorytransaction_part_id" in _indexes(bind, "inventorytransaction"):
        op.drop_index("ix_inventorytransaction_part_id", table_name="inventorytransaction")
    # SQLite 下 part_id 带外键，普通 DROP COLUMN 会被拒绝，用 batch 重建表
    cols = _columns(bind, "inventorytransaction")
    with op.batch_alter_table("inventorytransaction") as batch_op:
        if "balance_after" in cols:
            batch_op.drop_column("balance_after")
        if "part_id" in cols:
            batch_op.drop_column("part_id")
