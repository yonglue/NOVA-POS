"""镜像模式的路由白名单。

原则：只注册查询类路由；写路由不进入 FastAPI 路由表。
不是“所有 GET 都放开”——仓库里有若干 GET 会写库（工资档案、银行 TXT、
工资条、税簿导出等），必须按路径排除。
"""

from __future__ import annotations

from fnmatch import fnmatchcase

from fastapi import FastAPI
from fastapi.routing import APIRoute

from app.config import IS_MIRROR

# 仅认证接口允许写：它们只写独立 auth 库，不碰镜像业务库。
MIRROR_ALLOWED_WRITES = {
    ("POST", "/api/auth/login"),
    ("POST", "/api/auth/logout"),
    ("PUT", "/api/auth/password"),
    # 手机回款只写独立 SQLite 收件箱，不写会被快照替换的业务库。
    ("POST", "/api/mobile/payments"),
}
# 带路径参数的写路由：必须逐条精确匹配，不能把 /apply 一起放进来。
MIRROR_ALLOWED_WRITE_PATTERNS = {
    ("POST", "/api/mobile/payments/*/ack"),
    ("POST", "/api/mobile/payments/*/reject"),
}
# 兼容旧导出名
MIRROR_ALLOWED_POST = {path for method, path in MIRROR_ALLOWED_WRITES if method == "POST"}

# 这些 GET 会写业务库、导出文件或暴露本机硬件/账号信息，镜像端一律不注册。
# 注意：/api/export/* 的 GET 导出只读业务库（审计在镜像端写独立 auth 库），
# 云端手机 PWA 需要下载流水/报表，因此不再整体屏蔽；写类导入路由仍按方法拦截。
MIRROR_DENY_PATTERNS = (
    "/api/audit-logs",
    "/api/backup/*",
    "/api/license/*",
    "/api/staff*",
    "/api/pos/devices*",
    "/api/payroll/profiles",
    "/api/payroll/periods/*/bank-txt",
    "/api/payroll/periods/*/items/*/payslip",
    "/api/payroll/periods/*/items/*/payslip80",
    "/api/accounting/tax-books/*/export",
    "/api/pos/shift-records/export",
    "/api/fiscal/serial-ports",
    "/api/system/client-shortcut",
    "/api/system/lan-info",
    "/status",
)


def is_mirror_path_allowed(path: str, method: str) -> bool:
    method = (method or "").upper()
    if method in {"GET", "HEAD", "OPTIONS"}:
        return not any(fnmatchcase(path, pattern) for pattern in MIRROR_DENY_PATTERNS)
    if (method, path) in MIRROR_ALLOWED_WRITES:
        return True
    if any(
        method == allowed_method and fnmatchcase(path, pattern)
        for allowed_method, pattern in MIRROR_ALLOWED_WRITE_PATTERNS
    ):
        return True
    return False


def _route_allowed(route: APIRoute) -> bool:
    methods = route.methods or set()
    if not methods:
        return False
    # 一个路由挂多个方法时，只要包含写方法就不进镜像。
    return all(is_mirror_path_allowed(route.path, method) for method in methods)


def _iter_apiroutes(router):
    """展开 router 树里的全部 APIRoute。

    FastAPI 0.143 起 `include_router()` 只在父 router 放一个 `_IncludedRouter`
    占位；不下钻的话，镜像端会整段丢掉拆到子路由的模块（会计、工资条）。
    """
    for route in getattr(router, "routes", []):
        if isinstance(route, APIRoute):
            yield route
        elif type(route).__name__ == "_IncludedRouter":
            yield from _iter_apiroutes(route.original_router)


def include_router(app: FastAPI, router) -> None:
    """本地模式照常 include；镜像模式逐条筛 APIRoute（含嵌套子路由）。"""
    if not IS_MIRROR:
        app.include_router(router)
        return
    for route in _iter_apiroutes(router):
        if _route_allowed(route):
            app.router.routes.append(route)


__all__ = [
    "MIRROR_ALLOWED_POST",
    "MIRROR_ALLOWED_WRITES",
    "MIRROR_ALLOWED_WRITE_PATTERNS",
    "MIRROR_DENY_PATTERNS",
    "include_router",
    "is_mirror_path_allowed",
]
