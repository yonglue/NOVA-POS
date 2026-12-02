"""payroll_ve_settlement_payments

Revision ID: c5d6e7f8a9b0
Revises: b4c5d6e7f8a9
Create Date: 2026-11-29
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "c5d6e7f8a9b0"
down_revision: Union[str, None] = "b4c5d6e7f8a9"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("payroll_settlement", sa.Column("paid_ves", sa.Numeric(24, 6), nullable=False, server_default="0"))
    op.add_column("payroll_settlement", sa.Column("paid_usd", sa.Numeric(24, 6), nullable=False, server_default="0"))
    op.add_column("payroll_settlement", sa.Column("paid_at", sa.String(20), nullable=True))
    op.add_column("payroll_settlement", sa.Column("paid_by", sa.String(120), nullable=True))
    op.add_column("payroll_settlement", sa.Column("void_reason", sa.Text(), nullable=True))
    op.add_column("payroll_settlement", sa.Column("voided_by", sa.String(120), nullable=True))
    op.add_column("payroll_settlement", sa.Column("voided_at", sa.String(20), nullable=True))

    op.create_table(
        "payroll_settlement_payment",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("settlement_id", sa.Integer(), sa.ForeignKey("payroll_settlement.id"), nullable=False),
        sa.Column("employee_id", sa.Integer(), sa.ForeignKey("employee.id"), nullable=False),
        sa.Column("amount", sa.Numeric(24, 6), nullable=False, server_default="0"),
        sa.Column("currency", sa.String(8), nullable=False, server_default="VES"),
        sa.Column("amount_ves", sa.Numeric(24, 6), nullable=False, server_default="0"),
        sa.Column("amount_usd", sa.Numeric(24, 6), nullable=False, server_default="0"),
        sa.Column("bcv_rate", sa.Numeric(24, 6), nullable=False, server_default="0"),
        sa.Column("payment_method", sa.String(40), nullable=False),
        sa.Column("reference", sa.String(120), nullable=True),
        sa.Column("shift_id", sa.Integer(), sa.ForeignKey("cashregistersession.id"), nullable=True),
        sa.Column("affects_cash", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("status", sa.String(12), nullable=False, server_default="ACTIVE"),
        sa.Column("paid_at", sa.String(20), nullable=False),
        sa.Column("paid_by", sa.String(120), nullable=True),
    )
    op.create_index("ix_payroll_settlement_payment_settlement_id", "payroll_settlement_payment", ["settlement_id"])
    op.create_index("ix_payroll_settlement_payment_employee_id", "payroll_settlement_payment", ["employee_id"])
    op.create_index("ix_payroll_settlement_payment_shift_id", "payroll_settlement_payment", ["shift_id"])


def downgrade() -> None:
    op.drop_index("ix_payroll_settlement_payment_shift_id", table_name="payroll_settlement_payment")
    op.drop_index("ix_payroll_settlement_payment_employee_id", table_name="payroll_settlement_payment")
    op.drop_index("ix_payroll_settlement_payment_settlement_id", table_name="payroll_settlement_payment")
    op.drop_table("payroll_settlement_payment")
    for column in ("voided_at", "voided_by", "void_reason", "paid_by", "paid_at", "paid_usd", "paid_ves"):
        op.drop_column("payroll_settlement", column)
