"""payroll finance closure: concepts, cost accrual and payment ledger

Revision ID: d9a5b3e7f2c4
Revises: c8f4a2d6e1b3
Create Date: 2026-11-22

第二层深化：
- payroll_concept：员工法定扣款 / 雇主成本的可配置概念
- payroll_item_detail：每个员工的概念计算快照
- payroll_cost：审批时按权责发生制过账，重开时冲销
- payroll_payment：实际付款流水，现金付款进入现金箱，银行付款走银行渠道
- payroll_item：手工扣款、应发、雇主成本、总成本
- payroll_period：本期概念快照与成本状态
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
import sqlmodel

revision: str = "d9a5b3e7f2c4"
down_revision: Union[str, Sequence[str], None] = "c8f4a2d6e1b3"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "payroll_period",
        sa.Column("concept_snapshot_json", sa.Text(), nullable=True),
    )
    op.add_column(
        "payroll_period",
        sa.Column(
            "cost_status",
            sqlmodel.sql.sqltypes.AutoString(length=12),
            nullable=False,
            server_default="NONE",
        ),
    )
    op.add_column(
        "payroll_period",
        sa.Column("cost_total_usd", sa.Float(), nullable=False, server_default="0"),
    )
    op.add_column(
        "payroll_period",
        sa.Column("cost_total_ves", sa.Float(), nullable=False, server_default="0"),
    )
    op.add_column(
        "payroll_period",
        sa.Column("cost_posted_at", sqlmodel.sql.sqltypes.AutoString(length=20), nullable=True),
    )
    op.add_column(
        "payroll_period",
        sa.Column("cost_posted_by", sqlmodel.sql.sqltypes.AutoString(length=120), nullable=True),
    )

    op.add_column(
        "payroll_item",
        sa.Column("manual_deductions", sa.Float(), nullable=False, server_default="0"),
    )
    op.add_column(
        "payroll_item",
        sa.Column("gross_salary", sa.Float(), nullable=False, server_default="0"),
    )
    op.add_column(
        "payroll_item",
        sa.Column("employer_contributions", sa.Float(), nullable=False, server_default="0"),
    )
    op.add_column(
        "payroll_item",
        sa.Column("total_cost", sa.Float(), nullable=False, server_default="0"),
    )

    op.create_table(
        "payroll_concept",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("code", sqlmodel.sql.sqltypes.AutoString(length=40), nullable=False),
        sa.Column("name", sqlmodel.sql.sqltypes.AutoString(length=120), nullable=False),
        sa.Column(
            "kind",
            sqlmodel.sql.sqltypes.AutoString(length=24),
            nullable=False,
            server_default="EMPLOYEE_DEDUCTION",
        ),
        sa.Column(
            "calculation",
            sqlmodel.sql.sqltypes.AutoString(length=12),
            nullable=False,
            server_default="PERCENT",
        ),
        sa.Column(
            "base_type",
            sqlmodel.sql.sqltypes.AutoString(length=20),
            nullable=False,
            server_default="GROSS",
        ),
        sa.Column("value", sa.Float(), nullable=False, server_default="0"),
        sa.Column("cap_amount", sa.Float(), nullable=False, server_default="0"),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("effective_from", sqlmodel.sql.sqltypes.AutoString(length=10), nullable=True),
        sa.Column("effective_to", sqlmodel.sql.sqltypes.AutoString(length=10), nullable=True),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("updated_by", sqlmodel.sql.sqltypes.AutoString(length=120), nullable=True),
        sa.Column("created_at", sqlmodel.sql.sqltypes.AutoString(), nullable=False),
        sa.Column("updated_at", sqlmodel.sql.sqltypes.AutoString(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_payroll_concept_code"), "payroll_concept", ["code"], unique=True)

    op.create_table(
        "payroll_item_detail",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("item_id", sa.Integer(), nullable=False),
        sa.Column("concept_id", sa.Integer(), nullable=True),
        sa.Column("concept_code", sqlmodel.sql.sqltypes.AutoString(length=40), nullable=False),
        sa.Column("concept_name", sqlmodel.sql.sqltypes.AutoString(length=120), nullable=False),
        sa.Column("kind", sqlmodel.sql.sqltypes.AutoString(length=24), nullable=False),
        sa.Column(
            "calculation",
            sqlmodel.sql.sqltypes.AutoString(length=12),
            nullable=False,
            server_default="PERCENT",
        ),
        sa.Column(
            "base_type",
            sqlmodel.sql.sqltypes.AutoString(length=20),
            nullable=False,
            server_default="GROSS",
        ),
        sa.Column("rate", sa.Float(), nullable=False, server_default="0"),
        sa.Column("base_amount", sa.Float(), nullable=False, server_default="0"),
        sa.Column("amount", sa.Float(), nullable=False, server_default="0"),
        sa.Column("currency", sqlmodel.sql.sqltypes.AutoString(length=8), nullable=False, server_default="USD"),
        sa.Column("created_at", sqlmodel.sql.sqltypes.AutoString(), nullable=False),
        sa.ForeignKeyConstraint(["item_id"], ["payroll_item.id"]),
        sa.ForeignKeyConstraint(["concept_id"], ["payroll_concept.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_payroll_item_detail_item_id"), "payroll_item_detail", ["item_id"], unique=False)
    op.create_index(op.f("ix_payroll_item_detail_concept_id"), "payroll_item_detail", ["concept_id"], unique=False)

    op.create_table(
        "payroll_cost",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("period_id", sa.Integer(), nullable=False),
        sa.Column("version", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("status", sqlmodel.sql.sqltypes.AutoString(length=12), nullable=False, server_default="POSTED"),
        sa.Column("gross_salary_usd", sa.Float(), nullable=False, server_default="0"),
        sa.Column("bonus_usd", sa.Float(), nullable=False, server_default="0"),
        sa.Column("employee_deductions_usd", sa.Float(), nullable=False, server_default="0"),
        sa.Column("employer_contributions_usd", sa.Float(), nullable=False, server_default="0"),
        sa.Column("net_payable_usd", sa.Float(), nullable=False, server_default="0"),
        sa.Column("total_cost_usd", sa.Float(), nullable=False, server_default="0"),
        sa.Column("total_cost_ves", sa.Float(), nullable=False, server_default="0"),
        sa.Column("bcv_rate", sa.Float(), nullable=False, server_default="0"),
        sa.Column("posted_at", sqlmodel.sql.sqltypes.AutoString(), nullable=False),
        sa.Column("posted_by", sqlmodel.sql.sqltypes.AutoString(length=120), nullable=True),
        sa.Column("reversed_at", sqlmodel.sql.sqltypes.AutoString(length=20), nullable=True),
        sa.Column("reversed_by", sqlmodel.sql.sqltypes.AutoString(length=120), nullable=True),
        sa.Column("reversal_reason", sa.Text(), nullable=True),
        sa.ForeignKeyConstraint(["period_id"], ["payroll_period.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_payroll_cost_period_id"), "payroll_cost", ["period_id"], unique=False)

    op.create_table(
        "payroll_payment",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("period_id", sa.Integer(), nullable=False),
        sa.Column("item_id", sa.Integer(), nullable=False),
        sa.Column("staff_id", sa.Integer(), nullable=True),
        sa.Column("staff_username", sqlmodel.sql.sqltypes.AutoString(length=120), nullable=False),
        sa.Column("amount", sa.Float(), nullable=False, server_default="0"),
        sa.Column("currency", sqlmodel.sql.sqltypes.AutoString(length=8), nullable=False, server_default="USD"),
        sa.Column("amount_usd", sa.Float(), nullable=False, server_default="0"),
        sa.Column("bcv_rate", sa.Float(), nullable=False, server_default="0"),
        sa.Column("payment_method", sqlmodel.sql.sqltypes.AutoString(length=40), nullable=False),
        sa.Column("reference", sqlmodel.sql.sqltypes.AutoString(length=120), nullable=True),
        sa.Column("shift_id", sa.Integer(), nullable=True),
        sa.Column("affects_cash", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("status", sqlmodel.sql.sqltypes.AutoString(length=12), nullable=False, server_default="ACTIVE"),
        sa.Column("paid_at", sqlmodel.sql.sqltypes.AutoString(), nullable=False),
        sa.Column("paid_by", sqlmodel.sql.sqltypes.AutoString(length=120), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(["period_id"], ["payroll_period.id"]),
        sa.ForeignKeyConstraint(["item_id"], ["payroll_item.id"]),
        sa.ForeignKeyConstraint(["shift_id"], ["cashregistersession.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_payroll_payment_period_id"), "payroll_payment", ["period_id"], unique=False)
    op.create_index(op.f("ix_payroll_payment_item_id"), "payroll_payment", ["item_id"], unique=False)
    op.create_index(op.f("ix_payroll_payment_staff_id"), "payroll_payment", ["staff_id"], unique=False)
    op.create_index(op.f("ix_payroll_payment_shift_id"), "payroll_payment", ["shift_id"], unique=False)


def downgrade() -> None:
    op.drop_index(op.f("ix_payroll_payment_shift_id"), table_name="payroll_payment")
    op.drop_index(op.f("ix_payroll_payment_staff_id"), table_name="payroll_payment")
    op.drop_index(op.f("ix_payroll_payment_item_id"), table_name="payroll_payment")
    op.drop_index(op.f("ix_payroll_payment_period_id"), table_name="payroll_payment")
    op.drop_table("payroll_payment")

    op.drop_index(op.f("ix_payroll_cost_period_id"), table_name="payroll_cost")
    op.drop_table("payroll_cost")

    op.drop_index(op.f("ix_payroll_item_detail_concept_id"), table_name="payroll_item_detail")
    op.drop_index(op.f("ix_payroll_item_detail_item_id"), table_name="payroll_item_detail")
    op.drop_table("payroll_item_detail")

    op.drop_index(op.f("ix_payroll_concept_code"), table_name="payroll_concept")
    op.drop_table("payroll_concept")

    for column in ("total_cost", "employer_contributions", "gross_salary", "manual_deductions"):
        op.drop_column("payroll_item", column)

    for column in (
        "cost_posted_by",
        "cost_posted_at",
        "cost_total_ves",
        "cost_total_usd",
        "cost_status",
        "concept_snapshot_json",
    ):
        op.drop_column("payroll_period", column)
