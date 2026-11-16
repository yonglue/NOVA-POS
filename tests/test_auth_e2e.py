"""deps.py 端到端鉴权测试——不 override get_current_actor，验证真实鉴权链路。

覆盖分支：无 Authorization / 非 Bearer / token 无效 / 用户被删 /
admin.token_version 不匹配 / staff.token_version 不匹配 / 有效 token。
"""

import json

from app.models import AdminUser, StaffUser
from app.security import hash_password


def _make_admin(session, username="e2e_admin", pwd="test_pass_123456", tv=0):
    a = AdminUser(username=username, password_hash=hash_password(pwd),
                  role="super_admin", token_version=tv)
    session.add(a); session.commit(); session.refresh(a)
    return a


def _make_staff(session, username="e2e_staff", pwd="staff_pass_123", perms=None, tv=0):
    s = StaffUser(username=username, password_hash=hash_password(pwd), role="staff",
                  permissions_json=json.dumps(perms or ["pos:access"]),
                  token_version=tv)
    session.add(s); session.commit(); session.refresh(s)
    return s


def _login(client, u, p):
    r = client.post("/api/auth/login", json={"username": u, "password": p})
    assert r.status_code == 200, r.text
    return r.json()["access_token"]


def test_valid_admin_token(real_auth_client, session):
    _make_admin(session)
    tok = _login(real_auth_client, "e2e_admin", "test_pass_123456")
    r = real_auth_client.get("/api/auth/me", headers={"Authorization": f"Bearer {tok}"})
    assert r.status_code == 200
    d = r.json()
    assert d["username"] == "e2e_admin"
    assert d["role"] == "super_admin"
    assert d["permissions"] == ["*"]


def test_valid_staff_token(real_auth_client, session):
    _make_staff(session, perms=["pos:access", "pos:refund"])
    tok = _login(real_auth_client, "e2e_staff", "staff_pass_123")
    r = real_auth_client.get("/api/auth/me", headers={"Authorization": f"Bearer {tok}"})
    assert r.status_code == 200
    d = r.json()
    assert d["username"] == "e2e_staff"
    assert set(d["permissions"]) == {"pos:access", "pos:refund"}


def test_no_authorization_header(real_auth_client):
    r = real_auth_client.get("/api/auth/me")
    assert r.status_code == 401


def test_non_bearer_authorization(real_auth_client):
    r = real_auth_client.get("/api/auth/me", headers={"Authorization": "Basic xxx"})
    assert r.status_code == 401


def test_tampered_token(real_auth_client, session):
    _make_admin(session)
    tok = _login(real_auth_client, "e2e_admin", "test_pass_123456")
    r = real_auth_client.get("/api/auth/me", headers={"Authorization": f"Bearer {tok}x"})
    assert r.status_code == 401


def test_deleted_user_token_rejected(real_auth_client, session):
    a = _make_admin(session)
    tok = _login(real_auth_client, "e2e_admin", "test_pass_123456")
    session.delete(a); session.commit()
    r = real_auth_client.get("/api/auth/me", headers={"Authorization": f"Bearer {tok}"})
    assert r.status_code == 401


def test_admin_token_version_mismatch(real_auth_client, session):
    a = _make_admin(session, tv=0)
    tok = _login(real_auth_client, "e2e_admin", "test_pass_123456")
    a.token_version = 5
    session.add(a); session.commit()
    r = real_auth_client.get("/api/auth/me", headers={"Authorization": f"Bearer {tok}"})
    assert r.status_code == 401


def test_staff_token_version_mismatch(real_auth_client, session):
    s = _make_staff(session, tv=0)
    tok = _login(real_auth_client, "e2e_staff", "staff_pass_123")
    s.token_version = 3
    session.add(s); session.commit()
    r = real_auth_client.get("/api/auth/me", headers={"Authorization": f"Bearer {tok}"})
    assert r.status_code == 401
