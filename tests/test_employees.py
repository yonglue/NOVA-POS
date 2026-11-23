"""Employee 主数据：无登录员工发薪、账号可选关联、删除边界。"""
from sqlmodel import select

from app.deps import Actor, get_current_actor
from app.models import Employee, PayrollProfile, StaffUser


def _actor(permissions):
    return Actor(username="rrhh_admin", role="manager", permissions=permissions)


def _use(perms):
    from app.main import app

    app.dependency_overrides[get_current_actor] = lambda: _actor(perms)


def _create_employee(client, **overrides):
    payload = {
        "full_name": "Maria Perez",
        "position": "Cajera",
        "department": "Ventas",
        "status": "ACTIVE",
    }
    payload.update(overrides)
    return client.post("/api/employees", json=payload)


def test_employee_without_login_can_be_paid(client, session):
    _use(["payroll:view", "payroll:manage", "payroll:approve", "payroll:pay"])
    created = _create_employee(client)
    assert created.status_code == 200, created.text
    employee = created.json()
    assert employee["employee_code"].startswith("EMP-")
    assert employee["user_id"] is None
    assert employee["linked_username"] is None

    profile = client.put(
        f"/api/payroll/profiles/{employee['id']}",
        json={
            "salary_type": "MONTHLY",
            "base_salary": 100,
            "currency": "USD",
            "pay_frequency": "MONTHLY",
            "payment_method": "Transferencia",
            "is_active": True,
        },
    )
    assert profile.status_code == 200, profile.text

    period = client.post(
        "/api/payroll/periods",
        json={
            "period_start": "2026-11-01",
            "period_end": "2026-11-30",
            "employee_ids": [employee["id"]],
        },
    )
    assert period.status_code == 200, period.text
    period_id = period.json()["id"]

    detail = client.get(f"/api/payroll/periods/{period_id}").json()
    item = detail["items"][0]
    assert item["employee_id"] == employee["id"]
    assert item["employee_code"] == employee["employee_code"]
    assert item["employee_name"] == "Maria Perez"
    assert item["staff_id"] is None
    assert item["staff_username"] == employee["employee_code"]
    assert item["net_salary"] == 100

    assert client.put(
        f"/api/payroll/periods/{period_id}", json={"status": "APPROVED"}
    ).status_code == 200
    payment = client.post(
        f"/api/payroll/periods/{period_id}/items/{item['id']}/payment",
        json={"amount": 100, "payment_method": "Transferencia", "reference": "EMP-TEST"},
    )
    assert payment.status_code == 200, payment.text
    assert payment.json()["period"]["status"] == "PAID"

    blocked = client.delete(f"/api/employees/{employee['id']}")
    assert blocked.status_code == 400
    assert "perfil salarial" in blocked.json()["detail"].lower()


def test_employee_code_unique_and_user_link_is_exclusive(client, session):
    _use(["payroll:view", "payroll:manage", "users:manage"])
    session.add(
        StaffUser(username="ana", password_hash="x", role="staff", full_name="Ana Silva")
    )
    session.commit()
    staff_id = session.exec(select(StaffUser.id).where(StaffUser.username == "ana")).one()

    first = _create_employee(client, employee_code="EMP-0001", full_name="Ana Silva", user_id=staff_id)
    assert first.status_code == 200, first.text
    assert first.json()["linked_username"] == "ana"

    duplicate = _create_employee(client, employee_code="EMP-0001", full_name="Otra Persona")
    assert duplicate.status_code == 400

    second = _create_employee(client, employee_code="EMP-0002", full_name="Luis Rojas")
    assert second.status_code == 200
    linked_twice = client.put(
        f"/api/employees/{second.json()['id']}",
        json={"full_name": "Luis Rojas", "employee_code": "EMP-0002", "user_id": staff_id},
    )
    assert linked_twice.status_code == 400
    assert "vinculado" in linked_twice.json()["detail"].lower()


