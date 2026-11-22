"""staff profile fields and payroll ledger

Revision ID: b3e8d5f7a1c9
Revises: a7c1e3b5d9f2
Create Date: 2026-11-21

一期工资台账：payroll_period + payroll_item；员工档案字段全部可空，旧账号不受影响。
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
import sqlmodel

revision: str = "b3e8d5f7a1c9"
down_revision: Union[str, Sequence[str], None] = "a7c1e3b5d9f2"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # ── 员工档案 ────────────────────────────────────────────────
    op.add_column("staffuser", sa.Column("full_name", sqlmodel.sql.sqltypes.AutoString(length=120), nullable=True))
    op.add_column("staffuser", sa.Column("id_number", sqlmodel.sql.sqltypes.AutoString(length=40), nullable=True))
    op.add_column("staffuser", sa.Column("phone", sqlmodel.sql.sqltypes.AutoString(length=40), nullable=True))
    op.add_column("staffuser", sa.Column("email", sqlmodel.sql.sqltypes.AutoString(length=120), nullable=True))
    op.add_column("staffuser", sa.Column("position", sqlmodel.sql.sqltypes.AutoString(length=80), nullable=True))
    op.add_column("staffuser", sa.Column("department", sqlmodel.sql.sqltypes.AutoString(length=80), nullable=True))
    op.add_column("staffuser", sa.Column("hire_date", sqlmodel.sql.sqltypes.AutoString(length=10), nullable=True))
    op.add_column("staffuser", sa.Column("address", sa.Text(), nullable=True))
    op.add_column("staffuser", sa.Column("emergency_contact_name", sqlmodel.sql.sqltypes.AutoString(length=120), nullable=True))
    op.add_column("staffuser", sa.Column("emergency_contact_phone", sqlmodel.sql.sqltypes.AutoString(length=40), nullable=True))
    op.add_column("staffuser", sa.Column("notes", sa.Text(), nullable=True))

    # ── 工资台账 ────────────────────────────────────────────────
    op.create_table(
        "payroll_period",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("period_start", sqlmodel.sql.sqltypes.AutoString(length=10), nullable=False),
        sa.Column("period_end", sqlmodel.sql.sqltypes.AutoString(length=10), nullable=False),
        sa.Column("status", sqlmodel.sql.sqltypes.AutoString(), nullable=False),
        sa.Column("note", sa.Text(), nullable=True),
        sa.Column("created_at", sqlmodel.sql.sqltypes.AutoString(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_payroll_period_period_start"), "payroll_period", ["period_start"], unique=False)

    op.create_table(
        "payroll_item",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("period_id", sa.Integer(), nullable=False),
        sa.Column("staff_id", sa.Integer(), nullable=True),
        sa.Column("staff_username", sqlmodel.sql.sqltypes.AutoString(length=120), nullable=False),
        sa.Column("staff_full_name", sqlmodel.sql.sqltypes.AutoString(length=120), nullable=True),
        sa.Column("base_salary", sa.Float(), nullable=False),
        sa.Column("bonus", sa.Float(), nullable=False),
        sa.Column("deductions", sa.Float(), nullable=False),
        sa.Column("net_salary", sa.Float(), nullable=False),
        sa.Column("currency", sqlmodel.sql.sqltypes.AutoString(length=8), nullable=False),
        sa.Column("bcv_rate", sa.Float(), nullable=False),
        sa.Column("payment_method", sqlmodel.sql.sqltypes.AutoString(length=40), nullable=True),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.ForeignKeyConstraint(["period_id"], ["payroll_period.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_payroll_item_period_id"), "payroll_item", ["period_id"], unique=False)
    op.create_index(op.f("ix_payroll_item_staff_id"), "payroll_item", ["staff_id"], unique=False)
    op.create_index(op.f("ix_payroll_item_staff_username"), "payroll_item", ["staff_username"], unique=False)


def downgrade() -> None:
    op.drop_index(op.f("ix_payroll_item_staff_username"), table_name="payroll_item")
    op.drop_index(op.f("ix_payroll_item_staff_id"), table_name="payroll_item")
    op.drop_index(op.f("ix_payroll_item_period_id"), table_name="payroll_item")
    op.drop_table("payroll_item")

    op.drop_index(op.f("ix_payroll_period_period_start"), table_name="payroll_period")
    op.drop_table("payroll_period")

    for column in (
        "notes",
        "emergency_contact_phone",
        "emergency_contact_name",
        "address",
        "hire_date",
        "department",
        "position",
        "email",
        "phone",
        "id_number",
        "full_name",
    ):
        op.drop_column("staffuser", column)
