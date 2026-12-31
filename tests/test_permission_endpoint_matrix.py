"""权限码 → 接口守卫矩阵。

这不是业务接口的完整 E2E，而是把每个权限码和实际消费它的路由守卫
逐一对齐，防止出现「权限码存在、界面能勾、但接口没有守卫」或
「新权限码没有归类」的静默漏洞。
"""

from __future__ import annotations

from collections import defaultdict
from decimal import Decimal
import json
import re

import pytest
from fastapi import HTTPException
from fastapi.routing import APIRoute

from app.deps import (
    Actor,
    RequireAnyPermission,
    RequirePermission,
    has_permission_set,
    require_admin,
    require_super_admin,
)
from app.main import app
from app.models import ALL_PERMISSIONS, GRANTABLE_PERMISSIONS, RESERVED_PERMISSIONS, AdminUser, StaffUser
from app.routers.accounting import _require as require_accounting
from app.security import create_access_token, hash_password
from app.services.pos_checkout import _find_price_approver, resolve_discount_percent
from app.services.role_templates import template_for


# 由 app/routers/accounting.py 在 handler 内部调用 _require() 的权限。
ACCOUNTING_INTERNAL_PERMISSIONS = {
    "accounting:view",
    "accounting:manage",
    "accounting:reissue",
    "accounting:export",
}

# 由 POS 结算服务在业务动作内部校验的权限。
POS_SERVICE_PERMISSIONS = {
    "pos:discount",
    "pos:price_override",
}

# 历史总括/历史死码：保留在 ALL_PERMISSIONS 兼容旧档案，但不再由单独接口守卫。
LEGACY_ONLY_PERMISSIONS = {
    "procurement:manage",
    "fiscal:internal_sale",
}

# 路由依赖树之外、handler 内部按业务分支才触发的权限。
# 例：采购单 PDF 默认 copy=full 需要成本权限，copy=receipt 则不需要。
HANDLER_INTERNAL_GET_PERMISSIONS = {
    "/api/purchase-orders/{po_id}/pdf": ("data:cost_view",),
}


def _iter_router_routes(router, prefix="", inherited=()):
    """递归展开 router 树。

    FastAPI 0.143 起 `include_router()` 只在父 router 的 `routes` 里放一个
    `_IncludedRouter` 占位，子路由不再扁平化。不显式下钻的话，任何拆到子路由
    的接口都会静默退出权限矩阵——2026-12-11 的工资条子路由就是这么漏掉 4 条的。
    """
    for route in getattr(router, "routes", []):
        if isinstance(route, APIRoute):
            yield (
                prefix + route.path,
                tuple(sorted(route.methods or ())),
                route,
                inherited,
            )
            continue
        if type(route).__name__ != "_IncludedRouter":
            continue
        context = route.include_context
        yield from _iter_router_routes(
            route.original_router,
            prefix + getattr(context, "prefix", ""),
            inherited + tuple(getattr(context, "dependencies", ()) or ()),
        )


def _iter_flat_app_routes():
    """app 下所有 APIRoute（含直接挂在 app 上的），带上 include 前缀和 router 级依赖。"""
    for included in app.routes:
        if isinstance(included, APIRoute):
            yield (
                included.path,
                tuple(sorted(included.methods or ())),
                included,
                (),
            )
            continue
        router = getattr(included, "original_router", None)
        if router is None:
            continue
        context = getattr(included, "include_context", None)
        prefix = getattr(context, "prefix", "") if context is not None else ""
        inherited = (
            tuple(getattr(context, "dependencies", ()) or ())
            if context is not None
            else ()
        )
        yield from _iter_router_routes(router, prefix, inherited)


def _append_guard_check(call, checks):
    if isinstance(call, RequirePermission):
        checks.append(("permission", call.required_permission))
    elif isinstance(call, RequireAnyPermission):
        checks.append(("any", call.permissions))
    elif call is require_admin:
        checks.append(("role", {"super_admin", "admin"}))
    elif call is require_super_admin:
        checks.append(("role", {"super_admin"}))


def _iter_route_guards():
    """返回 (path, methods, dependency) —— 包括 router-level 和 endpoint-level。"""
    for path, methods, route, inherited in _iter_flat_app_routes():
        deps = []
        stack = list(route.dependant.dependencies)
        while stack:
            dependant = stack.pop()
            call = getattr(dependant, "call", None)
            if isinstance(call, (RequirePermission, RequireAnyPermission)):
                deps.append(call)
            stack.extend(dependant.dependencies)
        for dep in inherited:
            call = getattr(dep, "dependency", None)
            if isinstance(call, (RequirePermission, RequireAnyPermission)):
                deps.append(call)
        for dep in deps:
            yield path, methods, dep


