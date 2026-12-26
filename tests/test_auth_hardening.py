import json

from fastapi import HTTPException
import pytest
from sqlmodel import select
from starlette.requests import Request

from app.deps import Actor
from app.models import AdminUser, AuditLog, StaffUser
from app.routers import auth as auth_router
from app.schemas import CreateStaffPayload, LoginPayload, ResetPasswordPayload
from app.security import hash_password


def _make_request(client_host: str = "127.0.0.1") -> Request:
    scope = {
        "type": "http",
        "method": "POST",
        "path": "/",
        "headers": [],
        "client": (client_host, 12345),
    }
    return Request(scope)


def _admin_actor() -> Actor:
    return Actor(username="owner", role="super_admin", permissions=["*"])


def test_login_does_not_fall_through_from_admin_to_staff_same_username(session):
    session.add(
        AdminUser(
            username="dup_user",
            password_hash=hash_password("AdminSecret123!"),
            role="super_admin",
        )
    )
    session.add(
        StaffUser(
            username="dup_user",
            password_hash=hash_password("StaffSecret123!"),
            role="cashier",
            permissions_json="[]",
        )
    )
    session.commit()

    with pytest.raises(HTTPException) as exc_info:
        auth_router.login_user(
            payload=LoginPayload(username="dup_user", password="StaffSecret123!"),
            request=_make_request(),
            session=session,
            auth_session=session,
        )
    assert exc_info.value.status_code == 401


def test_create_staff_rejects_admin_username_collision(session):
    session.add(
        AdminUser(
            username="boss",
            password_hash=hash_password("AdminSecret123!"),
            role="admin",
        )
    )
    session.commit()

    with pytest.raises(HTTPException) as exc_info:
        auth_router.create_staff(
            payload=CreateStaffPayload(
                username="boss",
                password="StrongPassword1!",
                role="cashier",
                permissions=[],
            ),
            actor=_admin_actor(),
            session=session,
        )
    assert exc_info.value.status_code == 400


def test_create_staff_rejects_short_password_and_logs_permissions(session):
    with pytest.raises(HTTPException) as exc_info:
        auth_router.create_staff(
            payload=CreateStaffPayload(
                username="new_cashier",
                password="123",
                role="cashier",
                permissions=["pos:access"],
            ),
            actor=_admin_actor(),
            session=session,
        )
    assert exc_info.value.status_code == 400

    res = auth_router.create_staff(
        payload=CreateStaffPayload(
            username="new_cashier",
            password="StrongPassword1!",
            role="cashier",
            permissions=["pos:access"],
        ),
        actor=_admin_actor(),
        session=session,
    )
    assert res["status"] == "success"
    log = session.exec(
        select(AuditLog).where(AuditLog.action == "CREATE_STAFF")
    ).first()
    assert log is not None
    after = json.loads(log.after_json or "{}")
    assert after["role"] == "cashier"
    assert after["permissions"] == ["pos:access"]


def test_setup_admin_rejects_staff_username_collision(session, tmp_path, monkeypatch):
    marker = tmp_path / "setup.marker"
    marker.write_text("1", encoding="utf-8")
    monkeypatch.setattr(auth_router, "SETUP_MARKER", marker)

    session.add(
        StaffUser(
            username="taken_staff",
            password_hash=hash_password("StaffSecret123!"),
            role="cashier",
            permissions_json="[]",
        )
    )
    session.commit()

    with pytest.raises(HTTPException) as exc_info:
        auth_router.setup_admin(
            payload=auth_router.SetupPayload(
                username="taken_staff",
                password="AdminPassword1!",
            ),
            request=_make_request("127.0.0.1"),
            session=session,
        )
    assert exc_info.value.status_code == 400


def test_reset_admin_password_logs_audit_on_wrong_pin(session):
    with pytest.raises(HTTPException) as exc_info:
        auth_router.reset_admin_password(
            payload=ResetPasswordPayload(
                security_pin="WRONG-PIN-000",
                new_password="NewPassword123!",
            ),
            request=_make_request("127.0.0.1"),
            session=session,
        )
    assert exc_info.value.status_code == 403
    log = session.exec(
        select(AuditLog).where(AuditLog.action == "RESET_ADMIN_PIN_FAILED")
    ).first()
    assert log is not None
