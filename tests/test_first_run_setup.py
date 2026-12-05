"""客户机首装语义：安装器预置的 superadmin 不能挡住客户自己的 Setup。"""
import pytest
from sqlmodel import select

from app.models import AdminUser
from app.security import hash_password
from app.routers import auth as auth_router


@pytest.fixture(name="marker")
def marker_fixture(tmp_path, monkeypatch):
    path = tmp_path / "setup_required"
    path.write_text("", encoding="utf-8")
    monkeypatch.setattr(auth_router, "SETUP_MARKER", path)
    return path


@pytest.fixture(name="local_only")
def local_only_fixture(monkeypatch):
    """Setup 接口默认只认 127.0.0.1；TestClient 的来源主机不是回环，测试里放行。"""
    monkeypatch.setattr(auth_router, "_is_local_setup_request", lambda request: True)


def _seed(session, username: str) -> AdminUser:
    user = AdminUser(
        username=username,
        password_hash=hash_password("Initpass123"),
        role="super_admin",
    )
    session.add(user)
    session.commit()
    return user


def test_marker_forces_setup_even_with_superadmin(client, session, marker, local_only):
    _seed(session, "superadmin")

    status = client.get("/api/auth/setup-status").json()
    assert status == {"setup_needed": True}

    resp = client.post(
        "/api/auth/setup",
        json={"username": "dona_maria", "password": "Cliente2026"},
    )
    assert resp.status_code == 200

    names = {u.username for u in session.exec(select(AdminUser)).all()}
    assert names == {"superadmin", "dona_maria"}
    assert not marker.exists()


def test_without_marker_existing_admin_blocks_second_setup(client, session, tmp_path, monkeypatch, local_only):
    marker = tmp_path / "absent"
    monkeypatch.setattr(auth_router, "SETUP_MARKER", marker)
    _seed(session, "superadmin")

    assert client.get("/api/auth/setup-status").json() == {"setup_needed": False}

    resp = client.post(
        "/api/auth/setup",
        json={"username": "dona_maria", "password": "Cliente2026"},
    )
    assert resp.status_code == 400


def test_setup_rejects_duplicate_username(client, session, marker, local_only):
    _seed(session, "superadmin")

    resp = client.post(
        "/api/auth/setup",
        json={"username": "superadmin", "password": "Cliente2026"},
    )
    assert resp.status_code == 400
    assert marker.exists()
    assert len(session.exec(select(AdminUser)).all()) == 1


def test_setup_still_requires_eight_chars(client, session, marker, local_only):
    resp = client.post(
        "/api/auth/setup",
        json={"username": "dona_maria", "password": "short"},
    )
    assert resp.status_code == 400
    assert marker.exists()
