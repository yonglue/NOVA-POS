"""Shift takeover close reason (TRASPASO) for broken-terminal segments.

Revision ID: c4e8f1a2b3d6
Revises: f3a9c2d7e1b4
Create Date: 2026-12-30
"""

from alembic import op
import sqlalchemy as sa


revision = "c4e8f1a2b3d6"
down_revision = "f3a9c2d7e1b4"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column(
        "cashregistersession",
        sa.Column("close_reason", sa.String(length=30), nullable=False, server_default=""),
    )


def downgrade():
    op.drop_column("cashregistersession", "close_reason")
