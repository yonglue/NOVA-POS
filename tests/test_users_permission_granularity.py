"""Usuarios 权限颗粒：入口、授权上限、岗位模板、实时生效与前端矩阵契约。"""

from __future__ import annotations

import json
import re
from pathlib import Path

import pytest
from fastapi import HTTPException
from sqlmodel import select

from app.deps import (
    Actor,
    can_view_cost,
    can_view_profit,
    data_scope,
    get_current_actor,
    has_permission,
)
from app.main import app
from app.models import ALL_PERMISSIONS, StaffUser
from app.security import create_access_token, hash_password
from app.services.report_center import collect_section
from app.services.role_templates import ROLE_TEMPLATES


PASSWORD = "Clave12345"


def _as(role: str, permissions: list[str]) -> Actor:
    actor = Actor(username=f"qa_{role}", role=role, permissions=list(permissions))
    app.dependency_overrides[get_current_actor] = lambda: actor
    return actor


def _payload(username: str, permissions: list[str], role: str = "cashier") -> dict:
    return {
        "username": username,
        "password": PASSWORD,
        "role": role,
        "permissions": permissions,
    }


def _staff(session, username: str) -> StaffUser:
    row = session.exec(select(StaffUser).where(StaffUser.username == username)).first()
    assert row is not None
    return row


def test_user_management_requires_users_manage(client, session):
    target = StaffUser(
        username="target_user",
        password_hash="x",
        role="cashier",
        permissions_json="[]",
    )
    session.add(target)
    session.commit()
    session.refresh(target)

    _as("manager", ["payroll:view", "financial:view", "parts:view"])
    assert client.get("/api/staff").status_code == 403
    assert client.get("/api/staff/role-templates").status_code == 403
    assert client.post("/api/staff", json=_payload("blocked_create", [])).status_code == 403
    assert client.put(
        f"/api/staff/{target.id}",
        json={"role": "cashier", "permissions": []},
    ).status_code == 403
    assert client.delete(f"/api/staff/{target.id}").status_code == 403

    _as("manager", ["users:manage"])
    assert client.get("/api/staff").status_code == 200
    assert client.get("/api/staff/role-templates").status_code == 200


def test_manager_grant_ceiling_and_invalid_grants(client, session):
    """店长不能发出自己没有的权限；无效码和通配符始终拒绝。"""
    _as("manager", ["users:manage", "clients:manage", "pos:access"])

    # clients:manage 在前端被展开为 clients:edit，后端授权边界必须一致。
    editable = client.post(
        "/api/staff",
        json=_payload("cashier_edit", ["clients:edit"]),
    )
    assert editable.status_code == 200, editable.text

    pii = client.post(
        "/api/staff",
        json=_payload("cashier_pii", ["clients:pii"]),
    )
    assert pii.status_code == 200, pii.text

    overreach = client.post(
        "/api/staff",
        json=_payload("cost_overreach", ["data:cost_view"]),
    )
    assert overreach.status_code == 403, overreach.text

    refund_overreach = client.post(
        "/api/staff",
        json=_payload("refund_overreach", ["pos:refund"]),
    )
    assert refund_overreach.status_code == 403, refund_overreach.text

    assert client.post(
        "/api/staff",
        json=_payload("wildcard", ["*"]),
    ).status_code == 400
    assert client.post(
        "/api/staff",
        json=_payload("unknown_perm", ["not:a:permission"]),
    ).status_code == 400
    assert client.post(
        "/api/staff",
        json=_payload("bad_role", ["pos:access"], role="admin"),
    ).status_code == 400

    session.expire_all()
    assert json.loads(_staff(session, "cashier_edit").permissions_json) == ["clients:edit"]


def test_manager_can_grant_actions_implied_by_owned_umbrella(client, session):
    """持有采购/商品总括权限的店长，可以发放被覆盖的动作权限。"""
    _as(
        "manager",
        ["users:manage", "procurement:manage", "parts:manage", "transactions:history"],
    )

    created = client.post(
        "/api/staff",
        json=_payload(
            "warehouse_receive",
            ["procurement:pay", "procurement:suppliers", "parts:stock_adjust", "parts:view"],
            role="warehouse",
        ),
    )
    assert created.status_code == 200, created.text

    session.expire_all()
    row = _staff(session, "warehouse_receive")
    assert set(json.loads(row.permissions_json)) == {
        "procurement:pay",
        "procurement:suppliers",
        "parts:stock_adjust",
        "parts:view",
    }

    assert client.post(
        "/api/staff",
        json=_payload("rate_overreach", ["settings:rate_manage"]),
    ).status_code == 403


def test_admin_can_grant_every_valid_permission_but_not_wildcard(client, session):
    _as("admin", ["*"])
    created = client.post(
        "/api/staff",
        json=_payload(
            "admin_granted",
            ["db:maintenance", "settings:rate_manage", "clients:pii"],
            role="manager",
        ),
    )
    assert created.status_code == 200, created.text

    session.expire_all()
    assert set(json.loads(_staff(session, "admin_granted").permissions_json)) == {
        "db:maintenance",
        "settings:rate_manage",
        "clients:pii",
    }

    assert client.post(
        "/api/staff",
        json=_payload("admin_wildcard", ["*"]),
    ).status_code == 400
    assert client.post(
        "/api/staff",
        json=_payload("admin_unknown", ["totally:unknown"]),
    ).status_code == 400
    assert client.post(
        "/api/staff",
        json=_payload("admin_audit", ["audit:view"]),
    ).status_code == 400


