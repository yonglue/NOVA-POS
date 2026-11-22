"""cash shift close loop: opening float, movements, shift links

Revision ID: d4e5f6a7b8c9
Revises: b3e8d5f7a1c9
Create Date: 2026-11-22

把「日结」升级为真正的班次结算：
- cashregistersession 增加开班时间、状态、期初备用金、授权/差异原因
- 新增 cash_movements（钱箱存取）
- 订单/退款/回款/开支增加 shift_id；回款增加原币与汇率快照

旧记录保持可查询：status 迁移为 CLOSED，opened_at 回填 closed_at。
SQLite 走 batch 重建表，PostgreSQL 直接 ALTER。
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "d4e5f6a7b8c9"
down_revision: Union[str, Sequence[str], None] = "b3e8d5f7a1c9"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # ── 班次头 ─────────────────────────────────────────────────
    with op.batch_alter_table("cashregistersession") as batch:
        batch.add_column(sa.Column("opened_at", sa.String(), nullable=True))
        batch.alter_column(
            "closed_at",
            existing_type=sa.String(),
            existing_nullable=False,
            nullable=True,
        )
        batch.add_column(
            sa.Column("status", sa.String(length=20), nullable=False, server_default="CLOSED"),
        )
        batch.add_column(
            sa.Column("opened_by", sa.String(length=100), nullable=False, server_default=""),
        )
        batch.add_column(
            sa.Column("closed_by", sa.String(length=100), nullable=False, server_default=""),
        )
        batch.add_column(
            sa.Column("opening_float_usd", sa.Float(), nullable=False, server_default="0"),
        )
        batch.add_column(
            sa.Column("opening_float_bs", sa.Float(), nullable=False, server_default="0"),
        )
        batch.add_column(
            sa.Column("authorized_by", sa.String(length=150), nullable=False, server_default=""),
        )
        batch.add_column(
            sa.Column("difference_reason", sa.String(length=500), nullable=False, server_default=""),
        )
    op.execute(
        "UPDATE cashregistersession SET opened_at = closed_at "
        "WHERE opened_at IS NULL AND closed_at IS NOT NULL"
    )

    # ── 钱箱现金流动 ────────────────────────────────────────────
    op.create_table(
        "cash_movements",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("shift_id", sa.Integer(), nullable=False),
        sa.Column("movement_type", sa.String(length=20), nullable=False, server_default="CASH_IN"),
        sa.Column("amount", sa.Float(), nullable=False, server_default="0"),
        sa.Column("currency", sa.String(length=10), nullable=False, server_default="USD"),
        sa.Column("exchange_rate", sa.Float(), nullable=False, server_default="0"),
        sa.Column("reference", sa.String(length=150), nullable=False, server_default=""),
        sa.Column("notes", sa.String(length=500), nullable=False, server_default=""),
        sa.Column("created_by", sa.String(length=100), nullable=False, server_default=""),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(["shift_id"], ["cashregistersession.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_cash_movements_shift_id"), "cash_movements", ["shift_id"], unique=False)

    # ── 业务单据归属班次 ────────────────────────────────────────
    for table, column in (
        ("orders", "shift_id"),
        ("expenses", "shift_id"),
        ("order_refund_records", "shift_id"),
    ):
        with op.batch_alter_table(table) as batch:
            batch.add_column(sa.Column(column, sa.Integer(), nullable=True))
            batch.create_foreign_key(
                f"fk_{table}_{column}", "cashregistersession", [column], ["id"]
            )
        op.create_index(op.f(f"ix_{table}_{column}"), table, [column], unique=False)

    # ── 回款原币/汇率快照，避免历史日结按当前汇率漂移 ─────────────
    with op.batch_alter_table("clientpaymentrecord") as batch:
        batch.add_column(sa.Column("shift_id", sa.Integer(), nullable=True))
        batch.create_foreign_key(
            "fk_clientpaymentrecord_shift_id", "cashregistersession", ["shift_id"], ["id"]
        )
        batch.add_column(
            sa.Column("bcv_rate", sa.Float(), nullable=False, server_default="0"),
        )
        batch.add_column(
            sa.Column("original_currency", sa.String(length=10), nullable=False, server_default="USD"),
        )
        batch.add_column(
            sa.Column("original_amount", sa.Float(), nullable=False, server_default="0"),
        )
        batch.add_column(sa.Column("payment_splits", sa.Text(), nullable=True))
    op.create_index(
        op.f("ix_clientpaymentrecord_shift_id"),
        "clientpaymentrecord",
        ["shift_id"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index(op.f("ix_clientpaymentrecord_shift_id"), table_name="clientpaymentrecord")
    with op.batch_alter_table("clientpaymentrecord") as batch:
        batch.drop_constraint("fk_clientpaymentrecord_shift_id", type_="foreignkey")
        for column in ("payment_splits", "original_amount", "original_currency", "bcv_rate", "shift_id"):
            batch.drop_column(column)

    for table, column in (
        ("order_refund_records", "shift_id"),
        ("expenses", "shift_id"),
        ("orders", "shift_id"),
    ):
        op.drop_index(op.f(f"ix_{table}_{column}"), table_name=table)
        with op.batch_alter_table(table) as batch:
            batch.drop_constraint(f"fk_{table}_{column}", type_="foreignkey")
            batch.drop_column(column)

    op.drop_index(op.f("ix_cash_movements_shift_id"), table_name="cash_movements")
    op.drop_table("cash_movements")

    with op.batch_alter_table("cashregistersession") as batch:
        for column in (
            "difference_reason",
            "authorized_by",
            "opening_float_bs",
            "opening_float_usd",
            "closed_by",
            "opened_by",
            "status",
            "opened_at",
        ):
            batch.drop_column(column)
        batch.alter_column(
            "closed_at",
            existing_type=sa.String(),
            existing_nullable=True,
            nullable=False,
        )
