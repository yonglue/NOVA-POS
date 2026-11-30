"""Payroll VE P0: versioned legal parameters, salary versions and item components.

Revision ID: d0e1f2a3b4c5
Revises: c9d0e1f2a3b4
Create Date: 2026-11-29

P0 只落数据底座，不改变旧工资单的计算口径：
- 新增 payroll_parameter（生效日/版本化法律参数）
- 新增 payroll_profile_version（薪资档案历史版本）
- 新增 payroll_item_component（工资/非工资组件）
- 扩展 employee / payroll_profile / payroll_period / payroll_item / payroll_concept /
  payroll_item_detail 的法定字段与快照字段
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
import sqlmodel

revision: str = "d0e1f2a3b4c5"
down_revision: Union[str, Sequence[str], None] = "c9d0e1f2a3b4"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # ── 员工主数据：离职/合同/IVSS 登记 ────────────────────────────
    op.add_column("employee", sa.Column("termination_date", sqlmodel.sql.sqltypes.AutoString(length=10), nullable=True))
    op.add_column("employee", sa.Column("contract_type", sqlmodel.sql.sqltypes.AutoString(length=20), nullable=True))
    op.add_column(
        "employee",
        sa.Column("ivss_registered", sa.Boolean(), nullable=False, server_default=sa.false()),
    )

    # ── 薪资档案：月薪口径、非工资组件与福利天数 ───────────────────
    op.add_column(
        "payroll_profile",
        sa.Column("salary_mode", sqlmodel.sql.sqltypes.AutoString(length=16), nullable=False, server_default="PERIOD"),
    )
    for column in (
        "monthly_base_ves",
        "monthly_base_usd",
        "cestaticket_usd",
        "foreign_bonus_usd",
    ):
        op.add_column(
            "payroll_profile",
            sa.Column(column, sa.Numeric(24, 6), nullable=False, server_default="0"),
        )
    op.add_column("payroll_profile", sa.Column("bonus_is_salarial", sa.Boolean(), nullable=False, server_default=sa.false()))
    op.add_column("payroll_profile", sa.Column("utilidades_days", sa.Integer(), nullable=False, server_default="30"))
    op.add_column("payroll_profile", sa.Column("vacation_days", sa.Integer(), nullable=False, server_default="15"))
    op.add_column("payroll_profile", sa.Column("vacation_bonus_days", sa.Integer(), nullable=False, server_default="15"))

    # ── 薪资档案历史版本 ─────────────────────────────────────────
    op.create_table(
        "payroll_profile_version",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("profile_id", sa.Integer(), nullable=True),
        sa.Column("employee_id", sa.Integer(), nullable=False),
        sa.Column("effective_from", sqlmodel.sql.sqltypes.AutoString(length=10), nullable=False),
        sa.Column("effective_to", sqlmodel.sql.sqltypes.AutoString(length=10), nullable=True),
        sa.Column("salary_mode", sqlmodel.sql.sqltypes.AutoString(length=16), nullable=False, server_default="MONTHLY"),
        sa.Column("monthly_base_ves", sa.Numeric(24, 6), nullable=False, server_default="0"),
        sa.Column("monthly_base_usd", sa.Numeric(24, 6), nullable=False, server_default="0"),
        sa.Column("cestaticket_usd", sa.Numeric(24, 6), nullable=False, server_default="0"),
        sa.Column("foreign_bonus_usd", sa.Numeric(24, 6), nullable=False, server_default="0"),
        sa.Column("bonus_is_salarial", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("utilidades_days", sa.Integer(), nullable=False, server_default="30"),
        sa.Column("vacation_days", sa.Integer(), nullable=False, server_default="15"),
        sa.Column("vacation_bonus_days", sa.Integer(), nullable=False, server_default="15"),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("created_by", sqlmodel.sql.sqltypes.AutoString(length=120), nullable=True),
        sa.Column("created_at", sqlmodel.sql.sqltypes.AutoString(), nullable=False),
        sa.ForeignKeyConstraint(["employee_id"], ["employee.id"], name="payroll_profile_version_employee_id_fkey"),
        sa.ForeignKeyConstraint(["profile_id"], ["payroll_profile.id"], name="payroll_profile_version_profile_id_fkey"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "employee_id",
            "effective_from",
            name="uq_payroll_profile_version_employee_from",
        ),
    )
    op.create_index(op.f("ix_payroll_profile_version_employee_id"), "payroll_profile_version", ["employee_id"], unique=False)
    op.create_index(op.f("ix_payroll_profile_version_profile_id"), "payroll_profile_version", ["profile_id"], unique=False)
    op.create_index(op.f("ix_payroll_profile_version_effective_from"), "payroll_profile_version", ["effective_from"], unique=False)

    # ── 版本化法律参数 ───────────────────────────────────────────
    op.create_table(
        "payroll_parameter",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("code", sqlmodel.sql.sqltypes.AutoString(length=40), nullable=False),
        sa.Column("name", sqlmodel.sql.sqltypes.AutoString(length=120), nullable=False),
        sa.Column("category", sqlmodel.sql.sqltypes.AutoString(length=24), nullable=False, server_default="LEGAL"),
        sa.Column("value", sa.Numeric(24, 6), nullable=False, server_default="0"),
        sa.Column("unit", sqlmodel.sql.sqltypes.AutoString(length=16), nullable=False, server_default="PERCENT"),
        sa.Column("currency", sqlmodel.sql.sqltypes.AutoString(length=8), nullable=False, server_default="VES"),
        sa.Column("effective_from", sqlmodel.sql.sqltypes.AutoString(length=10), nullable=False),
        sa.Column("effective_to", sqlmodel.sql.sqltypes.AutoString(length=10), nullable=True),
        sa.Column("version", sqlmodel.sql.sqltypes.AutoString(length=40), nullable=False, server_default="1"),
        sa.Column("status", sqlmodel.sql.sqltypes.AutoString(length=12), nullable=False, server_default="DRAFT"),
        sa.Column("legal_ref", sqlmodel.sql.sqltypes.AutoString(length=200), nullable=True),
        sa.Column("source_url", sqlmodel.sql.sqltypes.AutoString(length=300), nullable=True),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("created_by", sqlmodel.sql.sqltypes.AutoString(length=120), nullable=True),
        sa.Column("approved_by", sqlmodel.sql.sqltypes.AutoString(length=120), nullable=True),
        sa.Column("created_at", sqlmodel.sql.sqltypes.AutoString(), nullable=False),
        sa.Column("updated_at", sqlmodel.sql.sqltypes.AutoString(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "code",
            "effective_from",
            "version",
            name="uq_payroll_parameter_code_from_version",
        ),
    )
    op.create_index(op.f("ix_payroll_parameter_code"), "payroll_parameter", ["code"], unique=False)
    op.create_index(op.f("ix_payroll_parameter_effective_from"), "payroll_parameter", ["effective_from"], unique=False)

    # ── 工资期：类型、汇率、最低工资与规则快照 ─────────────────────
    op.add_column(
        "payroll_period",
        sa.Column("period_type", sqlmodel.sql.sqltypes.AutoString(length=16), nullable=False, server_default="REGULAR"),
    )
    for column in ("bcv_rate", "internal_rate", "minimum_wage_ves"):
        op.add_column(
            "payroll_period",
            sa.Column(column, sa.Numeric(24, 6), nullable=False, server_default="0"),
        )
    op.add_column("payroll_period", sa.Column("rule_snapshot_json", sa.Text(), nullable=True))

    # ── 工资单行：法定基数、周数、双币净额、成本 ───────────────────
    for column in (
        "normal_base_ves",
        "integral_base_ves",
        "net_ves",
        "net_usd",
        "employer_cost_ves",
        "internal_cost_ves",
    ):
        op.add_column(
            "payroll_item",
            sa.Column(column, sa.Numeric(24, 6), nullable=False, server_default="0"),
        )
    op.add_column("payroll_item", sa.Column("ivss_weeks", sa.Integer(), nullable=False, server_default="0"))
    op.add_column("payroll_item", sa.Column("calculation_snapshot_json", sa.Text(), nullable=True))

    # ── 概念：法定基数/周期/最低工资倍数/法律依据 ─────────────────
    op.add_column(
        "payroll_concept",
        sa.Column("calc_base", sqlmodel.sql.sqltypes.AutoString(length=24), nullable=False, server_default="GROSS"),
    )
    op.add_column(
        "payroll_concept",
        sa.Column("periodicity", sqlmodel.sql.sqltypes.AutoString(length=16), nullable=False, server_default="PER_PAYROLL"),
    )
    op.add_column(
        "payroll_concept",
        sa.Column("cap_min_wages", sa.Numeric(18, 4), nullable=False, server_default="0"),
    )
    op.add_column("payroll_concept", sa.Column("currency", sqlmodel.sql.sqltypes.AutoString(length=8), nullable=True))
    op.add_column("payroll_concept", sa.Column("legal_ref", sqlmodel.sql.sqltypes.AutoString(length=200), nullable=True))

    # ── 概念明细：规则版本、基数、周数与双币金额 ──────────────────
    op.add_column(
        "payroll_item_detail",
        sa.Column("calc_base", sqlmodel.sql.sqltypes.AutoString(length=24), nullable=False, server_default="GROSS"),
    )
    op.add_column("payroll_item_detail", sa.Column("rule_version", sqlmodel.sql.sqltypes.AutoString(length=80), nullable=True))
    op.add_column("payroll_item_detail", sa.Column("legal_ref", sqlmodel.sql.sqltypes.AutoString(length=200), nullable=True))
    op.add_column("payroll_item_detail", sa.Column("weeks", sa.Integer(), nullable=False, server_default="0"))
    op.add_column(
        "payroll_item_detail",
        sa.Column("base_normal_ves", sa.Numeric(24, 6), nullable=False, server_default="0"),
    )
    op.add_column(
        "payroll_item_detail",
        sa.Column("base_integral_ves", sa.Numeric(24, 6), nullable=False, server_default="0"),
    )
    op.add_column(
        "payroll_item_detail",
        sa.Column("amount_ves", sa.Numeric(24, 6), nullable=False, server_default="0"),
    )
    op.add_column(
        "payroll_item_detail",
        sa.Column("amount_usd", sa.Numeric(24, 6), nullable=False, server_default="0"),
    )

    # ── 工资组件：工资/非工资在源头分开 ───────────────────────────
    op.create_table(
        "payroll_item_component",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("item_id", sa.Integer(), nullable=False),
        sa.Column("code", sqlmodel.sql.sqltypes.AutoString(length=40), nullable=False),
        sa.Column("name", sqlmodel.sql.sqltypes.AutoString(length=120), nullable=False),
        sa.Column("kind", sqlmodel.sql.sqltypes.AutoString(length=24), nullable=False, server_default="EARNING"),
        sa.Column("amount_original", sa.Numeric(24, 6), nullable=False, server_default="0"),
        sa.Column("currency", sqlmodel.sql.sqltypes.AutoString(length=8), nullable=False, server_default="VES"),
        sa.Column("bcv_rate", sa.Numeric(24, 6), nullable=False, server_default="0"),
        sa.Column("amount_ves", sa.Numeric(24, 6), nullable=False, server_default="0"),
        sa.Column("amount_usd", sa.Numeric(24, 6), nullable=False, server_default="0"),
        sa.Column("is_salary", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("affects_normal", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("affects_integral", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("affects_ivss", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("affects_rpe", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("affects_faov", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("affects_inces", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("affects_prestaciones", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("affects_pension", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("legal_ref", sqlmodel.sql.sqltypes.AutoString(length=200), nullable=True),
        sa.Column("source", sqlmodel.sql.sqltypes.AutoString(length=120), nullable=True),
        sa.Column("created_at", sqlmodel.sql.sqltypes.AutoString(), nullable=False),
        sa.ForeignKeyConstraint(["item_id"], ["payroll_item.id"], name="payroll_item_component_item_id_fkey"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("item_id", "code", "kind", name="uq_payroll_item_component_item_code_kind"),
    )
    op.create_index(op.f("ix_payroll_item_component_item_id"), "payroll_item_component", ["item_id"], unique=False)


def downgrade() -> None:
    op.drop_index(op.f("ix_payroll_item_component_item_id"), table_name="payroll_item_component")
    op.drop_table("payroll_item_component")

    for column in (
        "amount_usd",
        "amount_ves",
        "base_integral_ves",
        "base_normal_ves",
        "weeks",
        "legal_ref",
        "rule_version",
        "calc_base",
    ):
        op.drop_column("payroll_item_detail", column)

    for column in ("legal_ref", "currency", "cap_min_wages", "periodicity", "calc_base"):
        op.drop_column("payroll_concept", column)

    for column in ("calculation_snapshot_json", "ivss_weeks", "internal_cost_ves", "employer_cost_ves", "net_usd", "net_ves", "integral_base_ves", "normal_base_ves"):
        op.drop_column("payroll_item", column)

    for column in ("rule_snapshot_json", "minimum_wage_ves", "internal_rate", "bcv_rate", "period_type"):
        op.drop_column("payroll_period", column)

    op.drop_index(op.f("ix_payroll_parameter_effective_from"), table_name="payroll_parameter")
    op.drop_index(op.f("ix_payroll_parameter_code"), table_name="payroll_parameter")
    op.drop_table("payroll_parameter")

    op.drop_index(op.f("ix_payroll_profile_version_effective_from"), table_name="payroll_profile_version")
    op.drop_index(op.f("ix_payroll_profile_version_profile_id"), table_name="payroll_profile_version")
    op.drop_index(op.f("ix_payroll_profile_version_employee_id"), table_name="payroll_profile_version")
    op.drop_table("payroll_profile_version")

    for column in ("vacation_bonus_days", "vacation_days", "utilidades_days", "bonus_is_salarial"):
        op.drop_column("payroll_profile", column)
    for column in ("foreign_bonus_usd", "cestaticket_usd", "monthly_base_usd", "monthly_base_ves", "salary_mode"):
        op.drop_column("payroll_profile", column)

    for column in ("ivss_registered", "contract_type", "termination_date"):
        op.drop_column("employee", column)
