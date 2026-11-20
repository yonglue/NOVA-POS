"""add order refund records

Revision ID: 91be2d5a74c3
Revises: 7c4e91a2d6f8
Create Date: 2026-11-11
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "91be2d5a74c3"
down_revision: Union[str, Sequence[str], None] = "7c4e91a2d6f8"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def _tables(bind):
    return set(sa.inspect(bind).get_table_names())


def _indexes(bind, table):
    inspector = sa.inspect(bind)
    if table not in inspector.get_table_names():
        return set()
    return {index["name"] for index in inspector.get_indexes(table)}


def upgrade() -> None:
    bind = op.get_bind()
    if "order_refund_records" not in _tables(bind):
        op.create_table(
            "order_refund_records",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("order_id", sa.Integer(), nullable=False),
            sa.Column("client_id", sa.Integer(), nullable=True),
            sa.Column("refund_amount_usd", sa.Float(), nullable=False),
            sa.Column("returned_paid_usd", sa.Float(), nullable=False),
            sa.Column("reversed_debt_usd", sa.Float(), nullable=False),
            sa.Column("created_at", sa.DateTime(), nullable=False),
            sa.Column("created_by", sa.String(length=100), nullable=False),
            sa.ForeignKeyConstraint(["order_id"], ["orders.id"]),
            sa.ForeignKeyConstraint(["client_id"], ["client.id"]),
        )

    indexes = _indexes(bind, "order_refund_records")
    if "ix_order_refund_records_order_id" not in indexes:
        op.create_index(
            "ix_order_refund_records_order_id",
            "order_refund_records",
            ["order_id"],
            unique=True,
        )
    if "ix_order_refund_records_client_id" not in indexes:
        op.create_index(
            "ix_order_refund_records_client_id",
            "order_refund_records",
            ["client_id"],
            unique=False,
        )


def downgrade() -> None:
    bind = op.get_bind()
    if "order_refund_records" in _tables(bind):
        op.drop_table("order_refund_records")
