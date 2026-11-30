"""payroll_ve_benefits

Revision ID: b4c5d6e7f8a9
Revises: a3b4c5d6e7f8
Create Date: 2026-11-29
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "b4c5d6e7f8a9"
down_revision: Union[str, None] = "a3b4c5d6e7f8"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None



def upgrade() -> None:
    op.create_table(
        "payroll_benefit_ledger",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("employee_id", sa.Integer(), sa.ForeignKey("employee.id"), nullable=False),
        sa.Column("employee_code", sa.String(40), nullable=True),
        sa.Column("employee_name", sa.String(120), nullable=True),
        sa.Column("benefit_type", sa.String(24), nullable=False, server_default="PRESTACIONES"),
        sa.Column("period_start", sa.String(10), nullable=False),
        sa.Column("period_end", sa.String(10), nullable=False),
        sa.Column("deposit_date", sa.String(10), nullable=True),
        sa.Column("days", sa.Integer(), nullable=False, server_default="15"),
        sa.Column("monthly_normal_ves", sa.Numeric(24, 6), nullable=False, server_default="0"),
        sa.Column("integral_daily_ves", sa.Numeric(24, 6), nullable=False, server_default="0"),
        sa.Column("amount_ves", sa.Numeric(24, 6), nullable=False, server_default="0"),
        sa.Column("status", sa.String(12), nullable=False, server_default="ACCRUED"),
        sa.Column("reference", sa.String(120), nullable=True),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("created_by", sa.String(120), nullable=True),
        sa.Column("created_at", sa.String(20), nullable=False),
        sa.UniqueConstraint(
            "employee_id", "benefit_type", "period_start", "period_end",
            name="uq_payroll_benefit_employee_type_period",
        ),
    )
    op.create_index("ix_payroll_benefit_ledger_employee_id", "payroll_benefit_ledger", ["employee_id"])
    op.create_index("ix_payroll_benefit_ledger_period_start", "payroll_benefit_ledger", ["period_start"])

    op.create_table(
        "payroll_settlement",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("employee_id", sa.Integer(), sa.ForeignKey("employee.id"), nullable=False),
        sa.Column("employee_code", sa.String(40), nullable=True),
        sa.Column("employee_name", sa.String(120), nullable=True),
        sa.Column("termination_date", sa.String(10), nullable=False),
        sa.Column("reason", sa.String(32), nullable=False, server_default="RENUNCIA"),
        sa.Column("years_of_service", sa.Numeric(24, 6), nullable=False, server_default="0"),
        sa.Column("monthly_normal_ves", sa.Numeric(24, 6), nullable=False, server_default="0"),
        sa.Column("bcv_rate", sa.Numeric(24, 6), nullable=False, server_default="0"),
        sa.Column("vacation_days", sa.Numeric(24, 6), nullable=False, server_default="0"),
        sa.Column("vacation_amount_ves", sa.Numeric(24, 6), nullable=False, server_default="0"),
        sa.Column("vacation_bonus_days", sa.Numeric(24, 6), nullable=False, server_default="0"),
        sa.Column("vacation_bonus_amount_ves", sa.Numeric(24, 6), nullable=False, server_default="0"),
        sa.Column("utilidades_days", sa.Numeric(24, 6), nullable=False, server_default="0"),
        sa.Column("utilidades_amount_ves", sa.Numeric(24, 6), nullable=False, server_default="0"),
        sa.Column("pending_salary_ves", sa.Numeric(24, 6), nullable=False, server_default="0"),
        sa.Column("other_income_ves", sa.Numeric(24, 6), nullable=False, server_default="0"),
        sa.Column("prestaciones_ledger_ves", sa.Numeric(24, 6), nullable=False, server_default="0"),
        sa.Column("prestaciones_statutory_ves", sa.Numeric(24, 6), nullable=False, server_default="0"),
        sa.Column("prestaciones_payable_ves", sa.Numeric(24, 6), nullable=False, server_default="0"),
        sa.Column("advances_ves", sa.Numeric(24, 6), nullable=False, server_default="0"),
        sa.Column("other_deductions_ves", sa.Numeric(24, 6), nullable=False, server_default="0"),
        sa.Column("total_ves", sa.Numeric(24, 6), nullable=False, server_default="0"),
        sa.Column("status", sa.String(12), nullable=False, server_default="DRAFT"),
        sa.Column("calculation_snapshot_json", sa.Text(), nullable=True),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("created_by", sa.String(120), nullable=True),
        sa.Column("approved_by", sa.String(120), nullable=True),
        sa.Column("approved_at", sa.String(20), nullable=True),
        sa.Column("created_at", sa.String(20), nullable=False),
        sa.Column("updated_at", sa.String(20), nullable=False),
    )
    op.create_index("ix_payroll_settlement_employee_id", "payroll_settlement", ["employee_id"])
    op.create_index("ix_payroll_settlement_termination_date", "payroll_settlement", ["termination_date"])


def downgrade() -> None:
    op.drop_index("ix_payroll_settlement_termination_date", table_name="payroll_settlement")
    op.drop_index("ix_payroll_settlement_employee_id", table_name="payroll_settlement")
    op.drop_table("payroll_settlement")
    op.drop_index("ix_payroll_benefit_ledger_period_start", table_name="payroll_benefit_ledger")
    op.drop_index("ix_payroll_benefit_ledger_employee_id", table_name="payroll_benefit_ledger")
    op.drop_table("payroll_benefit_ledger")
