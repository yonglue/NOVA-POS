"""HTTP 层：reset-admin 后 token_version 自增 → 旧 token 立刻 401。"""

from app.config import DEFAULT_ADMIN_USERNAME, MASTER_SECURITY_PIN
from app.models import AdminUser
from app.routers import auth as auth_router
from app.security import hash_password


def _login(client, u, p):
    r = client.post("/api/auth/login", json={"username": u, "password": p})
    assert r.status_code == 200, r.text
    return r.json()["access_token"]


def test_reset_admin_bumps_token_version(real_auth_client, session):
    a = AdminUser(username=DEFAULT_ADMIN_USERNAME,
                  password_hash=hash_password("original_pass_123"),
                  role="super_admin", token_version=0)
    session.add(a); session.commit(); session.refresh(a)
    old_tv = a.token_version

    old_tok = _login(real_auth_client, DEFAULT_ADMIN_USERNAME, "original_pass_123")

    r = real_auth_client.post("/api/auth/reset-admin",
                              json={"security_pin": MASTER_SECURITY_PIN})
    assert r.status_code == 200, r.text

    session.expire(a)
    session.refresh(a)
    assert a.token_version == old_tv + 1, f"token_version={a.token_version}，期望 {old_tv + 1}"

    r = real_auth_client.get("/api/auth/me",
        headers={"Authorization": f"Bearer {old_tok}"})
    assert r.status_code == 401


def test_reset_admin_wrong_pin(real_auth_client):
    r = real_auth_client.post("/api/auth/reset-admin",
                              json={"security_pin": "definitely-wrong-pin"})
    assert r.status_code == 403


def test_reset_named_superadmin_with_new_password(real_auth_client, session, monkeypatch):
    # superadmin 已限定只能本机登录；TestClient 的来源主机不是回环，这里按本机放行。
    monkeypatch.setattr(auth_router, "_is_local_setup_request", lambda request: True)

    su = AdminUser(username="superadmin",
                   password_hash=hash_password("old_super_pass"),
                   role="super_admin", token_version=0)
    session.add(su); session.commit(); session.refresh(su)

    r = real_auth_client.post("/api/auth/reset-admin",
        json={
            "security_pin": MASTER_SECURITY_PIN,
            "username": "superadmin",
            "new_password": "new_super_pass",
        })
    assert r.status_code == 200, r.text

    session.expire(su)
    session.refresh(su)
    assert su.token_version == 1

    r = real_auth_client.post("/api/auth/login",
        json={"username": "superadmin", "password": "new_super_pass"})
    assert r.status_code == 200, r.text
    assert r.json()["role"] == "super_admin"
