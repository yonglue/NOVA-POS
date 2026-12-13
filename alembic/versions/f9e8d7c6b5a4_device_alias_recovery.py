"""pos_device: add alias and recovery request fields

Revision ID: f9e8d7c6b5a4
Revises: e8b7c6d5a4f3
Create Date: 2026-12-10
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "f9e8d7c6b5a4"
down_revision: Union[str, Sequence[str], None] = "e8b7c6d5a4f3"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "pos_device",
        sa.Column("alias", sa.String(length=80), nullable=False, server_default=""),
    )
    op.add_column(
        "pos_device",
        sa.Column("recovery_code", sa.String(length=64), nullable=True),
    )
    op.add_column(
        "pos_device",
        sa.Column("recovery_requested_at", sa.String(length=19), nullable=True),
    )
    op.add_column(
        "pos_device",
        sa.Column(
            "recovery_requested_by",
            sa.String(length=100),
            nullable=False,
            server_default="",
        ),
    )


def downgrade() -> None:
    op.drop_column("pos_device", "recovery_requested_by")
    op.drop_column("pos_device", "recovery_requested_at")
    op.drop_column("pos_device", "recovery_code")
    op.drop_column("pos_device", "alias")
