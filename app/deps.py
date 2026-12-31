"""FastAPI 依赖：从 Authorization: Bearer <token> 解析当前操作人与细粒度权限校验。"""

from dataclasses import dataclass
from typing import List, Optional
import json
import logging

from fastapi import Depends, Header, HTTPException, status
from app.i18n import t
from sqlmodel import Session, select

from app.security import decode_access_token
from app.database import get_session
from app.auth_database import get_auth_session
from app.config import IS_MIRROR
from app.models import StaffUser, AdminUser

logger = logging.getLogger(__name__)

# 旧总括权限 → 新动作权限。历史账号仍保留 procurement:manage / parts:manage，
# 避免升级后仓库/采购人员突然失去已有权限；新岗位模板只发动作权限。
PERMISSION_IMPLICATIONS = {
    "procurement:manage": {
        "procurement:create",
        "procurement:receive",
        "procurement:cancel",
        "procurement:pay",
        "procurement:suppliers",
    },
    "parts:manage": {"parts:stock_adjust"},
    "transactions:history": {"parts:view"},
    "settings:manage": {"settings:rate_manage"},
    # 能管理客户的人本来就能编辑档案、看到电话/RIF/地址；历史里不应反而被遮住。
    "clients:manage": {"clients:edit", "clients:pii"},
}


def has_permission_set(role: str, permissions: list[str] | None, required_permission: str) -> bool:
    permissions = permissions or []
    # 审计批次3 P4：通配符 "*" 只对管理员角色生效。员工角色即使权限 JSON 被
    # 误写入 "*"，也必须走逐项权限校验，避免一个 cashier 变成全权限账号。
    if role in ("super_admin", "admin"):
        return True
    if "*" in permissions and role in ("manager", "accountant"):
        return True
    if required_permission in permissions:
        return True
    return any(
        required_permission in implied
        for umbrella, implied in PERMISSION_IMPLICATIONS.items()
        if umbrella in permissions
    )


def has_permission(actor: "Actor", required_permission: str) -> bool:
    return has_permission_set(
        actor.role, getattr(actor, "permissions", None), required_permission
    )


# 测试与旧代码兼容别名
_has_permission = has_permission


@dataclass
class Actor:
    """当前请求的操作人身份。"""
    username: str
    role: str
    permissions: List[str]


def get_current_actor(
    authorization: str = Header(default=""),
    x_store_id: Optional[str] = Header(default=None, alias="X-Store-Id"),
    session: Session = Depends(get_session),
    auth_session: Session = Depends(get_auth_session),
) -> Actor:
    """解析并校验访问令牌；无效则 401，并从数据库加载其最新细粒度权限。"""
    if not authorization.lower().startswith("bearer "):
        raise HTTPException(
            status_code=401,
            detail=t("AUTH_NO_TOKEN"),
            headers={"WWW-Authenticate": "Bearer"},
        )
    payload = decode_access_token(authorization[7:].strip())
    if not payload:
        raise HTTPException(
            status_code=401,
            detail=t("AUTH_TOKEN_INVALID"),
            headers={"WWW-Authenticate": "Bearer"},
        )
    
    username = payload.get("sub")
    if not username:
        raise HTTPException(status_code=401, detail=t("AUTH_TOKEN_BAD_PAYLOAD"))

    # 镜像端从独立 auth 库查人；本地模式仍查业务库。
    db = auth_session if IS_MIRROR else session

    # 🌟 核心修复：实时查库，不信任 Token 中的 role
    try:
        admin = db.exec(select(AdminUser).where(AdminUser.username == username)).first()
    except Exception as e:
        # 捕获数据库正在恢复时的断连异常
        logger.warning(f"⚠️ [Auth] 数据库正在维护/恢复中: {e}")
        raise HTTPException(status_code=503, detail=t("MAINTENANCE_MODE"))
    staff = db.exec(select(StaffUser).where(StaffUser.username == username)).first()

    # 🌟 修复幽灵账号：如果数据库里没这号人，说明被删了，直接拦截！
    if not admin and not staff:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, 
            detail=t("AUTH_ACCOUNT_GONE")
        )

    # 管理员逻辑
    if admin:
        if int(admin.token_version or 0) != int(payload.get("tv", 0)):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail=t("AUTH_TOKEN_INVALID"),
                headers={"WWW-Authenticate": "Bearer"},
            )
        return Actor(username=admin.username, role=admin.role, permissions=["*"])

    # 员工逻辑
    permissions = []
    try:
        permissions = json.loads(staff.permissions_json)
    except Exception as e:
        logger.error(f"解析员工 {username} 的权限 JSON 失败: {e}")
        permissions = []

    if int(staff.token_version or 0) != int(payload.get("tv", 0)):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=t("AUTH_TOKEN_INVALID"),
            headers={"WWW-Authenticate": "Bearer"},
        )
    # 员工账号永远不能通过 role="admin" 绕过权限；admin 只存在于 AdminUser 表。
    allowed_staff_roles = {"staff", "cashier", "warehouse", "manager", "accountant"}
    staff_role = staff.role if staff.role in allowed_staff_roles else "staff"

    # 多门店：若当前门店（X-Store-Id 或默认 S01）在 staff_store_access 中有
    # 明确授权行，则使用该门店单独授予的角色与权限；无授权行沿用账号全局权限。
    try:
        from app.models import Store, StaffStoreAccess

        target_store = None
        raw_store = (x_store_id or "").strip() if isinstance(x_store_id, str) else ""
        if raw_store:
            if raw_store.isdigit():
                target_store = db.get(Store, int(raw_store))
            else:
                target_store = db.exec(
                    select(Store).where(Store.code == raw_store.upper())
                ).first()
        if target_store is None:
            target_store = db.exec(select(Store).where(Store.code == "S01")).first()
        # 已绑定收银终端优先：权限按终端绑定门店解析，避免伪造 X-Store-Id 借用别店权限。
        try:
            from app import terminal as terminal_ctx
            from app.models import PosDevice

            device_id = terminal_ctx.current_device_id() or ""
            if device_id:
                device = db.exec(
                    select(PosDevice).where(PosDevice.device_id == device_id)
                ).first()
                if device is not None and device.status == "BOUND" and device.store_id:
                    bound = db.get(Store, device.store_id)
                    if bound is not None:
                        target_store = bound
        except Exception:
            pass
        if target_store is not None:
            access = db.exec(
                select(StaffStoreAccess).where(
                    StaffStoreAccess.staff_id == staff.id,
                    StaffStoreAccess.store_id == target_store.id,
                    StaffStoreAccess.is_active == True,  # noqa: E712
                )
            ).first()
            if access is not None:
                if access.permissions_json is not None:
                    try:
                        store_permissions = json.loads(access.permissions_json)
                        if isinstance(store_permissions, list):
                            permissions = store_permissions
                    except Exception:
                        pass
                if access.role and access.role in allowed_staff_roles:
                    staff_role = access.role
    except Exception as e:
        logger.debug("解析员工门店权限失败（回退账号全局权限）: %s", e)

    return Actor(username=staff.username, role=staff_role, permissions=permissions)


