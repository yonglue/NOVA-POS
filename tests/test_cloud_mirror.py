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
    assert not mirror.is_mirror_path_allowed("/api/export/financial", "GET")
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

    app = FastAPI()
    mirror.include_router(app, router)

    paths = {route.path for route in app.routes}
    assert "/api/demo/read" in paths
    assert "/api/demo/write" not in paths
    assert "/api/export/demo" not in paths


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
