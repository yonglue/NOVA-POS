"""员工主数据辅助：工号生成、账号关联与旧 StaffUser 回填。"""
from __future__ import annotations

from sqlmodel import Session, select

from app.models import Employee, StaffUser

EMPLOYEE_STATUSES = {"ACTIVE", "INACTIVE", "ON_LEAVE", "TERMINATED"}


def next_employee_code(session: Session, prefix: str = "EMP") -> str:
    """生成下一个 EMP-0001 形式的工号；不做并发预留，唯一约束兜底。"""
    codes = session.exec(
        select(Employee.employee_code).where(Employee.employee_code.like(f"{prefix}-%"))
    ).all()
    max_number = 0
    for code in codes:
        suffix = (code or "").split("-", 1)[-1]
        if suffix.isdigit():
            max_number = max(max_number, int(suffix))
    return f"{prefix}-{max_number + 1:04d}"


def ensure_employee_for_user(session: Session, staff: StaffUser) -> Employee:
    """确保登录账号有对应员工档案；用于旧数据与新建账号的兼容回填。"""
    existing = session.exec(
        select(Employee).where(Employee.user_id == staff.id)
    ).first()
    if existing:
        return existing

    employee = Employee(
        employee_code=next_employee_code(session),
        full_name=(staff.full_name or staff.username),
        id_number=staff.id_number,
        phone=staff.phone,
        email=staff.email,
        position=staff.position,
        department=staff.department,
        hire_date=staff.hire_date,
        address=staff.address,
        emergency_contact_name=staff.emergency_contact_name,
        emergency_contact_phone=staff.emergency_contact_phone,
        status="ACTIVE",
        user_id=staff.id,
        notes=staff.notes,
        created_by="system",
        updated_by="system",
    )
    session.add(employee)
    session.flush()
    return employee


def employee_display_name(employee: Employee | None, fallback: str = "-") -> str:
    if not employee:
        return fallback
    return employee.full_name or employee.employee_code or fallback