ROUTE_GUARDS = list(_iter_route_guards())
ROUTE_PERMISSIONS = {
    permission
    for _, _, dep in ROUTE_GUARDS
    for permission in (
        (dep.required_permission,)
        if isinstance(dep, RequirePermission)
        else dep.permissions
    )
}

# 一条 route 上的每个权限都生成一个 case；RequireAny 的每个可放行项都单独验证。
GUARD_CASES = []
for path, methods, dep in ROUTE_GUARDS:
    method_label = "|".join(methods)
    if isinstance(dep, RequirePermission):
        GUARD_CASES.append(
            pytest.param(
                dep,
                (dep.required_permission,),
                id=f"{method_label} {path} -> {dep.required_permission}",
            )
        )
    else:
        for permission in dep.permissions:
            GUARD_CASES.append(
                pytest.param(
                    dep,
                    (permission,),
                    id=f"{method_label} {path} -> any({permission})",
                )
            )


def test_route_permission_codes_are_known_and_grantable():
    assert ROUTE_PERMISSIONS, "没有解析到任何路由权限守卫"
    assert ROUTE_PERMISSIONS <= set(ALL_PERMISSIONS)
    assert not (ROUTE_PERMISSIONS & RESERVED_PERMISSIONS)


def test_flattened_route_tree_covers_every_openapi_path():
    """OpenAPI 是“实际对外提供”的真相，扁平化结果必须覆盖它。

    数量断言（114）只能发现“少了”，发现不了“少的是哪一类”；这条直接对齐
    OpenAPI，任何嵌套子路由没被展开都会在这里点名。
    """
    # OpenAPI 会把 /{full_path:path} 归一成 /{full_path}，比较前先对齐写法。
    def openapi_style(path: str) -> str:
        return re.sub(r"\{([^}:]+):[^}]+\}", r"{\1}", path)

    covered = {
        openapi_style(path)
        for path, _methods, _route, _inherited in _iter_flat_app_routes()
    }
    missing = set(app.openapi()["paths"]) - covered
    assert not missing, f"权限矩阵没有覆盖的路由: {sorted(missing)}"


def test_every_grantable_permission_is_classified():
    """新增权限码必须落到: 路由守卫、会计内部校验、POS 服务校验或历史保留。"""
    classified = (
        ROUTE_PERMISSIONS
        | ACCOUNTING_INTERNAL_PERMISSIONS
        | POS_SERVICE_PERMISSIONS
        | LEGACY_ONLY_PERMISSIONS
    )
    assert set(GRANTABLE_PERMISSIONS) == classified
    assert set(ALL_PERMISSIONS) == classified | RESERVED_PERMISSIONS
    assert not (ACCOUNTING_INTERNAL_PERMISSIONS & ROUTE_PERMISSIONS)
    assert not (POS_SERVICE_PERMISSIONS & ROUTE_PERMISSIONS)
    assert not (LEGACY_ONLY_PERMISSIONS & ROUTE_PERMISSIONS)


def test_route_guarded_permissions_have_expected_coverage():
    """按路由路径统计，避免只验证几个代表接口。"""
    counts = defaultdict(int)
    for _, _, dep in ROUTE_GUARDS:
        permissions = (
            (dep.required_permission,)
            if isinstance(dep, RequirePermission)
            else dep.permissions
        )
        for permission in permissions:
            counts[permission] += 1

    assert len(ROUTE_GUARDS) >= 200
    assert len(counts) == len(ROUTE_PERMISSIONS)
    for permission in ROUTE_PERMISSIONS:
        assert counts[permission] >= 1

    # 这些是权限颗粒最容易回归的入口，必须至少有一个路由守卫。
    for permission in (
        "users:manage",
        "clients:manage",
        "clients:edit",
        "procurement:create",
        "procurement:receive",
        "procurement:cancel",
        "procurement:pay",
        "parts:stock_adjust",
        "pos:refund",
        "pos:hold",
        "fiscal:manage",
        "payroll:approve",
        "payroll:pay",
    ):
        assert permission in counts


