"""payroll VE advances and payroll item deductions

Revision ID: a3b4c5d6e7f8
Revises: f2a3b4c5d6e7
Create Date: 2026-11-29
"""
from alembic import op
import sqlalchemy as sa

revision = "a3b4c5d6e7f8"
down_revision = "f2a3b4c5d6e7"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "payroll_item",
        sa.Column("advance_deduction_ves", sa.Numeric(24, 6), nullable=False, server_default="0"),
    )
    op.add_column(
        "payroll_item",
        sa.Column("advance_deduction_usd", sa.Numeric(24, 6), nullable=False, server_default="0"),
    )

    op.create_table(
        "payroll_advance",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("employee_id", sa.Integer(), sa.ForeignKey("employee.id"), nullable=False),
        sa.Column("employee_code", sa.String(40), nullable=True),
        sa.Column("employee_name", sa.String(120), nullable=True),
        sa.Column("advance_date", sa.String(10), nullable=False),
        sa.Column("currency", sa.String(8), nullable=False, server_default="VES"),
        sa.Column("amount", sa.Numeric(24, 6), nullable=False, server_default="0"),
        sa.Column("bcv_rate", sa.Numeric(24, 6), nullable=False, server_default="0"),
        sa.Column("amount_ves", sa.Numeric(24, 6), nullable=False, server_default="0"),
        sa.Column("amount_usd", sa.Numeric(24, 6), nullable=False, server_default="0"),
        sa.Column("deducted_amount", sa.Numeric(24, 6), nullable=False, server_default="0"),
        sa.Column("status", sa.String(12), nullable=False, server_default="OPEN"),
        sa.Column("source", sa.String(20), nullable=False, server_default="MANUAL"),
        sa.Column("payment_method", sa.String(40), nullable=True),
        sa.Column("shift_id", sa.Integer(), sa.ForeignKey("cashregistersession.id"), nullable=True),
        sa.Column("affects_cash", sa.Boolean(), nullable=False, server_default="false"),
        sa.Column("reference", sa.String(120), nullable=True),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("created_by", sa.String(120), nullable=True),
        sa.Column("created_at", sa.String(20), nullable=False),
        sa.Column("updated_at", sa.String(20), nullable=False),
    )
    op.create_index("ix_payroll_advance_employee_id", "payroll_advance", ["employee_id"])
    op.create_index("ix_payroll_advance_advance_date", "payroll_advance", ["advance_date"])
    op.create_index("ix_payroll_advance_shift_id", "payroll_advance", ["shift_id"])

    op.create_table(
        "payroll_advance_application",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("advance_id", sa.Integer(), sa.ForeignKey("payroll_advance.id"), nullable=False),
        sa.Column("payroll_item_id", sa.Integer(), sa.ForeignKey("payroll_item.id"), nullable=False),
        sa.Column("period_id", sa.Integer(), sa.ForeignKey("payroll_period.id"), nullable=False),
        sa.Column("employee_id", sa.Integer(), sa.ForeignKey("employee.id"), nullable=False),
        sa.Column("currency", sa.String(8), nullable=False, server_default="VES"),
        sa.Column("amount", sa.Numeric(24, 6), nullable=False, server_default="0"),
        sa.Column("amount_ves", sa.Numeric(24, 6), nullable=False, server_default="0"),
        sa.Column("amount_usd", sa.Numeric(24, 6), nullable=False, server_default="0"),
        sa.Column("bcv_rate", sa.Numeric(24, 6), nullable=False, server_default="0"),
        sa.Column("applied_at", sa.String(20), nullable=False),
        sa.Column("applied_by", sa.String(120), nullable=True),
        sa.UniqueConstraint(
            "advance_id",
            "payroll_item_id",
            name="uq_payroll_advance_application_advance_item",
        ),
    )
    op.create_index("ix_payroll_advance_application_advance_id", "payroll_advance_application", ["advance_id"])
    op.create_index("ix_payroll_advance_application_payroll_item_id", "payroll_advance_application", ["payroll_item_id"])
    op.create_index("ix_payroll_advance_application_period_id", "payroll_advance_application", ["period_id"])
    op.create_index("ix_payroll_advance_application_employee_id", "payroll_advance_application", ["employee_id"])


def downgrade() -> None:
    op.drop_table("payroll_advance_application")
    op.drop_table("payroll_advance")
    op.drop_column("payroll_item", "advance_deduction_usd")
    op.drop_column("payroll_item", "advance_deduction_ves")
