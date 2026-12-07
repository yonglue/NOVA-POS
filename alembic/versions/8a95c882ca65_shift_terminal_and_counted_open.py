"""shift terminal binding, counted opening, handover and daily settlement

一抽屉一人按终端隔离：
  * cashregistersession 增加 terminal_id / terminal_label / opening_counted /
    handover_from_id；
  * 唯一索引从 (operator, status) 改为 (terminal_id, operator, status)；
  * cash_movements 增加 category / terminal_id / authorized_by；
  * 新建 cash_daily_settlements（每终端每日对账）。

build.4 只放开终端绑定、开班点钞、盲点关班；交班分段、现金动作单据化、
终端日结的字段与表在这里一次到位，build.5 直接使用，不再迁移。

Revision ID: 8a95c882ca65
Revises: a7c1e9f2b6d4
Create Date: 2026-12-05
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "8a95c882ca65"
down_revision: Union[str, Sequence[str], None] = "a7c1e9f2b6d4"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    with op.batch_alter_table("cashregistersession") as batch:
        batch.add_column(
            sa.Column("terminal_id", sa.String(length=64), nullable=False, server_default="")
        )
        batch.add_column(
            sa.Column("terminal_label", sa.String(length=100), nullable=False, server_default="")
        )
        batch.add_column(
            sa.Column("opening_counted", sa.Boolean(), nullable=False, server_default=sa.text("false"))
        )
        batch.add_column(sa.Column("handover_from_id", sa.Integer(), nullable=True))
        batch.create_index("ix_cashregistersession_terminal_id", ["terminal_id"])

    with op.batch_alter_table("cash_movements") as batch:
        batch.add_column(sa.Column("category", sa.String(length=30), nullable=False, server_default=""))
        batch.add_column(sa.Column("terminal_id", sa.String(length=64), nullable=False, server_default=""))
        batch.add_column(
            sa.Column("authorized_by", sa.String(length=150), nullable=False, server_default="")
        )

    op.drop_index("ux_cashregistersession_open", table_name="cashregistersession")
    op.create_index(
        "ux_cashregistersession_open",
        "cashregistersession",
        ["terminal_id", "operator", "status"],
        unique=True,
        postgresql_where=sa.text("status = 'OPEN'"),
        sqlite_where=sa.text("status = 'OPEN'"),
    )

    op.create_table(
        "cash_daily_settlements",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("business_date", sa.String(length=10), nullable=False, server_default=""),
        sa.Column("terminal_id", sa.String(length=64), nullable=False, server_default=""),
        sa.Column("terminal_label", sa.String(length=100), nullable=False, server_default=""),
        sa.Column("expected_usd", sa.Float(), nullable=False, server_default="0"),
        sa.Column("expected_bs", sa.Float(), nullable=False, server_default="0"),
        sa.Column("counted_usd", sa.Float(), nullable=False, server_default="0"),
        sa.Column("counted_bs", sa.Float(), nullable=False, server_default="0"),
        sa.Column("difference_usd", sa.Float(), nullable=False, server_default="0"),
        sa.Column("difference_bs", sa.Float(), nullable=False, server_default="0"),
        sa.Column("shift_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("first_shift_id", sa.Integer(), nullable=True),
        sa.Column("last_shift_id", sa.Integer(), nullable=True),
        sa.Column("status", sa.String(length=20), nullable=False, server_default="DRAFT"),
        sa.Column("confirmed_by", sa.String(length=150), nullable=False, server_default=""),
        sa.Column("confirmed_at", sa.String(length=30), nullable=True),
        sa.Column("notes", sa.String(length=500), nullable=False, server_default=""),
        sa.Column("created_at", sa.DateTime(), nullable=True),
        sa.UniqueConstraint("business_date", "terminal_id", name="uq_cash_daily_settlement_day"),
    )
    op.create_index(
        "ix_cash_daily_settlements_business_date",
        "cash_daily_settlements",
        ["business_date"],
    )


def downgrade() -> None:
    op.drop_index("ix_cash_daily_settlements_business_date", table_name="cash_daily_settlements")
    op.drop_table("cash_daily_settlements")

    op.drop_index("ux_cashregistersession_open", table_name="cashregistersession")
    op.create_index(
        "ux_cashregistersession_open",
        "cashregistersession",
        ["operator", "status"],
        unique=True,
        postgresql_where=sa.text("status = 'OPEN'"),
        sqlite_where=sa.text("status = 'OPEN'"),
    )

    with op.batch_alter_table("cash_movements") as batch:
        batch.drop_column("authorized_by")
        batch.drop_column("terminal_id")
        batch.drop_column("category")

    with op.batch_alter_table("cashregistersession") as batch:
        batch.drop_index("ix_cashregistersession_terminal_id")
        batch.drop_column("handover_from_id")
        batch.drop_column("opening_counted")
        batch.drop_column("terminal_label")
        batch.drop_column("terminal_id")