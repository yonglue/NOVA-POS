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
from app.models import StaffUser, AdminUser

logger = logging.getLogger(__name__)

@dataclass
class Actor:
    """当前请求的操作人身份。"""
    username: str
    role: str
    permissions: List[str]


def get_current_actor(
    authorization: str = Header(default=""),
    session: Session = Depends(get_session)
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

    # 🌟 核心修复：实时查库，不信任 Token 中的 role
    try:
        admin = session.exec(select(AdminUser).where(AdminUser.username == username)).first()
    except Exception as e:
        # 捕获数据库正在恢复时的断连异常
        print(f"⚠️ [Auth] 数据库正在维护/恢复中: {e}")
        raise HTTPException(status_code=503, detail="Sistema en mantenimiento. Por favor espere.")
    staff = session.exec(select(StaffUser).where(StaffUser.username == username)).first()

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
    return Actor(username=staff.username, role=staff.role, permissions=permissions)


def require_admin(actor: Actor = Depends(get_current_actor)) -> Actor:
    """要求管理员及以上角色，否则 403。"""
    if actor.role not in ("super_admin", "admin"):
        raise HTTPException(status_code=403, detail=t("AUTH_FORBIDDEN"))
    return actor


class RequirePermission:
    """细粒度权限校验依赖类。"""
    def __init__(self, required_permission: str):
        self.required_permission = required_permission

    def __call__(self, actor: Actor = Depends(get_current_actor)) -> Actor:
        if actor.role in ("super_admin", "admin") or "*" in actor.permissions:
            return actor
            
        if self.required_permission not in actor.permissions:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=t("AUTH_PERMISSION_MISSING", permission=self.required_permission)
            )
        return actor