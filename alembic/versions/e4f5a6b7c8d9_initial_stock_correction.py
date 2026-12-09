"""期初修正单：initial_stock_correction

Revision ID: e4f5a6b7c8d9
Revises: a1b2c3d4e5f7
Create Date: 2026-12-08
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "e4f5a6b7c8d9"
down_revision: Union[str, Sequence[str], None] = "a1b2c3d4e5f7"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "initial_stock_correction",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("part_id", sa.Integer(), nullable=False),
        sa.Column("original_transaction_id", sa.Integer(), nullable=True),
        sa.Column("original_quantity", sa.Integer(), nullable=False),
        sa.Column("new_quantity", sa.Integer(), nullable=False),
        sa.Column("delta", sa.Integer(), nullable=False),
        sa.Column("new_stock_after", sa.Integer(), nullable=False),
        sa.Column("batch_no", sa.String(length=64), nullable=False),
        sa.Column("reason", sa.String(length=200), nullable=False),
        sa.Column("operator", sa.String(length=100), nullable=False),
        sa.Column("created_at", sa.String(), nullable=False),
        sa.ForeignKeyConstraint(["part_id"], ["products.id"]),
        sa.ForeignKeyConstraint(
            ["original_transaction_id"], ["inventorytransaction.id"]
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_initial_stock_correction_part_id",
        "initial_stock_correction",
        ["part_id"],
        unique=False,
    )
    op.create_index(
        "ix_initial_stock_correction_original_transaction_id",
        "initial_stock_correction",
        ["original_transaction_id"],
        unique=False,
    )
    op.create_index(
        "ux_initial_stock_correction_batch_no",
        "initial_stock_correction",
        ["batch_no"],
        unique=True,
    )


def downgrade() -> None:
    op.drop_index(
        "ux_initial_stock_correction_batch_no",
        table_name="initial_stock_correction",
    )
    op.drop_index(
        "ix_initial_stock_correction_original_transaction_id",
        table_name="initial_stock_correction",
    )
    op.drop_index(
        "ix_initial_stock_correction_part_id",
        table_name="initial_stock_correction",
    )
    op.drop_table("initial_stock_correction")