def require_admin(actor: Actor = Depends(get_current_actor)) -> Actor:
    """要求管理员及以上角色，否则 403。"""
    if actor.role not in ("super_admin", "admin"):
        raise HTTPException(status_code=403, detail=t("AUTH_FORBIDDEN"))
    return actor


def require_super_admin(actor: Actor = Depends(get_current_actor)) -> Actor:
    """仅超级管理员可访问；普通 admin 也不行，用于审计日志等敏感入口。"""
    if actor.role != "super_admin":
        raise HTTPException(status_code=403, detail=t("AUTH_FORBIDDEN"))
    return actor


class RequirePermission:
    """细粒度权限校验依赖类。"""
    def __init__(self, required_permission: str):
        self.required_permission = required_permission

    def __call__(self, actor: Actor = Depends(get_current_actor)) -> Actor:
        if not _has_permission(actor, self.required_permission):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=t("AUTH_PERMISSION_MISSING", permission=self.required_permission)
            )
        return actor


class RequirePermissionOrRole(RequirePermission):
    """满足权限码或指定岗位角色即可通过；用于对店长单独开放的入口。"""

    def __init__(self, required_permission: str, roles: tuple[str, ...]):
        super().__init__(required_permission)
        self.roles = tuple(roles)

    def __call__(self, actor: Actor = Depends(get_current_actor)) -> Actor:
        if actor.role in self.roles or _has_permission(actor, self.required_permission):
            return actor
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=t("AUTH_PERMISSION_MISSING", permission=self.required_permission),
        )


class RequireAnyPermission:
    """满足任意一个权限即可通过；用于财务/利润这类可互相替代的入口。"""

    def __init__(self, *permissions: str):
        self.permissions = permissions

    def __call__(self, actor: Actor = Depends(get_current_actor)) -> Actor:
        if not any(_has_permission(actor, permission) for permission in self.permissions):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=t(
                    "AUTH_PERMISSION_MISSING",
                    permission=" | ".join(self.permissions),
                ),
            )
        return actor


# ───────────────────────── 数据范围（scope）─────────────────────────
# 功能权限回答「能不能进这个页面」，数据范围回答「进去之后看得见谁的数据」。
# 三档：
#   own   —— 只看自己经手的（收银员）
#   store —— 看本店全部（店长 / 会计 / 仓管）
#   all   —— 跨店（多门店上线前的管理员；单店时等同 store）
DATA_SCOPE_OWN = "own"
DATA_SCOPE_STORE = "store"
DATA_SCOPE_ALL = "all"

# 具备任一「看全店」权限 → store；管理员 → all；其余 → own。
_STORE_SCOPE_PERMISSIONS = (
    "sales:history_all",
    "financial:view",
    "shift:report",
    "transactions:history",
    "data:profit_view",
    "users:manage",
)


def data_scope(actor: Actor) -> str:
    """当前操作人的数据范围。"""
    if actor.role in ("super_admin", "admin"):
        return DATA_SCOPE_ALL
    if actor.role in ("manager", "accountant"):
        return DATA_SCOPE_STORE
    if any(_has_permission(actor, permission) for permission in _STORE_SCOPE_PERMISSIONS):
        return DATA_SCOPE_STORE
    return DATA_SCOPE_OWN


def scope_matches_store(actor: Actor) -> bool:
    return data_scope(actor) in (DATA_SCOPE_STORE, DATA_SCOPE_ALL)


def can_view_cost(actor: Actor) -> bool:
    """成本/进货价/库存成本/采购金额的字段级权限。"""
    return _has_permission(actor, "data:cost_view")


def can_view_profit(actor: Actor) -> bool:
    """毛利/净利润/利润率的字段级权限。"""
    return _has_permission(actor, "data:profit_view")


def can_view_supplier_debt(actor: Actor) -> bool:
    """供应商欠款 / 对账单 / 账龄：财务或具备付款职责的采购人员。"""
    return _has_permission(actor, "financial:view") or _has_permission(actor, "procurement:pay")
