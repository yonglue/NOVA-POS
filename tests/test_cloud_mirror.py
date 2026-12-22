"""云端只读镜像的纯逻辑测试（不启动完整镜像进程）。"""

from datetime import datetime, timedelta, timezone
import json

from fastapi import APIRouter, FastAPI

from app import mirror
from app.services.sync_state import read_sync_state, write_sync_state


def test_mirror_blocks_writes_and_side_effect_gets():
    assert mirror.is_mirror_path_allowed("/api/parts", "GET")
    assert mirror.is_mirror_path_allowed("/api/pos/cash-close", "GET")
    assert mirror.is_mirror_path_allowed("/api/auth/login", "POST")
    assert mirror.is_mirror_path_allowed("/api/auth/password", "PUT")
    assert not mirror.is_mirror_path_allowed("/api/auth/reset-admin", "POST")
    assert not mirror.is_mirror_path_allowed("/api/parts", "POST")
    # 手机回款只放行“收件”和“回写状态”，门店端 apply 不允许在云端执行。
    assert mirror.is_mirror_path_allowed("/api/mobile/payments", "POST")
    assert mirror.is_mirror_path_allowed("/api/mobile/payments/abc123/ack", "POST")
    assert mirror.is_mirror_path_allowed("/api/mobile/payments/{request_id}/ack", "POST")
    assert mirror.is_mirror_path_allowed("/api/mobile/payments/{request_id}/reject", "POST")
    assert not mirror.is_mirror_path_allowed("/api/mobile/payments/apply", "POST")
    # 导出是只读查询，云端手机 PWA 需要下载流水/报表，镜像端放行 GET。
    assert mirror.is_mirror_path_allowed("/api/export/financial", "GET")
    assert mirror.is_mirror_path_allowed("/api/export/transactions", "GET")
    assert not mirror.is_mirror_path_allowed("/api/import/parts", "POST")
    assert not mirror.is_mirror_path_allowed("/api/payroll/profiles", "GET")
    assert not mirror.is_mirror_path_allowed("/api/audit-logs", "GET")
    assert not mirror.is_mirror_path_allowed("/api/license/status", "GET")


def test_mirror_include_router_only_adds_readonly_routes(monkeypatch):
    monkeypatch.setattr(mirror, "IS_MIRROR", True)
    router = APIRouter()

    @router.get("/api/demo/read")
    def read_demo():
        return {"ok": True}

    @router.post("/api/demo/write")
    def write_demo():
        return {"ok": True}

    @router.get("/api/export/demo")
    def export_demo():
        return {"ok": True}

    @router.get("/api/backup/download")
    def backup_download():
        return {"ok": True}

    app = FastAPI()
    mirror.include_router(app, router)

    paths = {route.path for route in app.routes}
    assert "/api/demo/read" in paths
    assert "/api/demo/write" not in paths
    assert "/api/export/demo" in paths
    assert "/api/backup/download" not in paths


def test_mirror_include_router_reaches_nested_subrouters(monkeypatch):
    """拆到子路由的只读接口在镜像端也必须注册，写接口仍然被挡。"""
    monkeypatch.setattr(mirror, "IS_MIRROR", True)
    child = APIRouter()

    @child.get("/api/demo/nested-read")
    def nested_read():
        return {"ok": True}

    @child.post("/api/demo/nested-write")
    def nested_write():
        return {"ok": True}

    parent = APIRouter()
    parent.include_router(child)

    app = FastAPI()
    mirror.include_router(app, parent)

    paths = {route.path for route in app.routes}
    assert "/api/demo/nested-read" in paths
    assert "/api/demo/nested-write" not in paths


def test_mirror_registers_mobile_receive_and_ack_but_not_apply(monkeypatch):
    from app.routers import mobile_payments

    monkeypatch.setattr(mirror, "IS_MIRROR", True)
    app = FastAPI()
    mirror.include_router(app, mobile_payments.router)
    routes = {
        (route.path, method)
        for route in app.routes
        for method in (route.methods or ())
    }
    assert ("/api/mobile/payments", "POST") in routes
    assert ("/api/mobile/payments/{request_id}/ack", "POST") in routes
    assert ("/api/mobile/payments/{request_id}/reject", "POST") in routes
    assert ("/api/mobile/payments/apply", "POST") not in routes


def test_sync_state_missing_is_stale(tmp_path):
    state = read_sync_state(tmp_path / "missing.json")
    assert state["stale"] is True
    assert state["data_as_of"] is None


