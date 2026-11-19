"""add operational redline thresholds to system settings

Revision ID: d7e8f9a0b1c2
Revises: c4d5e6f7a8b9
Create Date: 2026-11-19
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "d7e8f9a0b1c2"
down_revision: Union[str, Sequence[str], None] = "c4d5e6f7a8b9"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

COLUMNS = (
    ("refund_approval_amount_usd", "100.0"),
    ("refund_approval_ratio_pct", "30.0"),
    ("purchase_price_alert_pct", "30.0"),
    ("purchase_price_admin_pct", "50.0"),
)


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    if "system_settings" not in set(inspector.get_table_names()):
        return
    existing = {col["name"] for col in inspector.get_columns("system_settings")}
    for name, default in COLUMNS:
        if name not in existing:
            op.add_column(
                "system_settings",
                sa.Column(name, sa.Float(), nullable=False, server_default=default),
            )


def downgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    if "system_settings" not in set(inspector.get_table_names()):
        return
    existing = {col["name"] for col in inspector.get_columns("system_settings")}
    for name, _default in reversed(COLUMNS):
        if name in existing:
            op.drop_column("system_settings", name)
