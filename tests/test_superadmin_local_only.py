"""superadmin 救场账号只能在服务器本机登录。

它能绕过所有业务限制；一旦局域网内任何一台电脑都能用，等于把最高权限
放到整张网上。非本机来源一律 403，普通管理员不受影响。
"""
import pytest

from app.config import SUPERADMIN_USERNAME
from app.models import AdminUser
from app.routers import auth as auth_router
from app.security import hash_password

SUPER_PASS = "Rescue2026x"


@pytest.fixture(name="super_user")
def super_user_fixture(session):
    user = AdminUser(
        username=SUPERADMIN_USERNAME,
        password_hash=hash_password(SUPER_PASS),
        role="super_admin",
    )
    session.add(user)
    session.commit()
    return user


def _login(client, username, password):
    return client.post(
        "/api/auth/login",
        json={"username": username, "password": password},
    )


def test_superadmin_rejected_from_lan(real_auth_client, super_user):
    """TestClient 的来源主机不是回环，等同局域网里的另一台电脑。"""
    resp = _login(real_auth_client, SUPERADMIN_USERNAME, SUPER_PASS)

    assert resp.status_code == 403
    detail = resp.json()["detail"]
    assert "superadmin" in detail.lower() or "servidor" in detail


def test_superadmin_allowed_from_host(real_auth_client, super_user, monkeypatch):
    monkeypatch.setattr(auth_router, "_is_local_setup_request", lambda request: True)

    resp = _login(real_auth_client, SUPERADMIN_USERNAME, SUPER_PASS)

    assert resp.status_code == 200
    assert resp.json()["role"] == "super_admin"
    assert resp.json()["access_token"]


def test_normal_admin_still_logs_in_from_lan(real_auth_client, session):
    """客户自己的管理员账号不受限制，否则局域网客户端就进不来了。"""
    admin = AdminUser(
        username="admin",
        password_hash=hash_password("Admin2026x"),
        role="super_admin",
    )
    session.add(admin)
    session.commit()

    resp = _login(real_auth_client, "admin", "Admin2026x")

    assert resp.status_code == 200
    assert resp.json()["access_token"]


def test_superadmin_wrong_password_still_401(real_auth_client, super_user):
    """密码错误时仍走原来的 401，不暴露“这个账号存在但受限”。"""
    resp = _login(real_auth_client, SUPERADMIN_USERNAME, "wrong-password")

    assert resp.status_code == 401