def test_audit_view_is_reserved_and_legacy_value_is_cleaned_on_update(client, session):
    from app.models import GRANTABLE_PERMISSIONS, RESERVED_PERMISSIONS

    assert RESERVED_PERMISSIONS == {"audit:view"}
    assert "audit:view" not in GRANTABLE_PERMISSIONS
    assert set(GRANTABLE_PERMISSIONS) == set(ALL_PERMISSIONS) - RESERVED_PERMISSIONS

    legacy = StaffUser(
        username="legacy_audit",
        password_hash="x",
        role="manager",
        permissions_json='["users:manage", "audit:view"]',
    )
    session.add(legacy)
    session.commit()
    session.refresh(legacy)

    _as("admin", ["*"])
    response = client.put(
        f"/api/staff/{legacy.id}",
        json={"role": "manager", "permissions": ["users:manage", "audit:view"]},
    )
    assert response.status_code == 200, response.text

    session.expire_all()
    assert json.loads(_staff(session, "legacy_audit").permissions_json) == ["users:manage"]


def test_role_templates_and_data_scope_are_consistent(client):
    _as("manager", ["users:manage"])
    response = client.get("/api/staff/role-templates")
    assert response.status_code == 200, response.text
    templates = response.json()["data"]
    assert set(templates) == {"staff", "cashier", "warehouse", "manager", "accountant"}

    for permissions in templates.values():
        assert set(permissions) <= set(ALL_PERMISSIONS)

    cashier = Actor("cashier", "cashier", templates["cashier"])
    warehouse = Actor("warehouse", "warehouse", templates["warehouse"])
    manager = Actor("manager", "manager", templates["manager"])
    accountant = Actor("accountant", "accountant", templates["accountant"])
    staff = Actor("staff", "staff", templates["staff"])

    assert data_scope(cashier) == "own"
    assert data_scope(staff) == "own"
    assert data_scope(warehouse) == "store"
    assert data_scope(manager) == "store"
    assert data_scope(accountant) == "store"

    assert has_permission(cashier, "pos:checkout") is True
    assert has_permission(cashier, "pos:refund") is False
    assert has_permission(cashier, "sales:history_all") is False
    assert has_permission(warehouse, "procurement:receive") is True
    assert has_permission(warehouse, "procurement:create") is False
    assert has_permission(manager, "users:manage") is True
    assert has_permission(manager, "audit:view") is False
    assert can_view_cost(manager) is True
    assert can_view_profit(manager) is True
    assert has_permission(accountant, "accounting:export") is True
    assert has_permission(accountant, "payroll:pay") is False


def test_permission_changes_apply_to_existing_token_and_password_revokes_it(session):
    """权限/角色实时从库里读；改密码后旧 token 因 token_version 变化失效。"""
    staff = StaffUser(
        username="live_permissions",
        password_hash=hash_password(PASSWORD),
        role="cashier",
        permissions_json='["pos:access"]',
        token_version=0,
    )
    session.add(staff)
    session.commit()
    session.refresh(staff)

    token = create_access_token(staff.username, "cashier", token_version=0)
    actor = get_current_actor(authorization=f"Bearer {token}", session=session)
    assert actor.role == "cashier"
    assert actor.permissions == ["pos:access"]

    staff.role = "manager"
    staff.permissions_json = '["pos:access", "pos:checkout", "users:manage"]'
    session.add(staff)
    session.commit()

    # token 里的 role 仍是 cashier，但后端必须以数据库中的最新值为准。
    actor = get_current_actor(authorization=f"Bearer {token}", session=session)
    assert actor.role == "manager"
    assert actor.permissions == ["pos:access", "pos:checkout", "users:manage"]

    staff.token_version = 1
    session.add(staff)
    session.commit()
    with pytest.raises(HTTPException) as exc:
        get_current_actor(authorization=f"Bearer {token}", session=session)
    assert exc.value.status_code == 401


def test_audit_view_does_not_bypass_superadmin_only_policy(client, session):
    """审计仍只给 super_admin；audit:view 目前不是可委派入口，防止误放宽。"""
    _as("manager", ["users:manage", "audit:view"])
    assert client.get("/api/audit-logs").status_code == 403

    # 纵深防御：绕过 HTTP 路由直接调用数据层也不能放行。
    with pytest.raises(PermissionError):
        collect_section(
            session,
            "audit",
            actor_role="admin",
            actor_permissions=["audit:view"],
        )


def test_frontend_permission_matrix_and_role_templates_match_backend():
    root = Path(__file__).resolve().parents[1]
    users_view = (root / "frontend/src/components/UsersView.vue").read_text()
    staff_permissions = (root / "frontend/src/utils/staffPermissions.js").read_text()

    group_block = users_view.split("const permissionGroups = computed", 1)[1].split(
        "const totalPermissionCount", 1
    )[0]
    group_keys = set(re.findall(r'key:\s*"([^"]+)"', group_block))
    assert group_keys <= set(ALL_PERMISSIONS)
    assert "audit:view" not in group_keys

    full_block = staff_permissions.split(
        "export const FULL_ACCESS_PERMISSION_KEYS = Object.freeze([", 1
    )[1].split("]);", 1)[0]
    full_keys = set(re.findall(r'"([^"]+)"', full_block))
    assert group_keys == full_keys
    assert "audit:view" not in full_keys

    frontend_templates_block = staff_permissions.split(
        "export const ROLE_TEMPLATES = Object.freeze({", 1
    )[1].split("});", 1)[0]
    frontend_templates = {
        match.group(1): re.findall(r'"([^"]+)"', match.group(2))
        for match in re.finditer(r"(\w+):\s*\[(.*?)\]", frontend_templates_block, re.S)
    }
    assert frontend_templates == ROLE_TEMPLATES
