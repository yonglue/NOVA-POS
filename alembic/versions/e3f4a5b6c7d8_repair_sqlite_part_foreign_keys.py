"""repair sqlite foreign keys that still point to renamed autopart

Revision ID: e3f4a5b6c7d8
Revises: d2e3f4a5b6c7
Create Date: 2026-12-01
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "e3f4a5b6c7d8"
down_revision: Union[str, Sequence[str], None] = "d2e3f4a5b6c7"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

REPAIRS = [
    ("inventorytransaction", "fk_inventorytransaction_part_id"),
    ("order_items", "fk_order_items_part_id"),
]
NAMING_CONVENTION = {"fk": "fk_%(table_name)s_%(column_0_name)s"}


def _replace_reference(table: str, name: str, old: str, new: str) -> None:
    bind = op.get_bind()
    foreign_keys = sa.inspect(bind).get_foreign_keys(table)
    if not any(fk.get("referred_table") == old for fk in foreign_keys):
        return
    # 旧外键指向已被重命名的 autopart。SQLAlchemy batch 反射需要目标表存在，
    # 先建一张空占位表，迁移完立即删除；不会写入业务数据。
    existed = old in sa.inspect(bind).get_table_names()
    if not existed:
        bind.exec_driver_sql(f'CREATE TABLE "{old}" (id INTEGER PRIMARY KEY)')
    try:
        with op.batch_alter_table(
            table, naming_convention=NAMING_CONVENTION
        ) as batch:
            batch.drop_constraint(name, type_="foreignkey")
            batch.create_foreign_key(name, new, ["part_id"], ["id"])
    finally:
        if not existed:
            bind.exec_driver_sql(f'DROP TABLE IF EXISTS "{old}"')


def upgrade() -> None:
    if op.get_bind().dialect.name != "sqlite":
        return
    for table, name in REPAIRS:
        _replace_reference(table, name, "autopart", "products")


def downgrade() -> None:
    if op.get_bind().dialect.name != "sqlite":
        return
    for table, name in REPAIRS:
        _replace_reference(table, name, "products", "autopart")
