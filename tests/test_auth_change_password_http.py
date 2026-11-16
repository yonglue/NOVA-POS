"""HTTP 层：改密后旧 token 立刻 401（A2 核心行为）。"""

from app.models import AdminUser
from app.security import hash_password


def _login(client, u, p):
    r = client.post("/api/auth/login", json={"username": u, "password": p})
    assert r.status_code == 200, r.text
    return r.json()["access_token"]


def test_change_password_invalidates_old_token(real_auth_client, session):
    session.add(AdminUser(username="cp_admin",
                          password_hash=hash_password("old_pass_12345"),
                          role="super_admin", token_version=0))
    session.commit()

    old_tok = _login(real_auth_client, "cp_admin", "old_pass_12345")

    r = real_auth_client.put("/api/auth/password",
        headers={"Authorization": f"Bearer {old_tok}"},
        json={"old_password": "old_pass_12345", "new_password": "new_pass_67890"})
    assert r.status_code == 200, r.text

    r = real_auth_client.get("/api/auth/me",
        headers={"Authorization": f"Bearer {old_tok}"})
    assert r.status_code == 401

    new_tok = _login(real_auth_client, "cp_admin", "new_pass_67890")
    r = real_auth_client.get("/api/auth/me",
        headers={"Authorization": f"Bearer {new_tok}"})
    assert r.status_code == 200


def test_change_password_wrong_old(real_auth_client, session):
    session.add(AdminUser(username="cp2_admin",
                          password_hash=hash_password("old_pass_12345"),
                          role="super_admin", token_version=0))
    session.commit()
    tok = _login(real_auth_client, "cp2_admin", "old_pass_12345")

    r = real_auth_client.put("/api/auth/password",
        headers={"Authorization": f"Bearer {tok}"},
        json={"old_password": "WRONG", "new_password": "new_pass_67890"})
    assert r.status_code == 400


def test_change_password_too_short(real_auth_client, session):
    session.add(AdminUser(username="cp3_admin",
                          password_hash=hash_password("old_pass_12345"),
                          role="super_admin", token_version=0))
    session.commit()
    tok = _login(real_auth_client, "cp3_admin", "old_pass_12345")

    r = real_auth_client.put("/api/auth/password",
        headers={"Authorization": f"Bearer {tok}"},
        json={"old_password": "old_pass_12345", "new_password": "short"})
    assert r.status_code == 400
