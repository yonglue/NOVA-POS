"""登录、管理员重置、员工账号管理。"""

import hmac
import json
import logging

from fastapi import APIRouter, Depends, HTTPException, Request
from app.i18n import t
from sqlmodel import Session, select

from app.config import (
    DEFAULT_ADMIN_PASSWORD,
    DEFAULT_ADMIN_USERNAME,
    MASTER_SECURITY_PIN,
    TRUST_PROXY,
)
from app.database import get_session
from app.deps import Actor, get_current_actor, require_admin # 🌟 引入 require_admin
from app.models import AdminUser, StaffUser
from app.schemas import CreateStaffPayload, LoginPayload, ResetPasswordPayload
from app.security import (
    create_access_token,
    hash_password,
    needs_rehash,
    verify_password,
)
from app.services.audit import log_action
from app.services.ratelimit import login_limiter, reset_pin_limiter

from pydantic import BaseModel


logger = logging.getLogger(__name__)
router = APIRouter(tags=["鉴权与员工"])


def _client_ip(request: Request) -> str:
    """取客户端 IP。"""
    if TRUST_PROXY:
        forwarded = request.headers.get("x-forwarded-for", "")
        if forwarded:
            return forwarded.split(",")[0].strip()
    return request.client.host if request.client else "unknown"


def _reject_if_locked(limiter, key: str) -> None:
    wait = limiter.retry_after(key)
    if wait > 0:
        raise HTTPException(
            status_code=429,
            detail=t("AUTH_RATE_LIMITED", wait=wait),
            headers={"Retry-After": str(wait)},
        )


@router.post("/api/auth/login")
def login_user(
    payload: LoginPayload,
    request: Request,
    session: Session = Depends(get_session),
):
    rate_key = f"{_client_ip(request)}|{payload.username.strip().lower()}"
    _reject_if_locked(login_limiter, rate_key)

    for model in (AdminUser, StaffUser):
        user = session.exec(select(model).where(model.username == payload.username)).first()
        if not user or not verify_password(payload.password, user.password_hash):
            continue

        if needs_rehash(user.password_hash):
            user.password_hash = hash_password(payload.password)
            session.add(user)
            session.commit()

        login_limiter.reset(rate_key)
        
        # 🌟 核心修复：解析并返回权限数组
        permissions_list = []
        if user.role in ("super_admin", "admin"):
            permissions_list = ["*"]
        elif hasattr(user, "permissions_json"):
            try:
                permissions_list = json.loads(user.permissions_json)
            except Exception:
                permissions_list = []

        return {
            "status": "success",
            "username": user.username,
            "role": user.role,
            "permissions": permissions_list, # 🌟 把权限数组返回给前端！
            "access_token": create_access_token(user.username, user.role),
            "token_type": "bearer",
        }

    remaining = login_limiter.record_failure(rate_key)
    if remaining <= 2:
        detail = t(
            "AUTH_LOGIN_FAILED_WARN",
            failed=login_limiter.max_attempts - remaining,
            max=login_limiter.max_attempts,
            minutes=login_limiter.lockout_seconds // 60,
        )
    else:
        detail = t("AUTH_LOGIN_FAILED")
    raise HTTPException(status_code=401, detail=detail)


# 已废弃弱密码警告函数，依赖 setup 向导


@router.post("/api/auth/reset-admin")
def reset_admin_password(
    payload: ResetPasswordPayload,
    request: Request,
    session: Session = Depends(get_session),
):
    rate_key = f"reset|{_client_ip(request)}"
    _reject_if_locked(reset_pin_limiter, rate_key)

    if not hmac.compare_digest(payload.security_pin, MASTER_SECURITY_PIN):
        reset_pin_limiter.record_failure(rate_key)
        raise HTTPException(status_code=403, detail=t("AUTH_MASTER_KEY_WRONG"))

    reset_pin_limiter.reset(rate_key)

    user = session.exec(select(AdminUser).where(AdminUser.username == DEFAULT_ADMIN_USERNAME)).first()
    default_hash = hash_password(DEFAULT_ADMIN_PASSWORD)
    if user:
        user.password_hash = default_hash
        session.add(user)
    else:
        session.add(AdminUser(
            username=DEFAULT_ADMIN_USERNAME,
            password_hash=default_hash,
            role="super_admin",
        ))
    session.commit()
    return {"status": "success", "message": "Password reset successfully"}


@router.get("/api/auth/me")
def get_current_me(
    actor: Actor = Depends(get_current_actor),
):
    """轻量校验当前 Token，并返回实时角色/权限。前端 401 复核与刷新会话都走这里。"""
    return {
        "username": actor.username,
        "role": actor.role,
        "permissions": actor.permissions,
    }


