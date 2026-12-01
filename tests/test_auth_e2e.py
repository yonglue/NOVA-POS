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


def test_categories_units_require_auth(real_auth_client):
    assert real_auth_client.get("/api/categories").status_code == 401
    assert real_auth_client.get("/api/units").status_code == 401
    assert real_auth_client.post("/api/categories", json={"name": "X"}).status_code == 401
    assert real_auth_client.post("/api/units", json={"name": "X"}).status_code == 401


def test_admin_can_manage_categories(real_auth_client, session):
    _make_admin(session)
    tok = _login(real_auth_client, "e2e_admin", "test_pass_123456")
    h = {"Authorization": f"Bearer {tok}"}
    assert real_auth_client.get("/api/categories", headers=h).status_code == 200
    created = real_auth_client.post("/api/categories", headers=h, json={"name": "AuthCat"})
    assert created.status_code == 200
    cid = created.json()["id"]
    assert real_auth_client.delete(f"/api/categories/{cid}", headers=h).status_code == 200


def test_uploaded_pdf_requires_auth(real_auth_client, session, monkeypatch, tmp_path):
    import app.main as main

    (tmp_path / "order_secure.pdf").write_bytes(b"%PDF-1.4 test")
    (tmp_path / "part_public.png").write_bytes(b"\x89PNG\r\n\x1a\n")
    monkeypatch.setattr(main, "UPLOAD_DIR", tmp_path)

    assert real_auth_client.get("/uploads/order_secure.pdf").status_code == 401
    assert real_auth_client.get("/uploads/part_public.png").status_code == 200

    _make_admin(session)
    tok = _login(real_auth_client, "e2e_admin", "test_pass_123456")
    r = real_auth_client.get(
        "/uploads/order_secure.pdf", headers={"Authorization": f"Bearer {tok}"}
    )
    assert r.status_code == 200

def test_sensitive_pdf_upload_requires_matching_permission(
    real_auth_client, session, monkeypatch, tmp_path
):
    import app.main as main

    (tmp_path / "order_secure.pdf").write_bytes(b"%PDF-1.4 order")
    (tmp_path / "payslip_9_9.pdf").write_bytes(b"%PDF-1.4 payslip")
    (tmp_path / "quotation_Q-9.pdf").write_bytes(b"%PDF-1.4 quotation")
    monkeypatch.setattr(main, "UPLOAD_DIR", tmp_path)

    _make_staff(
        session,
        username="upload_staff",
        pwd="upload_pass_123",
        perms=["pos:access", "payroll:view"],
    )
    tok = _login(real_auth_client, "upload_staff", "upload_pass_123")
    h = {"Authorization": f"Bearer {tok}"}

    # 有 payroll:view，但没有 sales:history_all / quotations:export。
    assert real_auth_client.get("/uploads/payslip_9_9.pdf", headers=h).status_code == 200
    assert real_auth_client.get("/uploads/order_secure.pdf", headers=h).status_code == 403
    assert real_auth_client.get("/uploads/quotation_Q-9.pdf", headers=h).status_code == 403

    ok = real_auth_client.get("/uploads/payslip_9_9.pdf", headers=h)
    assert ok.headers["cache-control"].startswith("no-store")


def test_api_docs_wiring_matches_config(real_auth_client):
    from app.config import API_DOCS_ENABLED
    from app.main import app

    assert (app.docs_url is not None) == API_DOCS_ENABLED
    assert (app.redoc_url is not None) == API_DOCS_ENABLED
    assert (app.openapi_url is not None) == API_DOCS_ENABLED
    if not API_DOCS_ENABLED:
        assert real_auth_client.get("/docs").status_code == 404
        assert real_auth_client.get("/redoc").status_code == 404
        assert real_auth_client.get("/openapi.json").status_code == 404