def test_mirror_auth_sync_copies_staff_and_preserves_owner(tmp_path):
    from sqlmodel import Session, SQLModel, create_engine, select

    from app.mirror_auth_sync import sync_accounts_from_business_db
    from app.models import AdminUser, StaffUser

    source_engine = create_engine(f"sqlite:///{tmp_path / 'business.db'}")
    target_engine = create_engine(f"sqlite:///{tmp_path / 'auth.db'}")
    for engine in (source_engine, target_engine):
        SQLModel.metadata.create_all(engine)

    # 门店业务库：本地 admin（云端老板同名，应跳过）+ 员工 juan + 一个管理员
    with Session(source_engine) as session:
        session.add(AdminUser(username="admin", password_hash="local-admin-hash", role="super_admin"))
        session.add(AdminUser(username="supervisor", password_hash="local-super-hash", role="admin"))
        session.add(
            StaffUser(
                username="juan",
                password_hash="local-juan-hash",
                role="cashier",
                permissions_json='["sales:create"]',
                token_version=3,
            )
        )
        session.commit()

    # 云端 auth 库：老板账号密码不能被覆盖，另有一个门店已删除的旧员工
    with Session(target_engine) as session:
        session.add(AdminUser(username="admin", password_hash="cloud-owner-hash", role="super_admin", token_version=1))
        session.add(StaffUser(username="old-user", password_hash="old-hash", role="staff"))
        session.commit()

    stats = sync_accounts_from_business_db(
        source_engine=source_engine,
        target_engine=target_engine,
        owner_username="admin",
    )

    with Session(target_engine) as session:
        admins = {u.username: u for u in session.exec(select(AdminUser)).all()}
        staffs = {u.username: u for u in session.exec(select(StaffUser)).all()}

    # 云端老板密码保留，本地同名 admin 不覆盖
    assert admins["admin"].password_hash == "cloud-owner-hash"
    # 门店管理员和员工被同步，密码哈希/角色/权限/token_version 跟随门店
    assert admins["supervisor"].password_hash == "local-super-hash"
    assert staffs["juan"].password_hash == "local-juan-hash"
    assert staffs["juan"].role == "cashier"
    assert staffs["juan"].permissions_json == '["sales:create"]'
    assert staffs["juan"].token_version == 3
    # 门店已删除的账号在云端失效
    assert "old-user" not in staffs
    assert stats["staff_added"] == 1
    assert stats["staff_removed"] == 1
    assert stats["admins_added"] == 1

    # 模拟门店改密码：再次同步应更新密码哈希与 token_version
    with Session(source_engine) as session:
        juan = session.exec(select(StaffUser).where(StaffUser.username == "juan")).one()
        juan.password_hash = "local-juan-hash-v2"
        juan.token_version = 4
        session.add(juan)
        session.commit()
    stats2 = sync_accounts_from_business_db(
        source_engine=source_engine,
        target_engine=target_engine,
        owner_username="admin",
    )
    with Session(target_engine) as session:
        juan_cloud = session.exec(select(StaffUser).where(StaffUser.username == "juan")).one()
        assert juan_cloud.password_hash == "local-juan-hash-v2"
        assert juan_cloud.token_version == 4
    assert stats2["staff_updated"] == 1

    # 模拟门店删除员工：同步后云端登录账号消失
    with Session(source_engine) as session:
        juan = session.exec(select(StaffUser).where(StaffUser.username == "juan")).one()
        session.delete(juan)
        session.commit()
    stats3 = sync_accounts_from_business_db(
        source_engine=source_engine,
        target_engine=target_engine,
        owner_username="admin",
    )
    with Session(target_engine) as session:
        assert session.exec(select(StaffUser).where(StaffUser.username == "juan")).first() is None
    assert stats3["staff_removed"] == 1


def test_sync_state_fresh_and_stale(tmp_path):
    path = tmp_path / "sync_state.json"
    fresh = (datetime.now(timezone.utc) - timedelta(minutes=1)).isoformat()
    write_sync_state({"data_as_of": fresh, "last_success_at": fresh}, path)
    state = read_sync_state(path)
    assert state["stale"] is False
    assert state["data_as_of"] == fresh

    old = (datetime.now(timezone.utc) - timedelta(hours=3)).isoformat()
    write_sync_state({"data_as_of": old, "last_success_at": old}, path)
    state = read_sync_state(path)
    assert state["stale"] is True
    assert state["age_seconds"] > 120 * 60
