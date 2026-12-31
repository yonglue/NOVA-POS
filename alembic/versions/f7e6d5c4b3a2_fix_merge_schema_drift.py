"""fix merge schema drift: NOT NULL timestamps + drop redundant unique constraints

Revision ID: f7e6d5c4b3a2
Revises: c9f1a2b3d4e5
Create Date: 2026-12-31
"""

import sqlalchemy as sa
from alembic import op

revision = "f7e6d5c4b3a2"
down_revision = "c9f1a2b3d4e5"
branch_labels = None
depends_on = None

_DUPLICATE_UNIQUE = (
    ("ledgers", "ledgers_code_key"),
    ("warehouses", "warehouses_code_key"),
    ("stores", "stores_code_key"),
    ("payment_method_configs", "payment_method_configs_code_key"),
)


def upgrade() -> None:
    # 兼容历史空值后收紧为 NOT NULL，与模型定义一致。
    op.execute(sa.text("UPDATE payment_channels SET created_at = CURRENT_TIMESTAMP WHERE created_at IS NULL"))
    op.execute(sa.text("UPDATE payment_channels SET updated_at = CURRENT_TIMESTAMP WHERE updated_at IS NULL"))
    op.execute(sa.text("UPDATE audit_spot_checks SET created_at = CURRENT_TIMESTAMP WHERE created_at IS NULL"))
    with op.batch_alter_table("payment_channels") as batch:
        batch.alter_column("created_at", existing_type=sa.DateTime(), nullable=False)
        batch.alter_column("updated_at", existing_type=sa.DateTime(), nullable=False)
    with op.batch_alter_table("audit_spot_checks") as batch:
        batch.alter_column("created_at", existing_type=sa.DateTime(), nullable=False)

    # 多店迁移同时建了唯一约束与唯一索引；模型只声明唯一索引，去掉重复约束。
    if op.get_bind().dialect.name == "postgresql":
        for table, name in _DUPLICATE_UNIQUE:
            op.execute(sa.text(f'ALTER TABLE "{table}" DROP CONSTRAINT IF EXISTS "{name}"'))


def downgrade() -> None:
    if op.get_bind().dialect.name == "postgresql":
        for table, name in _DUPLICATE_UNIQUE:
            op.execute(
                sa.text(
                    f'ALTER TABLE "{table}" ADD CONSTRAINT "{name}" UNIQUE (code)'
                )
            )
    with op.batch_alter_table("audit_spot_checks") as batch:
        batch.alter_column("created_at", existing_type=sa.DateTime(), nullable=True)
    with op.batch_alter_table("payment_channels") as batch:
        batch.alter_column("updated_at", existing_type=sa.DateTime(), nullable=True)
        batch.alter_column("created_at", existing_type=sa.DateTime(), nullable=True)