@pytest.mark.parametrize("guard, granted_permissions", GUARD_CASES)
def test_route_guard_denies_without_permission_and_allows_holder(guard, granted_permissions):
    with pytest.raises(HTTPException) as exc:
        guard(Actor("qa_no_permission", "staff", []))
    assert exc.value.status_code == 403

    # 任选一个可放行权限，守卫本身必须放行；业务层的 404/422 由其他测试负责。
    assert guard(Actor("qa_granted", "staff", list(granted_permissions))) is not None


@pytest.mark.parametrize("permission", sorted(ACCOUNTING_INTERNAL_PERMISSIONS))
def test_accounting_handler_guard_denies_without_permission(permission):
    require_accounting(Actor("qa_accounting", "staff", [permission]), permission)
    with pytest.raises(HTTPException) as exc:
        require_accounting(Actor("qa_accounting_no", "staff", []), permission)
    assert exc.value.status_code == 403


def test_pos_discount_permission_is_enforced_by_service():
    allowed = Actor("qa_discount", "manager", ["pos:discount"])
    assert resolve_discount_percent(allowed, None, override=5) == Decimal("5.00")

    with pytest.raises(HTTPException) as exc:
        resolve_discount_percent(Actor("qa_no_discount", "manager", []), None, override=5)
    assert exc.value.status_code == 403


def test_pos_price_override_permission_is_enforced_for_manager(session):
    session.add(
        StaffUser(
            username="qa_price_override",
            password_hash=hash_password("Clave12345"),
            role="manager",
            permissions_json='["pos:price_override"]',
        )
    )
    session.commit()

    assert (
        _find_price_approver(session, "Clave12345", "pos:price_override")
        == "qa_price_override"
    )
    # 同一店长没有 pos:discount，不能拿价格授权密码冒充折扣权限。
    assert _find_price_approver(session, "Clave12345", "pos:discount") is None


# ───────────────────── 第二层：角色模板 × 只读接口真实 HTTP ─────────────────────


def _iter_guarded_routes():
    """按 route 聚合全部权限/角色检查，供角色矩阵使用。

    返回 (path, methods, checks)。path 已经拼好 include 前缀，调用方不必再碰
    路由对象——子路由里的 route.path 不含父级 include 前缀。
    """
    for path, methods, route, inherited in _iter_flat_app_routes():
        checks = []
        stack = list(route.dependant.dependencies)
        while stack:
            dependant = stack.pop()
            _append_guard_check(getattr(dependant, "call", None), checks)
            stack.extend(dependant.dependencies)
        for dep in inherited:
            _append_guard_check(getattr(dep, "dependency", None), checks)
        if checks:
            for permission in HANDLER_INTERNAL_GET_PERMISSIONS.get(path, ()):
                checks.append(("permission", permission))
            yield path, methods, checks


def _role_allowed(role: str, permissions: list[str], checks: list[tuple]) -> bool:
    if role == "super_admin":
        return True
    for kind, required in checks:
        if kind == "permission":
            if not has_permission_set(role, permissions, required):
                return False
        elif kind == "any":
            if not any(has_permission_set(role, permissions, p) for p in required):
                return False
        elif kind == "role":
            if role not in required:
                return False
    return True


def _seed_role_identities(session):
    """建 5 个员工岗位 + 1 个超管，返回 role -> Bearer token。"""
    tokens = {}
    for role in ("staff", "cashier", "warehouse", "manager", "accountant"):
        username = f"qa_http_{role}"
        session.add(
            StaffUser(
                username=username,
                password_hash=hash_password("Clave12345"),
                role=role,
                permissions_json=json.dumps(template_for(role)),
            )
        )
        tokens[role] = create_access_token(username, role, token_version=0)
    super_username = "qa_http_super_admin"
    session.add(
        AdminUser(
            username=super_username,
            password_hash=hash_password("Clave12345"),
            role="super_admin",
        )
    )
    tokens["super_admin"] = create_access_token(
        super_username, "super_admin", token_version=0
    )
    session.commit()
    return tokens


