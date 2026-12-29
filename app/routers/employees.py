"""员工主数据 API：独立于登录账号，供 Nómina 档案与建期使用。"""
from __future__ import annotations

import re
from datetime import date, datetime
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel
from sqlmodel import Session, select

from app.database import get_session
from app.deps import Actor, RequirePermission
from app.models import Employee, PayrollItem, PayrollPayment, PayrollProfile, StaffUser
from app.services.audit import audit_detail, log_action
from app.services.employees import EMPLOYEE_STATUSES, next_employee_code
from app.utils.timezone import VENEZUELA_TZ

router = APIRouter(tags=["员工 Empleados"])

CODE_RE = re.compile(r"^[A-Z0-9_-]{2,40}$")
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


class EmployeePayload(BaseModel):
    employee_code: Optional[str] = None
    full_name: str
    id_number: Optional[str] = None
    phone: Optional[str] = None
    email: Optional[str] = None
    position: Optional[str] = None
    department: Optional[str] = None
    hire_date: Optional[str] = None
    termination_date: Optional[str] = None
    contract_type: Optional[str] = None
    ivss_registered: Optional[bool] = None
    address: Optional[str] = None
    emergency_contact_name: Optional[str] = None
    emergency_contact_phone: Optional[str] = None
    status: str = "ACTIVE"
    user_id: Optional[int] = None
    notes: Optional[str] = None


def _now() -> str:
    return datetime.now(VENEZUELA_TZ).strftime("%Y-%m-%d %H:%M")


def _text(value: Optional[str], max_length: int, field: str) -> Optional[str]:
    value = (value or "").strip()
    if not value:
        return None
    if len(value) > max_length:
        raise HTTPException(status_code=400, detail=f"{field} demasiado largo (máx. {max_length})")
    return value


def _validate_status(value: str) -> str:
    status = (value or "ACTIVE").strip().upper()
    if status not in EMPLOYEE_STATUSES:
        raise HTTPException(status_code=400, detail="Estado de empleado inválido")
    return status


def _payload_values(payload: EmployeePayload) -> dict:
    code = (payload.employee_code or "").strip().upper()
    if code and not CODE_RE.match(code):
        raise HTTPException(
            status_code=400,
            detail="Código de empleado inválido: use 2-40 caracteres A-Z, 0-9, guion o guion bajo",
        )
    full_name = _text(payload.full_name, 120, "Nombre")
    if not full_name:
        raise HTTPException(status_code=400, detail="Indique el nombre del empleado")
    hire_date = _text(payload.hire_date, 10, "Fecha de ingreso")
    if hire_date:
        if not DATE_RE.match(hire_date):
            raise HTTPException(status_code=400, detail="Formato de fecha de ingreso inválido (YYYY-MM-DD)")
        try:
            date.fromisoformat(hire_date)
        except ValueError:
            raise HTTPException(status_code=400, detail="Fecha de ingreso inválida")
    termination_date = _text(payload.termination_date, 10, "Fecha de egreso")
    if termination_date:
        if not DATE_RE.match(termination_date):
            raise HTTPException(status_code=400, detail="Formato de fecha de egreso inválido (YYYY-MM-DD)")
        try:
            date.fromisoformat(termination_date)
        except ValueError:
            raise HTTPException(status_code=400, detail="Fecha de egreso inválida")
    if hire_date and termination_date and termination_date < hire_date:
        raise HTTPException(status_code=400, detail="La fecha de egreso no puede ser anterior al ingreso")
    contract_type = (payload.contract_type or "").strip().upper() or None
    if contract_type and contract_type not in {"INDEFINITE", "FIXED", "OTHER"}:
        raise HTTPException(status_code=400, detail="Tipo de contrato inválido")
    return {
        "employee_code": code or None,
        "full_name": full_name,
        "id_number": _text(payload.id_number, 40, "Cédula/RIF"),
        "phone": _text(payload.phone, 40, "Teléfono"),
        "email": _text(payload.email, 120, "Correo"),
        "position": _text(payload.position, 80, "Cargo"),
        "department": _text(payload.department, 80, "Departamento"),
        "hire_date": hire_date,
        "termination_date": termination_date,
        "contract_type": contract_type,
        "ivss_registered": (bool(payload.ivss_registered) if payload.ivss_registered is not None else None),
        "address": _text(payload.address, 2000, "Dirección"),
        "emergency_contact_name": _text(payload.emergency_contact_name, 120, "Contacto de emergencia"),
        "emergency_contact_phone": _text(payload.emergency_contact_phone, 40, "Teléfono de emergencia"),
        "status": _validate_status(payload.status),
        "user_id": payload.user_id,
        "notes": _text(payload.notes, 2000, "Notas"),
    }


