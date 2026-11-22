"""payroll salary profiles, approval audit and per-employee payments

Revision ID: c8f4a2d6e1b3
Revises: b3e8d5f7a1c9
Create Date: 2026-11-22

第一层深化：
- payroll_profile：员工薪资档案（薪资类型/默认金额/币种/发薪频率/收款信息/有效期）
- payroll_period：制单人、审批人、重开审计
- payroll_item：档案快照字段、逐人付款状态与付款凭证
"""
from typing import Sequence, Union
import json

from alembic import op
import sqlalchemy as sa
import sqlmodel

revision: str = "c8f4a2d6e1b3"
down_revision: Union[str, Sequence[str], None] = "c1d2e3f4a5b6"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "payroll_profile",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("staff_id", sa.Integer(), nullable=False),
        sa.Column("salary_type", sqlmodel.sql.sqltypes.AutoString(length=20), nullable=False, server_default="MONTHLY"),
        sa.Column("base_salary", sa.Float(), nullable=False, server_default="0"),
        sa.Column("currency", sqlmodel.sql.sqltypes.AutoString(length=8), nullable=False, server_default="USD"),
        sa.Column("pay_frequency", sqlmodel.sql.sqltypes.AutoString(length=20), nullable=False, server_default="MONTHLY"),
        sa.Column("payment_method", sqlmodel.sql.sqltypes.AutoString(length=40), nullable=True),
        sa.Column("bank_name", sqlmodel.sql.sqltypes.AutoString(length=120), nullable=True),
        sa.Column("bank_account", sqlmodel.sql.sqltypes.AutoString(length=80), nullable=True),
        sa.Column("account_holder", sqlmodel.sql.sqltypes.AutoString(length=120), nullable=True),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("effective_from", sqlmodel.sql.sqltypes.AutoString(length=10), nullable=True),
        sa.Column("effective_to", sqlmodel.sql.sqltypes.AutoString(length=10), nullable=True),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("updated_by", sqlmodel.sql.sqltypes.AutoString(length=120), nullable=True),
        sa.Column("created_at", sqlmodel.sql.sqltypes.AutoString(), nullable=False),
        sa.Column("updated_at", sqlmodel.sql.sqltypes.AutoString(), nullable=False),
        sa.ForeignKeyConstraint(["staff_id"], ["staffuser.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_payroll_profile_staff_id"), "payroll_profile", ["staff_id"], unique=True)

    op.add_column("payroll_period", sa.Column("created_by", sqlmodel.sql.sqltypes.AutoString(length=120), nullable=True))
    op.add_column("payroll_period", sa.Column("approved_by", sqlmodel.sql.sqltypes.AutoString(length=120), nullable=True))
    op.add_column("payroll_period", sa.Column("approved_at", sqlmodel.sql.sqltypes.AutoString(length=20), nullable=True))
    op.add_column("payroll_period", sa.Column("paid_at", sqlmodel.sql.sqltypes.AutoString(length=20), nullable=True))
    op.add_column("payroll_period", sa.Column("reopen_count", sa.Integer(), nullable=False, server_default="0"))
    op.add_column("payroll_period", sa.Column("reopen_reason", sa.Text(), nullable=True))
    op.add_column("payroll_period", sa.Column("reopened_by", sqlmodel.sql.sqltypes.AutoString(length=120), nullable=True))
    op.add_column("payroll_period", sa.Column("reopened_at", sqlmodel.sql.sqltypes.AutoString(length=20), nullable=True))

    op.add_column("payroll_item", sa.Column("salary_profile_id", sa.Integer(), nullable=True))
    op.add_column("payroll_item", sa.Column("salary_type", sqlmodel.sql.sqltypes.AutoString(length=20), nullable=False, server_default="MONTHLY"))
    op.add_column("payroll_item", sa.Column("pay_frequency", sqlmodel.sql.sqltypes.AutoString(length=20), nullable=False, server_default="MONTHLY"))
    op.add_column("payroll_item", sa.Column("profile_base_salary", sa.Float(), nullable=False, server_default="0"))
    op.add_column("payroll_item", sa.Column("snapshot_at", sqlmodel.sql.sqltypes.AutoString(length=20), nullable=True))
    op.add_column("payroll_item", sa.Column("payment_status", sqlmodel.sql.sqltypes.AutoString(length=12), nullable=False, server_default="UNPAID"))
    op.add_column("payroll_item", sa.Column("paid_amount", sa.Float(), nullable=False, server_default="0"))
    op.add_column("payroll_item", sa.Column("paid_at", sqlmodel.sql.sqltypes.AutoString(length=20), nullable=True))
    op.add_column("payroll_item", sa.Column("paid_by", sqlmodel.sql.sqltypes.AutoString(length=120), nullable=True))
    op.add_column("payroll_item", sa.Column("payment_reference", sqlmodel.sql.sqltypes.AutoString(length=120), nullable=True))
    op.create_index(op.f("ix_payroll_item_salary_profile_id"), "payroll_item", ["salary_profile_id"], unique=False)

    # 旧版 payroll:manage 是审批+付款的总括权限；拆成动作权限后一次性回填，
    # 之后管理员可以单独撤销 approve/pay，不再由 manage 隐式放行。
    bind = op.get_bind()
    rows = bind.execute(sa.text("SELECT id, permissions_json FROM staffuser")).fetchall()
    for staff_id, raw in rows:
        try:
            permissions = json.loads(raw or "[]")
        except Exception:
            continue
        if "payroll:manage" not in permissions:
            continue
        changed = False
        for action in ("payroll:approve", "payroll:pay"):
            if action not in permissions:
                permissions.append(action)
                changed = True
        if changed:
            bind.execute(
                sa.text("UPDATE staffuser SET permissions_json = :payload WHERE id = :staff_id"),
                {"payload": json.dumps(permissions), "staff_id": staff_id},
            )


def downgrade() -> None:
    # 回滚一次性权限回填：只移除本迁移添加的两个动作权限。
    bind = op.get_bind()
    rows = bind.execute(sa.text("SELECT id, permissions_json FROM staffuser")).fetchall()
    for staff_id, raw in rows:
        try:
            permissions = json.loads(raw or "[]")
        except Exception:
            continue
        if "payroll:manage" not in permissions:
            continue
        changed = False
        for action in ("payroll:approve", "payroll:pay"):
            if action in permissions:
                permissions.remove(action)
                changed = True
        if changed:
            bind.execute(
                sa.text("UPDATE staffuser SET permissions_json = :payload WHERE id = :staff_id"),
                {"payload": json.dumps(permissions), "staff_id": staff_id},
            )

    op.drop_index(op.f("ix_payroll_item_salary_profile_id"), table_name="payroll_item")
    for column in (
        "payment_reference",
        "paid_by",
        "paid_at",
        "paid_amount",
        "payment_status",
        "snapshot_at",
        "profile_base_salary",
        "pay_frequency",
        "salary_type",
        "salary_profile_id",
    ):
        op.drop_column("payroll_item", column)

    for column in (
        "reopened_at",
        "reopened_by",
        "reopen_reason",
        "reopen_count",
        "paid_at",
        "approved_at",
        "approved_by",
        "created_by",
    ):
        op.drop_column("payroll_period", column)

    op.drop_index(op.f("ix_payroll_profile_staff_id"), table_name="payroll_profile")
    op.drop_table("payroll_profile")
