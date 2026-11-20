"""HTTP 层：reset-admin 后 token_version 自增 → 旧 token 立刻 401。"""

from app.config import DEFAULT_ADMIN_USERNAME, MASTER_SECURITY_PIN
from app.models import AdminUser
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