@router.get("/api/staff")
def get_staff_list(
    actor: Actor = Depends(require_admin), # 🌟 修复：仅管理员可见
    session: Session = Depends(get_session),
):
    staffs = session.exec(select(StaffUser)).all()
    result = []
    for s in staffs:
        try:
            perms = json.loads(s.permissions_json) if hasattr(s, "permissions_json") else []
        except Exception:
            perms = []
        result.append({
            "id": s.id,
            "username": s.username,
            "role": s.role,
            "permissions": perms,
            "created_at": getattr(s, "created_at", "")
        })
    return result


@router.post("/api/staff")
def create_staff(
    payload: CreateStaffPayload,
    actor: Actor = Depends(require_admin), # 🌟 修复：仅管理员可操作
    session: Session = Depends(get_session),
):
    existing = session.exec(select(StaffUser).where(StaffUser.username == payload.username)).first()
    if existing:
        raise HTTPException(status_code=400, detail=t("AUTH_STAFF_EXISTS"))

    permissions_list = getattr(payload, "permissions", [])
    
    new_staff = StaffUser(
        username=payload.username,
        password_hash=hash_password(payload.password),
        role=payload.role,
        permissions_json=json.dumps(permissions_list) if permissions_list else "[]"
    )
    session.add(new_staff)
    session.commit()

    log_action(
        session=session, username=actor.username, role=actor.role,
        action="CREATE_STAFF",
        details=f"创建了新店员: {payload.username}，角色: {payload.role}，授权模块数: {len(permissions_list)} 项",
    )
    return {"status": "success", "message": "Staff created successfully"}


@router.delete("/api/staff/{staff_id}")
def delete_staff(
    staff_id: int,
    actor: Actor = Depends(require_admin), # 🌟 修复：仅管理员可操作
    session: Session = Depends(get_session),
):
    staff = session.get(StaffUser, staff_id)
    if not staff:
        raise HTTPException(status_code=404, detail=t("AUTH_STAFF_NOT_FOUND"))

    target_name = staff.username
    session.delete(staff)
    session.commit()

    log_action(
        session=session, username=actor.username, role=actor.role,
        action="DELETE_STAFF", details=f"删除了店员账号: {target_name} (ID: {staff_id})",
    )
    return {"status": "success", "message": t("AUTH_STAFF_DELETED")}



# 1. 检查系统是否已经初始化
@router.get("/api/auth/setup-status")
def check_setup_status(session: Session = Depends(get_session)):
    """如果系统里还没有任何 admin 账号，返回 needs_setup = True"""
    from app.models import AdminUser
    admin_count = session.exec(select(AdminUser)).first()
    return {"needs_setup": admin_count is None}

# 2. 首次设置管理员账号和密码
class SetupPayload(BaseModel):
    username: str
    password: str

@router.post("/api/auth/setup")
def initial_setup(payload: SetupPayload, session: Session = Depends(get_session)):
    from app.models import AdminUser
    from app.security import hash_password # 注意：这里替换成你实际的加密函数

    # 安全防御：如果已经有管理员了，直接拒绝再次初始化
    if session.exec(select(AdminUser)).first():
        raise HTTPException(status_code=400, detail=t("AUTH_ALREADY_INITIALIZED"))

    new_admin = AdminUser(
        username=payload.username,
        password_hash=hash_password(payload.password),
        role="super_admin"
    )
    session.add(new_admin)
    session.commit()
    return {"status": "success", "message": "系统初始化成功，请登录"}





# ──────────────────────────── 自助修改密码 ────────────────────────────
class PasswordChangePayload(BaseModel):
    old_password: str
    new_password: str


@router.put("/api/auth/password")
def change_my_password(
    payload: PasswordChangePayload,
    actor: Actor = Depends(get_current_actor),
    session: Session = Depends(get_session),
):
    """当前登录用户修改自己的密码。管理员与员工均可调用。"""
    if len(payload.new_password) < 8:
        raise HTTPException(status_code=400, detail="新密码至少 8 位")
    if payload.old_password == payload.new_password:
        raise HTTPException(status_code=400, detail="新密码不能与原密码相同")

    user = session.exec(
        select(AdminUser).where(AdminUser.username == actor.username)
    ).first()
    if not user:
        user = session.exec(
            select(StaffUser).where(StaffUser.username == actor.username)
        ).first()
    if not user:
        raise HTTPException(status_code=404, detail="账号不存在")

    if not verify_password(payload.old_password, user.password_hash):
        raise HTTPException(status_code=400, detail="原密码错误")

    user.password_hash = hash_password(payload.new_password)
    session.add(user)
    session.commit()

    log_action(session, actor.username, "change_password", f"user={actor.username}")
    return {"ok": True}
