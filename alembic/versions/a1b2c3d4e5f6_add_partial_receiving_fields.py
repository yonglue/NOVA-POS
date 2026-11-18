"""add partial receiving and PO metadata

Revision ID: a1b2c3d4e5f6
Revises: 9b2c4d6e8f0a
Create Date: 2026-11-18
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "a1b2c3d4e5f6"
down_revision: Union[str, Sequence[str], None] = "9b2c4d6e8f0a"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def _columns(bind, table: str) -> set[str]:
    return {col["name"] for col in sa.inspect(bind).get_columns(table)}


def upgrade() -> None:
    bind = op.get_bind()
    if "purchase_orders" not in set(sa.inspect(bind).get_table_names()):
        return

    cols = _columns(bind, "purchase_orders")
    if "expected_date" not in cols:
        op.add_column("purchase_orders", sa.Column("expected_date", sa.Date(), nullable=True))
    if "payment_terms_days" not in cols:
        op.add_column(
            "purchase_orders",
            sa.Column("payment_terms_days", sa.Integer(), nullable=False, server_default="30"),
        )
    if "supplier_invoice_no" not in cols:
        op.add_column(
            "purchase_orders",
            sa.Column("supplier_invoice_no", sa.String(length=100), nullable=True),
        )
    if "notes" not in cols:
        op.add_column("purchase_orders", sa.Column("notes", sa.Text(), nullable=True))
    if "received_amount_usd" not in cols:
        op.add_column(
            "purchase_orders",
            sa.Column("received_amount_usd", sa.Float(), nullable=False, server_default="0"),
        )
    if "received_items_json" not in cols:
        op.add_column("purchase_orders", sa.Column("received_items_json", sa.Text(), nullable=True))

    # 老数据：已完成的采购单视为整单收货；中断在 RECEIVING 的单据回退为待收货。
    op.execute(
        sa.text(
            "UPDATE purchase_orders SET received_amount_usd = total_amount_usd "
            "WHERE status = 'RECEIVED' AND COALESCE(received_amount_usd, 0) = 0"
        )
    )
    op.execute(
        sa.text(
            "UPDATE purchase_orders SET received_items_json = items_json "
            "WHERE status = 'RECEIVED' AND received_items_json IS NULL"
        )
    )
    op.execute(
        sa.text(
            "UPDATE purchase_orders SET status = 'PENDING' WHERE status = 'RECEIVING'"
        )
    )


def downgrade() -> None:
    bind = op.get_bind()
    if "purchase_orders" not in set(sa.inspect(bind).get_table_names()):
        return
    cols = _columns(bind, "purchase_orders")
    for name in (
        "received_items_json",
        "received_amount_usd",
        "notes",
        "supplier_invoice_no",
        "payment_terms_days",
        "expected_date",
    ):
        if name in cols:
            op.drop_column("purchase_orders", name)
