"""employee master data and payroll linkage

Revision ID: f4c5d6e7a8b9
Revises: e2b3c4d5f6a7
Create Date: 2026-11-22

将工资从“登录账号”解耦到独立 HR 员工主数据：
- 新建 employee，回填所有 StaffUser（user_id 保留可选登录关联）
- payroll_profile / payroll_item / payroll_payment 增加 employee_id
- 旧 staff_id 字段保留，作为历史兼容指针
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
import sqlmodel

revision: str = "f4c5d6e7a8b9"
down_revision: Union[str, Sequence[str], None] = "e2b3c4d5f6a7"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

STAFF_FIELDS = (
    "full_name",
    "id_number",
    "phone",
    "email",
    "position",
    "department",
    "hire_date",
    "address",
    "emergency_contact_name",
    "emergency_contact_phone",
    "notes",
)


def _code(number: int) -> str:
    return f"EMP-{number:04d}"


def upgrade() -> None:
    op.create_table(
        "employee",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("employee_code", sqlmodel.sql.sqltypes.AutoString(length=40), nullable=False),
        sa.Column("full_name", sqlmodel.sql.sqltypes.AutoString(length=120), nullable=False),
        sa.Column("id_number", sqlmodel.sql.sqltypes.AutoString(length=40), nullable=True),
        sa.Column("phone", sqlmodel.sql.sqltypes.AutoString(length=40), nullable=True),
        sa.Column("email", sqlmodel.sql.sqltypes.AutoString(length=120), nullable=True),
        sa.Column("position", sqlmodel.sql.sqltypes.AutoString(length=80), nullable=True),
        sa.Column("department", sqlmodel.sql.sqltypes.AutoString(length=80), nullable=True),
        sa.Column("hire_date", sqlmodel.sql.sqltypes.AutoString(length=10), nullable=True),
        sa.Column("address", sa.Text(), nullable=True),
        sa.Column("emergency_contact_name", sqlmodel.sql.sqltypes.AutoString(length=120), nullable=True),
        sa.Column("emergency_contact_phone", sqlmodel.sql.sqltypes.AutoString(length=40), nullable=True),
        sa.Column(
            "status",
            sqlmodel.sql.sqltypes.AutoString(length=16),
            nullable=False,
            server_default="ACTIVE",
        ),
        sa.Column("user_id", sa.Integer(), nullable=True),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("created_at", sqlmodel.sql.sqltypes.AutoString(), nullable=False),
        sa.Column("updated_at", sqlmodel.sql.sqltypes.AutoString(), nullable=False),
        sa.Column("created_by", sqlmodel.sql.sqltypes.AutoString(length=120), nullable=True),
        sa.Column("updated_by", sqlmodel.sql.sqltypes.AutoString(length=120), nullable=True),
        sa.ForeignKeyConstraint(["user_id"], ["staffuser.id"], name="employee_user_id_fkey"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_employee_employee_code"), "employee", ["employee_code"], unique=True)
    op.create_index(op.f("ix_employee_user_id"), "employee", ["user_id"], unique=True)
    op.create_index(op.f("ix_employee_id_number"), "employee", ["id_number"], unique=False)

    bind = op.get_bind()
    staff_rows = bind.execute(
        sa.text(
            "SELECT id, username, full_name, id_number, phone, email, position, department, "
            "hire_date, address, emergency_contact_name, emergency_contact_phone, notes, created_at "
            "FROM staffuser ORDER BY id"
        )
    ).fetchall()
    for number, row in enumerate(staff_rows, start=1):
        values = dict(zip(
            (
                "id", "username", "full_name", "id_number", "phone", "email", "position",
                "department", "hire_date", "address", "emergency_contact_name",
                "emergency_contact_phone", "notes", "created_at",
            ),
            row,
        ))
        bind.execute(
            sa.text(
                "INSERT INTO employee (employee_code, full_name, id_number, phone, email, position, "
                "department, hire_date, address, emergency_contact_name, emergency_contact_phone, "
                "status, user_id, notes, created_at, updated_at, created_by, updated_by) "
                "VALUES (:code, :full_name, :id_number, :phone, :email, :position, :department, "
                ":hire_date, :address, :emergency_contact_name, :emergency_contact_phone, 'ACTIVE', "
                ":user_id, :notes, :created_at, :created_at, 'migration', 'migration')"
            ),
            {
                "code": _code(number),
                "full_name": values["full_name"] or values["username"],
                "id_number": values["id_number"],
                "phone": values["phone"],
                "email": values["email"],
                "position": values["position"],
                "department": values["department"],
                "hire_date": values["hire_date"],
                "address": values["address"],
                "emergency_contact_name": values["emergency_contact_name"],
                "emergency_contact_phone": values["emergency_contact_phone"],
                "user_id": values["id"],
                "notes": values["notes"],
                "created_at": values["created_at"] or "2026-11-22 00:00",
            },
        )

    # 档案：员工为主键，旧 staff_id 改为可空以支持无登录账号的员工。
    with op.batch_alter_table("payroll_profile", recreate="auto") as batch:
        batch.add_column(sa.Column("employee_id", sa.Integer(), nullable=True))
        batch.alter_column("staff_id", existing_type=sa.Integer(), nullable=True)
        batch.create_foreign_key(
            "payroll_profile_employee_id_fkey", "employee", ["employee_id"], ["id"]
        )
        batch.create_index(
            op.f("ix_payroll_profile_employee_id"), ["employee_id"], unique=True
        )

    with op.batch_alter_table("payroll_item", recreate="auto") as batch:
        batch.add_column(sa.Column("employee_id", sa.Integer(), nullable=True))
        batch.add_column(sa.Column("employee_code", sqlmodel.sql.sqltypes.AutoString(length=40), nullable=True))
        batch.add_column(sa.Column("employee_name", sqlmodel.sql.sqltypes.AutoString(length=120), nullable=True))
        batch.create_foreign_key(
            "payroll_item_employee_id_fkey", "employee", ["employee_id"], ["id"]
        )
        batch.create_index(op.f("ix_payroll_item_employee_id"), ["employee_id"], unique=False)
        batch.create_index(op.f("ix_payroll_item_employee_code"), ["employee_code"], unique=False)

    with op.batch_alter_table("payroll_payment", recreate="auto") as batch:
        batch.add_column(sa.Column("employee_id", sa.Integer(), nullable=True))
        batch.create_foreign_key(
            "payroll_payment_employee_id_fkey", "employee", ["employee_id"], ["id"]
        )
        batch.create_index(op.f("ix_payroll_payment_employee_id"), ["employee_id"], unique=False)

    # 回填：档案按 staff_id；明细优先按 salary_profile_id，其次按 staff_id；付款按 item_id。
    bind.execute(
        sa.text(
            "UPDATE payroll_profile SET employee_id = "
            "(SELECT employee.id FROM employee WHERE employee.user_id = payroll_profile.staff_id) "
            "WHERE staff_id IS NOT NULL"
        )
    )
    bind.execute(
        sa.text(
            "UPDATE payroll_item SET employee_id = COALESCE("
            "(SELECT payroll_profile.employee_id FROM payroll_profile "
            " WHERE payroll_profile.id = payroll_item.salary_profile_id), "
            "(SELECT employee.id FROM employee WHERE employee.user_id = payroll_item.staff_id)) "
            "WHERE employee_id IS NULL"
        )
    )
    bind.execute(
        sa.text(
            "UPDATE payroll_item SET "
            "employee_code = (SELECT employee.employee_code FROM employee WHERE employee.id = payroll_item.employee_id), "
            "employee_name = COALESCE((SELECT employee.full_name FROM employee WHERE employee.id = payroll_item.employee_id), staff_full_name) "
            "WHERE employee_id IS NOT NULL"
        )
    )
    bind.execute(
        sa.text(
            "UPDATE payroll_payment SET employee_id = "
            "(SELECT payroll_item.employee_id FROM payroll_item WHERE payroll_item.id = payroll_payment.item_id) "
            "WHERE employee_id IS NULL"
        )
    )

    if bind.dialect.name != "sqlite":
        op.alter_column("employee", "status", server_default=None)


def downgrade() -> None:
    with op.batch_alter_table("payroll_payment", recreate="auto") as batch:
        batch.drop_index(op.f("ix_payroll_payment_employee_id"))
        batch.drop_constraint("payroll_payment_employee_id_fkey", type_="foreignkey")
        batch.drop_column("employee_id")

    with op.batch_alter_table("payroll_item", recreate="auto") as batch:
        batch.drop_index(op.f("ix_payroll_item_employee_code"))
        batch.drop_index(op.f("ix_payroll_item_employee_id"))
        batch.drop_constraint("payroll_item_employee_id_fkey", type_="foreignkey")
        batch.drop_column("employee_name")
        batch.drop_column("employee_code")
        batch.drop_column("employee_id")

    # 没有登录账号的新档案无法回退为 staff_id 非空，直接清理。
    op.execute("DELETE FROM payroll_profile WHERE staff_id IS NULL")
    with op.batch_alter_table("payroll_profile", recreate="auto") as batch:
        batch.drop_index(op.f("ix_payroll_profile_employee_id"))
        batch.drop_constraint("payroll_profile_employee_id_fkey", type_="foreignkey")
        batch.drop_column("employee_id")
        batch.alter_column("staff_id", existing_type=sa.Integer(), nullable=False)

    op.drop_index(op.f("ix_employee_id_number"), table_name="employee")
    op.drop_index(op.f("ix_employee_user_id"), table_name="employee")
    op.drop_index(op.f("ix_employee_employee_code"), table_name="employee")
    op.drop_table("employee")