def test_linking_existing_account_keeps_its_profile_fields(client, session):
    _use(["payroll:view", "payroll:manage"])
    session.add(
        StaffUser(
            username="con_perfil",
            password_hash="x",
            role="staff",
            full_name="Carlos Rojas",
            phone="0414-1234567",
            position="Almacenista",
        )
    )
    session.commit()
    staff_id = session.exec(select(StaffUser.id).where(StaffUser.username == "con_perfil")).one()

    created = _create_employee(client, full_name="Carlos Rojas", position=None, user_id=staff_id)
    assert created.status_code == 200, created.text
    row = created.json()
    assert row["phone"] == "0414-1234567"
    assert row["position"] == "Almacenista"

    session.expire_all()
    staff = session.get(StaffUser, staff_id)
    assert staff.phone == "0414-1234567"
    assert staff.position == "Almacenista"


def test_staff_creation_backfills_employee_and_delete_unlinks(client, session):
    _use(["users:manage", "payroll:view", "payroll:manage"])
    created = client.post(
        "/api/staff",
        json={
            "username": "nuevo_cajero",
            "password": "Clave123!",
            "role": "staff",
            "permissions": [],
        },
    )
    assert created.status_code == 200, created.text

    staff_id = session.exec(
        select(StaffUser.id).where(StaffUser.username == "nuevo_cajero")
    ).one()
    employee = session.exec(select(Employee).where(Employee.user_id == staff_id)).one()
    assert employee.employee_code.startswith("EMP-")
    assert employee.full_name == "nuevo_cajero"

    listed = client.get("/api/employees").json()
    row = next(item for item in listed if item["id"] == employee.id)
    assert row["linked_username"] == "nuevo_cajero"

    deleted = client.delete(f"/api/staff/{staff_id}")
    assert deleted.status_code == 200, deleted.text
    session.expire_all()
    employee = session.exec(select(Employee).where(Employee.id == employee.id)).one()
    assert employee.user_id is None

    # 没有工资数据时，裸员工可以删除。
    assert client.delete(f"/api/employees/{employee.id}").status_code == 200


def test_staff_list_reads_hr_profile_from_employee(client, session):
    _use(["users:manage"])
    staff = StaffUser(username="hr_source", password_hash="x", role="staff")
    session.add(staff)
    session.flush()
    session.add(
        Employee(
            employee_code="EMP-9001",
            full_name="Fuente HR",
            position="Cajera",
            phone="0414-5550000",
            user_id=staff.id,
        )
    )
    session.commit()

    rows = client.get("/api/staff").json()
    row = next(item for item in rows if item["username"] == "hr_source")
    assert row["full_name"] == "Fuente HR"
    assert row["position"] == "Cajera"
    assert row["phone"] == "0414-5550000"


def test_staff_api_rejects_hr_profile_writes(client, session):
    _use(["users:manage"])
    session.add(StaffUser(username="solo_cuenta", password_hash="x", role="staff"))
    session.commit()
    staff_id = session.exec(select(StaffUser.id).where(StaffUser.username == "solo_cuenta")).one()

    blocked = client.put(
        f"/api/staff/{staff_id}",
        json={"full_name": "Nombre cambiado desde Usuarios"},
    )
    assert blocked.status_code == 400
    assert "Empleados" in blocked.json()["detail"]

    session.expire_all()
    assert session.get(StaffUser, staff_id).full_name is None


def test_employee_profile_and_period_legacy_staff_ids_still_work(client, session):
    _use(["payroll:view", "payroll:manage"])
    session.add(StaffUser(username="legacy", password_hash="x", role="staff", full_name="Legacy"))
    session.commit()
    staff_id = session.exec(select(StaffUser.id).where(StaffUser.username == "legacy")).one()

    # 旧客户端仍传 StaffUser ID；后端应自动建 Employee 并建档。
    profile = client.put(
        f"/api/payroll/profiles/{staff_id}",
        json={"base_salary": 50, "currency": "USD", "is_active": True},
    )
    assert profile.status_code == 200, profile.text
    assert profile.json()["linked_username"] == "legacy"

    period = client.post(
        "/api/payroll/periods",
        json={
            "period_start": "2026-12-01",
            "period_end": "2026-12-15",
            "staff_ids": [staff_id],
        },
    )
    assert period.status_code == 200, period.text
    detail = client.get(f"/api/payroll/periods/{period.json()['id']}").json()
    assert detail["items"][0]["staff_username"] == "legacy"
    assert detail["items"][0]["employee_id"] is not None
