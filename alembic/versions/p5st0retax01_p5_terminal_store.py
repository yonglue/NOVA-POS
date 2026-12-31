"""multi-store P5：税控终端归属门店 fiscal_terminal.store_id

Revision ID: p5st0retax01
Revises: tr4nsf3r5a6b7
Create Date: 2026-12-29
"""

import sqlalchemy as sa
from alembic import op

revision = "p5st0retax01"
down_revision = "tr4nsf3r5a6b7"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("fiscal_terminal") as batch:
        batch.add_column(sa.Column("store_id", sa.Integer(), nullable=True))
        batch.create_index("ix_fiscal_terminal_store_id", ["store_id"])


def downgrade() -> None:
    with op.batch_alter_table("fiscal_terminal") as batch:
        batch.drop_index("ix_fiscal_terminal_store_id")
        batch.drop_column("store_id")