def _validate_user_link(session: Session, user_id: Optional[int], employee_id: Optional[int] = None) -> None:
    if user_id is None:
        return
    staff = session.get(StaffUser, user_id)
    if not staff:
        raise HTTPException(status_code=400, detail="El usuario indicado no existe")
    linked = session.exec(select(Employee).where(Employee.user_id == user_id)).first()
    if linked and linked.id != employee_id:
        raise HTTPException(status_code=400, detail="Ese usuario ya está vinculado a otro empleado")


STAFF_PROFILE_SYNC = (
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


def _sync_staff_profile(session: Session, employee: Employee) -> None:
    """员工主数据是 HR 真源；同步到旧 Users 页字段，避免两处显示不一致。"""
    if not employee.user_id:
        return
    staff = session.get(StaffUser, employee.user_id)
    if not staff:
        return
    for field in STAFF_PROFILE_SYNC:
        setattr(staff, field, getattr(employee, field, None))
    session.add(staff)


def _adopt_staff_profile(values: dict, staff: Optional[StaffUser]) -> None:
    """首次关联已有账号时，空着的 HR 字段从账号资料继承，避免把旧档案清空。"""
    if not staff:
        return
    for field in STAFF_PROFILE_SYNC:
        if not values.get(field):
            values[field] = getattr(staff, field, None)


def _serialize(employee: Employee, staff: Optional[StaffUser]) -> dict:
    return {
        "id": employee.id,
        "employee_code": employee.employee_code,
        "full_name": employee.full_name,
        "id_number": employee.id_number,
        "phone": employee.phone,
        "email": employee.email,
        "position": employee.position,
        "department": employee.department,
        "hire_date": employee.hire_date,
        "termination_date": employee.termination_date,
        "contract_type": employee.contract_type,
        "ivss_registered": bool(employee.ivss_registered),
        "address": employee.address,
        "emergency_contact_name": employee.emergency_contact_name,
        "emergency_contact_phone": employee.emergency_contact_phone,
        "status": employee.status,
        "user_id": employee.user_id,
        "linked_username": staff.username if staff else None,
        "notes": employee.notes,
        "created_at": employee.created_at,
        "updated_at": employee.updated_at,
        "created_by": employee.created_by,
        "updated_by": employee.updated_by,
    }


def _staff_for(session: Session, employee: Employee) -> Optional[StaffUser]:
    return session.get(StaffUser, employee.user_id) if employee.user_id else None


@router.get("/api/employees")
def list_employees(
    include_inactive: bool = Query(default=True),
    session: Session = Depends(get_session),
    actor: Actor = Depends(RequirePermission("payroll:view")),
):
    employees = session.exec(select(Employee).order_by(Employee.status, Employee.employee_code)).all()
    if not include_inactive:
        employees = [employee for employee in employees if employee.status == "ACTIVE"]
    return [_serialize(employee, _staff_for(session, employee)) for employee in employees]


@router.post("/api/employees")
def create_employee(
    payload: EmployeePayload,
    session: Session = Depends(get_session),
    actor: Actor = Depends(RequirePermission("payroll:manage")),
):
    values = _payload_values(payload)
    if values.get("ivss_registered") is None:
        values["ivss_registered"] = False
    code = values.pop("employee_code") or next_employee_code(session)
    duplicate = session.exec(select(Employee.id).where(Employee.employee_code == code)).first()
    if duplicate:
        raise HTTPException(status_code=400, detail="Ya existe un empleado con este código")
    _validate_user_link(session, values["user_id"])
    _adopt_staff_profile(
        values,
        session.get(StaffUser, values["user_id"]) if values["user_id"] else None,
    )

    employee = Employee(
        **values,
        employee_code=code,
        created_by=actor.username,
        updated_by=actor.username,
    )
    session.add(employee)
    _sync_staff_profile(session, employee)
    log_action(
        session=session,
        username=actor.username,
        role=getattr(actor, "role", "user"),
        action="CREATE_EMPLOYEE",
        details=audit_detail(
            '{employee_code} · {full_name} · {status}',
            employee_code=employee.employee_code,
            full_name=employee.full_name,
            status=employee.status,
        ),
    )
    session.commit()
    session.refresh(employee)
    return _serialize(employee, _staff_for(session, employee))


@router.put("/api/employees/{employee_id}")
def update_employee(
    employee_id: int,
    payload: EmployeePayload,
    session: Session = Depends(get_session),
    actor: Actor = Depends(RequirePermission("payroll:manage")),
):
    employee = session.get(Employee, employee_id)
    if not employee:
        raise HTTPException(status_code=404, detail="Empleado no encontrado")
    values = _payload_values(payload)
    code = values.pop("employee_code")
    if code:
        duplicate = session.exec(
            select(Employee.id).where(Employee.employee_code == code, Employee.id != employee.id)
        ).first()
        if duplicate:
            raise HTTPException(status_code=400, detail="Ya existe un empleado con este código")
        employee.employee_code = code
    _validate_user_link(session, values["user_id"], employee.id)
    if values["user_id"] and values["user_id"] != employee.user_id:
        _adopt_staff_profile(values, session.get(StaffUser, values["user_id"]))

    for field, value in values.items():
        if field == "ivss_registered" and value is None:
            continue
        setattr(employee, field, value)
    employee.updated_by = actor.username
    employee.updated_at = _now()
    session.add(employee)
    _sync_staff_profile(session, employee)
    log_action(
        session=session,
        username=actor.username,
        role=getattr(actor, "role", "user"),
        action="UPDATE_EMPLOYEE",
        details=audit_detail(
            '{employee_code} · {full_name} · {status}',
            employee_code=employee.employee_code,
            full_name=employee.full_name,
            status=employee.status,
        ),
    )
    session.commit()
    session.refresh(employee)
    return _serialize(employee, _staff_for(session, employee))


@router.delete("/api/employees/{employee_id}")
def delete_employee(
    employee_id: int,
    session: Session = Depends(get_session),
    actor: Actor = Depends(RequirePermission("payroll:manage")),
):
    employee = session.get(Employee, employee_id)
    if not employee:
        raise HTTPException(status_code=404, detail="Empleado no encontrado")
    used_profile = session.exec(
        select(PayrollProfile.id).where(PayrollProfile.employee_id == employee.id)
    ).first()
    used_item = session.exec(
        select(PayrollItem.id).where(PayrollItem.employee_id == employee.id)
    ).first()
    used_payment = session.exec(
        select(PayrollPayment.id).where(PayrollPayment.employee_id == employee.id)
    ).first()
    if used_profile or used_item or used_payment:
        raise HTTPException(
            status_code=400,
            detail="El empleado ya tiene nómina o perfil salarial; cámbielo a inactivo en lugar de eliminarlo",
        )

    code = employee.employee_code
    session.delete(employee)
    log_action(
        session=session,
        username=actor.username,
        role=getattr(actor, "role", "user"),
        action="DELETE_EMPLOYEE",
        details=audit_detail('{code}', code=code),
    )
    session.commit()
    return {"status": "success"}
