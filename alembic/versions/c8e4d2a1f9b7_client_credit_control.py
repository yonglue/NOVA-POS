"""add client_credit_control_enabled to system_settings

Revision ID: c8e4d2a1f9b7
Revises: e6f7a8b9c0d1
Create Date: 2026-12-21 18:45:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "c8e4d2a1f9b7"
down_revision: Union[str, None] = "e6f7a8b9c0d1"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def _has_column(table: str, column: str) -> bool:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    if not inspector.has_table(table):
        return False
    return any(col["name"] == column for col in inspector.get_columns(table))


def upgrade() -> None:
    if not _has_column("system_settings", "client_credit_control_enabled"):
        op.add_column(
            "system_settings",
            sa.Column(
                "client_credit_control_enabled",
                sa.Boolean(),
                nullable=False,
                server_default=sa.text("true"),
            ),
        )


def downgrade() -> None:
    if _has_column("system_settings", "client_credit_control_enabled"):
        op.drop_column("system_settings", "client_credit_control_enabled")
