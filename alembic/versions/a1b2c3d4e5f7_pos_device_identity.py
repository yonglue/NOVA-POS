"""收银设备身份：pos_device

Revision ID: a1b2c3d4e5f7
Revises: d8e9f0a1b2c3
Create Date: 2026-12-08
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "a1b2c3d4e5f7"
down_revision: Union[str, Sequence[str], None] = "d8e9f0a1b2c3"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "pos_device",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("device_id", sa.String(length=64), nullable=False),
        sa.Column("fingerprint", sa.String(length=128), nullable=False),
        sa.Column("hostname", sa.String(length=120), nullable=False),
        sa.Column("os_name", sa.String(length=80), nullable=False),
        sa.Column("app_version", sa.String(length=40), nullable=False),
        sa.Column("store_id", sa.Integer(), nullable=True),
        sa.Column("register_code", sa.String(length=64), nullable=True),
        sa.Column("status", sa.String(length=20), nullable=False),
        sa.Column("first_seen_at", sa.String(), nullable=False),
        sa.Column("last_seen_at", sa.String(), nullable=False),
        sa.Column("bound_by", sa.String(length=100), nullable=False),
        sa.Column("bound_at", sa.String(), nullable=True),
        sa.Column("disabled_at", sa.String(), nullable=True),
        sa.Column("notes", sa.String(length=500), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_pos_device_device_id", "pos_device", ["device_id"], unique=True)
    op.create_index("ux_pos_device_fingerprint", "pos_device", ["fingerprint"], unique=True)
    op.create_index("ix_pos_device_register_code", "pos_device", ["register_code"], unique=False)
    op.create_index("ix_pos_device_status", "pos_device", ["status"], unique=False)
    op.create_index("ix_pos_device_store_id", "pos_device", ["store_id"], unique=False)


def downgrade() -> None:
    op.drop_index("ix_pos_device_store_id", table_name="pos_device")
    op.drop_index("ix_pos_device_status", table_name="pos_device")
    op.drop_index("ix_pos_device_register_code", table_name="pos_device")
    op.drop_index("ux_pos_device_fingerprint", table_name="pos_device")
    op.drop_index("ix_pos_device_device_id", table_name="pos_device")
    op.drop_table("pos_device")