def test_role_templates_cover_all_readonly_guarded_routes(real_auth_client, session):
    """真实 JWT → 查库 → 岗位模板 → 路由权限，全部走 TestClient。

    GET 没有业务写入风险，因此对全部只读接口做完整角色矩阵：
    有权限的角色不得被 403/401 拦住；无权限的角色必须恰好 403。
    非 GET 接口的写操作仍由上一层守卫矩阵负责，避免测试自己造业务数据。
    """
    tokens = _seed_role_identities(session)
    role_permissions = {
        role: (["*"] if role == "super_admin" else template_for(role))
        for role in tokens
    }

    failures = []
    checked = 0
    routes = [
        (path, checks)
        for path, methods, checks in _iter_guarded_routes()
        if set(methods) == {"GET"}
    ]
    # 2026-12-22：新增 GET /api/clients/collections 与
    # /api/quotations/control-interno/preview/{order_id}，123 → 125。
    # 2026-12-27：新增 GET /api/system/diagnostics（db:maintenance），125 → 126。
    # 2026-12-27：GET /api/print-templates/package 收紧为 settings:manage，126 → 127。
    # 2026-12-30：新增 GET /api/pos/cash-ledger（shift:report / shift:manage），127 → 128。
    # 2026-12-30：新增 GET /api/pos/cash-ledger/export（同权限），128 → 129。
    # 2026-12-30：新增 GET /api/pos/pago-movil/check-reference（pos:checkout），129 → 130。
    # 2026-12-30：新增 GET /api/payment-channels（pos:access/pos:checkout/settings:manage），130 → 131。
    # 2026-12-30：新增 GET /api/audit/spot-checks/sample 与 GET /api/audit/spot-checks（require_super_admin），131 → 133。
    # 2026-12-29：多门店 P2 新增 GET /api/employees/{employee_id}/stores，127 → 128。
    # 2026-12-29：多门店 P4 新增 GET /api/reports/consolidated，128 → 129。
    # 2026-12-29：新增 GET /api/parts/{part_id}/stock-by-warehouse，并补计
    # GET /api/inventory/low-stock-by-warehouse（多店 P4）与
    # GET /api/warehouses/overview（门店设置概览），129 → 132。
    assert len(routes) == 138, f"只读守卫路由数量变化: {len(routes)}"

    for route_path, checks in routes:
        path = re.sub(r"\{[^}]+\}", "1", route_path)
        for role, token in tokens.items():
            expected_allowed = _role_allowed(role, role_permissions[role], checks)
            response = real_auth_client.get(
                path, headers={"Authorization": f"Bearer {token}"}
            )
            checked += 1
            if expected_allowed:
                if response.status_code in (401, 403) or response.status_code >= 500:
                    failures.append(
                        f"{role} {path} 应放行却返回 {response.status_code}: "
                        f"{response.text[:200]}"
                    )
            elif response.status_code != 403:
                failures.append(
                    f"{role} {path} 应拒绝却返回 {response.status_code}: "
                    f"{response.text[:200]}"
                )

    assert checked == len(routes) * len(tokens)
    assert not failures, "角色 × 只读接口权限矩阵失败:\n" + "\n".join(failures[:20])


def test_purchase_order_pdf_receipt_does_not_require_cost_permission(
    real_auth_client, session
):
    """同一接口按 copy 分支有两套权限：full 要成本，receipt 不要。"""
    tokens = _seed_role_identities(session)
    warehouse = {"Authorization": f"Bearer {tokens['warehouse']}"}

    full = real_auth_client.get("/api/purchase-orders/1/pdf", headers=warehouse)
    assert full.status_code == 403
    assert "data:cost_view" in full.text

    receipt = real_auth_client.get(
        "/api/purchase-orders/1/pdf?copy=receipt", headers=warehouse
    )
    assert receipt.status_code != 403


def test_role_templates_deny_write_routes_without_permission(real_auth_client, session):
    """写接口只执行「应拒绝」的请求，避免测试自己造业务数据。

    应放行的写请求由上一层守卫矩阵验证；这里补的是真实 HTTP 链路下
    无权限角色是否在进入 handler 前就被 403 拦住。
    """
    tokens = _seed_role_identities(session)
    role_permissions = {
        role: (["*"] if role == "super_admin" else template_for(role))
        for role in tokens
    }

    failures = []
    checked = 0
    routes = [
        (path, methods, checks)
        for path, methods, checks in _iter_guarded_routes()
        if set(methods) != {"GET"}
    ]

    for route_path, methods, checks in routes:
        path = re.sub(r"\{[^}]+\}", "1", route_path)
        method = next(iter(methods))
        for role, token in tokens.items():
            if _role_allowed(role, role_permissions[role], checks):
                continue
            response = real_auth_client.request(
                method,
                path,
                json={},
                headers={"Authorization": f"Bearer {token}"},
            )
            checked += 1
            if response.status_code != 403:
                failures.append(
                    f"{role} {method} {path} 应拒绝却返回 {response.status_code}: "
                    f"{response.text[:200]}"
                )

    assert checked > 300
    assert not failures, "写接口角色拒绝矩阵失败:\n" + "\n".join(failures[:20])
