"""payroll_payslip_issue

Revision ID: b0c1d2e3f4a5
Revises: a9b0c1d2e3f4
Create Date: 2026-11-29
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "b0c1d2e3f4a5"
down_revision: Union[str, None] = "a9b0c1d2e3f4"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "payroll_payslip_issue",
        sa.Column("id", sa.Integer(), primary_key=True, nullable=False),
        sa.Column("period_id", sa.Integer(), sa.ForeignKey("payroll_period.id"), nullable=False),
        sa.Column("item_id", sa.Integer(), sa.ForeignKey("payroll_item.id"), nullable=False),
        sa.Column("employee_id", sa.Integer(), sa.ForeignKey("employee.id"), nullable=True),
        sa.Column("employee_code", sa.String(40), nullable=False, server_default=""),
        sa.Column("doc_no", sa.String(80), nullable=False),
        sa.Column("copy_no", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("issued_at", sa.String(20), nullable=False),
        sa.Column("issued_by", sa.String(120), nullable=True),
        sa.Column("pdf_sha256", sa.String(64), nullable=False, server_default=""),
        sa.Column("template_version", sa.String(24), nullable=False, server_default="A4_2UP_V1"),
    )
    op.create_index("ix_payroll_payslip_issue_period_id", "payroll_payslip_issue", ["period_id"])
    op.create_index("ix_payroll_payslip_issue_item_id", "payroll_payslip_issue", ["item_id"])
    op.create_index("ix_payroll_payslip_issue_employee_id", "payroll_payslip_issue", ["employee_id"])


def downgrade() -> None:
    op.drop_index("ix_payroll_payslip_issue_employee_id", table_name="payroll_payslip_issue")
    op.drop_index("ix_payroll_payslip_issue_item_id", table_name="payroll_payslip_issue")
    op.drop_index("ix_payroll_payslip_issue_period_id", table_name="payroll_payslip_issue")
    op.drop_table("payroll_payslip_issue")
