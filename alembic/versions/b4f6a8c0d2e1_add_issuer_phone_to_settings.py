"""add issuer phone to system settings

Revision ID: b4f6a8c0d2e1
Revises: f3b2c1d0e9a8
Create Date: 2026-11-20
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "b4f6a8c0d2e1"
down_revision: Union[str, Sequence[str], None] = "f3b2c1d0e9a8"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    if "system_settings" not in set(inspector.get_table_names()):
        return
    existing = {col["name"] for col in inspector.get_columns("system_settings")}
    if "issuer_phone" not in existing:
        op.add_column(
            "system_settings",
            sa.Column("issuer_phone", sa.String(), nullable=False, server_default=""),
        )
    # 初始值沿用公司电话，之后可在“Empresa”里改成真正的开单人电话。
    op.execute(
        "UPDATE system_settings SET issuer_phone = phone "
        "WHERE (issuer_phone IS NULL OR issuer_phone = '') AND phone IS NOT NULL"
    )


def downgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    if "system_settings" not in set(inspector.get_table_names()):
        return
    existing = {col["name"] for col in inspector.get_columns("system_settings")}
    if "issuer_phone" in existing:
        op.drop_column("system_settings", "issuer_phone")
