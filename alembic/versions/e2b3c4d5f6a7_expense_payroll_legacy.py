"""classify legacy salary expenses as payroll

Revision ID: e2b3c4d5f6a7
Revises: d9a5b3e7f2c4
Create Date: 2026-11-22
"""
import unicodedata

import sqlalchemy as sa
from alembic import op

revision = "e2b3c4d5f6a7"
down_revision = "d9a5b3e7f2c4"
branch_labels = None
depends_on = None

SALARY = {"NOMINA", "NOMINAS", "SALARIO", "SALARIOS", "SUELDO", "SUELDOS", "工资", "薪资", "薪水"}


def _is_salary_category(value):
    normalized = unicodedata.normalize("NFKD", value or "")
    normalized = "".join(ch for ch in normalized if not unicodedata.combining(ch))
    normalized = "".join(ch for ch in normalized.upper() if ch.isalnum())
    return normalized in SALARY


def upgrade():
    op.add_column("expenses", sa.Column("is_payroll_legacy", sa.Boolean(), nullable=False, server_default=sa.false()))
    op.create_index("ix_expenses_is_payroll_legacy", "expenses", ["is_payroll_legacy"], unique=False)

    bind = op.get_bind()
    rows = bind.execute(sa.text("SELECT id, category FROM expenses")).fetchall()
    for expense_id, category in rows:
        if _is_salary_category(category):
            bind.execute(
                sa.text("UPDATE expenses SET is_payroll_legacy = TRUE WHERE id = :id"),
                {"id": expense_id},
            )

    if bind.dialect.name != "sqlite":
        op.alter_column("expenses", "is_payroll_legacy", server_default=None)


def downgrade():
    op.drop_index("ix_expenses_is_payroll_legacy", table_name="expenses")
    op.drop_column("expenses", "is_payroll_legacy")
