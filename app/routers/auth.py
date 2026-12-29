"""登录、管理员重置、员工账号管理。"""

import hmac
import ipaddress
import json
import logging
from pathlib import Path
from typing import Optional, Union

from fastapi import APIRouter, Depends, HTTPException, Request
from app.i18n import t
from sqlmodel import Session, select

from app.config import (
    DEFAULT_ADMIN_PASSWORD,
    DEFAULT_ADMIN_USERNAME,
    IS_MIRROR,
    MASTER_SECURITY_PIN,
    SUPERADMIN_USERNAME,
    TRUST_PROXY,
)
from app.auth_database import get_auth_session
from app.paths import setup_marker
from app.database import get_session
from app.deps import Actor, get_current_actor, RequirePermission, has_permission, PERMISSION_IMPLICATIONS
from app.models import (
    AdminUser,
    Employee,
    StaffUser,
    ALL_PERMISSIONS,
    RESERVED_PERMISSIONS,
)
from app.schemas import CreateStaffPayload, LoginPayload, ResetPasswordPayload
from app.security import (
    create_access_token,
    hash_password,
    needs_rehash,
    verify_password,
)
from app.services.audit import AuditDetail, audit_detail, diff_fields, log_action
from app.services.employees import ensure_employee_for_user
from app.services.ratelimit import login_limiter, reset_pin_limiter

from pydantic import BaseModel, ConfigDict


logger = logging.getLogger(__name__)
router = APIRouter(tags=["鉴权与员工"])

STAFF_ROLES = {"staff", "cashier", "warehouse", "manager", "accountant"}

# 员工档案字段：接口读写共用，避免各处字段名漂移。
STAFF_PROFILE_FIELDS = (
    "full_name",
    "id_number",
    "phone",
    "email",
    "position",
    "department",
    "hire_date",
    "address",
    "emergency_contact_name",
    "emergency_contact_phone",
    "notes",
)


def _validate_staff_grants(
    actor: Actor,
    role: str,
    permissions: list[str],
    existing_permissions: tuple[str, ...] | list[str] = (),
) -> None:
    """管理员与普通管理者都只能发放可授权限；审计等保留权限不允许新授予。"""
    if role not in STAFF_ROLES:
        raise HTTPException(status_code=400, detail="Rol de empleado inválido")

    # 审计批次3 P4：admin 也不能发 "*" 或权限目录之外的字符串。
    for permission in permissions:
        if permission == "*" or permission not in ALL_PERMISSIONS:
            raise HTTPException(status_code=400, detail=f"Permiso inválido: {permission}")
        # 旧账号可能仍带 audit:view；允许原样保存以便下一次写入时清理，
        # 但不能把它新授予任何员工。
        if permission in RESERVED_PERMISSIONS and permission not in existing_permissions:
            raise HTTPException(status_code=400, detail=f"Permiso reservado: {permission}")

    if actor.role in ("super_admin", "admin"):
        return

    for permission in permissions:
        if permission in RESERVED_PERMISSIONS:
            continue
        if has_permission(actor, permission):
            continue
        implied = PERMISSION_IMPLICATIONS.get(permission)
        if implied and all(has_permission(actor, child) for child in implied):
            continue
        raise HTTPException(
            status_code=403,
            detail=f"No puede otorgar un permiso que no posee: {permission}",
        )


def _client_ip(request: Request) -> str:
    """取客户端 IP。"""
    if TRUST_PROXY:
        forwarded = request.headers.get("x-forwarded-for", "")
        if forwarded:
            return forwarded.split(",")[0].strip()
    return request.client.host if request.client else "unknown"


def _is_loopback_host(host: str) -> bool:
    value = (host or "").strip()
    if value == "localhost":
        return True
    try:
        return ipaddress.ip_address(value).is_loopback
    except ValueError:
        return False


def _is_local_setup_request(request: Request) -> bool:
    """首次初始化只允许真正从本机发起。

    反向代理会把远端请求的 ``request.client.host`` 变成 127.0.0.1；必须同时看
    原始 X-Forwarded-For，否则任何外网用户都能在未初始化时抢占超级管理员。
    直连时伪造 XFF 也会因为真实连接地址不是回环而被拒绝。
    """
    connection_host = request.client.host if request.client else ""
    if not _is_loopback_host(connection_host):
        return False
    forwarded = request.headers.get("x-forwarded-for", "")
    if forwarded:
        original_host = forwarded.split(",")[0].strip()
        return _is_loopback_host(original_host)
    return True


def _reject_if_locked(limiter, key: str) -> None:
    wait = limiter.retry_after(key)
    if wait > 0:
        raise HTTPException(
            status_code=429,
            detail=t("AUTH_RATE_LIMITED", wait=wait),
            headers={"Retry-After": str(wait)},
        )


def _write_auth_audit(
    session: Session,
    *,
    username: str,
    role: str,
    action: str,
    details: Union[str, AuditDetail],
    ip_address: str,
    best_effort: bool = False,
) -> None:
    """写认证类审计。失败事件 best_effort=True，审计故障不能把 401/429 变成 500。"""
    try:
        log_action(
            session=session,
            username=username,
            role=role,
            action=action,
            details=details,
            ip_address=ip_address,
        )
        if not IS_MIRROR:
            session.commit()
    except Exception:
        if not IS_MIRROR:
            session.rollback()
        if not best_effort:
            raise
        logger.exception("No se pudo escribir el evento de auditoría %s", action)


@router.post("/api/auth/login")
def login_user(
    payload: LoginPayload,
    request: Request,
    session: Session = Depends(get_session),
    auth_session: Session = Depends(get_auth_session),
):
    client_ip = _client_ip(request)
    attempted_username = (payload.username or "").strip()
    rate_key = f"{client_ip}|{attempted_username.lower()}"
    wait = login_limiter.retry_after(rate_key)
    if wait > 0:
        _write_auth_audit(
            session,
            username=attempted_username or "unknown",
            role="unknown",
            action="LOGIN_LOCKED",
            details=audit_detail(
                "Intento de inicio de sesión bloqueado temporalmente (espera {wait}s)",
                wait=wait,
            ),
            ip_address=client_ip,
            best_effort=True,
        )
        raise HTTPException(
            status_code=429,
            detail=t("AUTH_RATE_LIMITED", wait=wait),
            headers={"Retry-After": str(wait)},
        )

    # 镜像端的账号在独立 auth 库；业务库每 5 分钟被覆盖，不能从那里查人。
    db = auth_session if IS_MIRROR else session
    admin_candidate = db.exec(
        select(AdminUser).where(AdminUser.username == attempted_username)
    ).first()
    candidates = (admin_candidate,) if admin_candidate else (
        db.exec(select(StaffUser).where(StaffUser.username == attempted_username)).first(),
    )
    for user in candidates:
        if not user or not verify_password(payload.password, user.password_hash):
            continue

        if needs_rehash(user.password_hash):
            user.password_hash = hash_password(payload.password)
            db.add(user)
            db.commit()

        # 救场账号只允许在主机本机登录：它能绕过所有业务限制，
        # 一旦局域网内任何一台电脑都能用，等于把最高权限放到整张网上。
        if user.username == SUPERADMIN_USERNAME and not _is_local_setup_request(request):
            _write_auth_audit(
                session,
                username=user.username,
                role=user.role,
                action="LOGIN_SUPERADMIN_DENIED",
                details=audit_detail("Inicio de sesión de superadmin rechazado: solo permitido desde el equipo local"),
                ip_address=client_ip,
                best_effort=True,
            )
            raise HTTPException(
                status_code=403,
                detail=t("AUTH_SUPERADMIN_LOCAL_ONLY"),
            )

        login_limiter.reset(rate_key)
        _write_auth_audit(
            session,
            username=user.username,
            role=user.role,
            action="LOGIN_SUCCESS",
            details=audit_detail(
                "Inicio de sesión exitoso para el usuario: {username}",
                username=user.username,
            ),
            ip_address=client_ip,
            best_effort=True,
        )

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
            "access_token": create_access_token(
                user.username, user.role,
                token_version=getattr(user, "token_version", 0),
            ),
            "token_type": "bearer",
        }

    remaining = login_limiter.record_failure(rate_key)
    if remaining <= 0:
        failure_details = audit_detail(
            "Inicio de sesión fallido para el usuario: {username} (bloqueo temporal activado)",
            username=attempted_username or "unknown",
        )
    else:
        failure_details = audit_detail(
            "Inicio de sesión fallido para el usuario: {username}",
            username=attempted_username or "unknown",
        )
    _write_auth_audit(
        session,
        username=attempted_username or "unknown",
        role="unknown",
        action="LOGIN_FAILED",
        details=failure_details,
        ip_address=client_ip,
        best_effort=True,
    )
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


@router.post("/api/auth/logout")
def logout_user(
    request: Request,
    session: Session = Depends(get_session),
    actor: Actor = Depends(get_current_actor),
):
    """主动退出留痕；不递增 token_version，避免踢下线同一账号的其他端。"""
    _write_auth_audit(
        session,
        username=actor.username,
        role=actor.role,
        action="LOGOUT",
        details=audit_detail(
            "Cierre de sesión del usuario: {username}",
            username=actor.username,
        ),
        ip_address=_client_ip(request),
        best_effort=True,
    )
    return {"ok": True}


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
        _write_auth_audit(
            session,
            username="master_pin",
            role="unknown",
            action="RESET_ADMIN_PIN_FAILED",
            details=audit_detail("Intento de restablecimiento de administrador con PIN maestro incorrecto"),
            ip_address=_client_ip(request),
            best_effort=True,
        )
        raise HTTPException(status_code=403, detail=t("AUTH_MASTER_KEY_WRONG"))

    reset_pin_limiter.reset(rate_key)

    # 允许只重置指定管理员（例如 superadmin），不传时保持旧行为重置默认 admin。
    target_username = (payload.username or DEFAULT_ADMIN_USERNAME).strip() or DEFAULT_ADMIN_USERNAME
    next_password = payload.new_password or DEFAULT_ADMIN_PASSWORD
    if len(next_password) < 8:
        raise HTTPException(status_code=400, detail=t("PASSWORD_TOO_SHORT"))

    user = session.exec(select(AdminUser).where(AdminUser.username == target_username)).first()
    if user:
        user.password_hash = hash_password(next_password)
        user.token_version = (getattr(user, "token_version", 0) or 0) + 1
        session.add(user)
    elif target_username == DEFAULT_ADMIN_USERNAME:
        session.add(AdminUser(
            username=DEFAULT_ADMIN_USERNAME,
            password_hash=hash_password(next_password),
            role="super_admin",
        ))
    else:
        raise HTTPException(status_code=404, detail=t("USER_NOT_FOUND"))
    log_action(
        session=session,
        username="master_pin",
        role="system",
        action="RESET_ADMIN_PASSWORD",
        details=audit_detail(
            'Contraseña restablecida para el usuario: {target_username} (PIN maestro)',
            target_username=target_username,
        ),
        before={"password": "(sin cambios)"},
        after={"password": "(actualizada)"},
        ip_address=_client_ip(request),
    )
    session.commit()
    return {"status": "success", "message": "Contraseña restablecida correctamente"}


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


@router.get("/api/staff/role-templates")
def get_role_templates(
    actor: Actor = Depends(RequirePermission("users:manage")),
):
    """岗位预设权限（后端单一真源），前端新建员工时据此打勾。"""
    from app.services.role_templates import ROLE_TEMPLATES

    return {"data": ROLE_TEMPLATES}


@router.get("/api/staff")
def get_staff_list(
    actor: Actor = Depends(RequirePermission("users:manage")),
    session: Session = Depends(get_session),
):
    staffs = session.exec(select(StaffUser)).all()
    employees = {
        employee.user_id: employee
        for employee in session.exec(select(Employee)).all()
        if employee.user_id
    }
    result = []
    for s in staffs:
        try:
            perms = json.loads(s.permissions_json) if hasattr(s, "permissions_json") else []
        except Exception:
            perms = []
        row = {
            "id": s.id,
            "username": s.username,
            "role": s.role,
            "permissions": perms,
            "created_at": getattr(s, "created_at", ""),
        }
        # HR 真源是 Employee；没有关联员工时才回退旧 StaffUser 字段。
        profile_source = employees.get(s.id) or s
        for field in STAFF_PROFILE_FIELDS:
            row[field] = getattr(profile_source, field, None)
        result.append(row)
    return result


@router.post("/api/staff")
def create_staff(
    payload: CreateStaffPayload,
    actor: Actor = Depends(RequirePermission("users:manage")),
    session: Session = Depends(get_session),
):
    existing_staff = session.exec(select(StaffUser).where(StaffUser.username == payload.username)).first()
    existing_admin = session.exec(select(AdminUser).where(AdminUser.username == payload.username)).first()
    if existing_staff or existing_admin:
        raise HTTPException(status_code=400, detail=t("AUTH_STAFF_EXISTS"))

    if len(payload.password or "") < 8:
        raise HTTPException(status_code=400, detail=t("PASSWORD_TOO_SHORT"))

    permissions_list = getattr(payload, "permissions", []) or []
    _validate_staff_grants(actor, payload.role, permissions_list)
    
    new_staff = StaffUser(
        username=payload.username,
        password_hash=hash_password(payload.password),
        role=payload.role,
        permissions_json=json.dumps(permissions_list) if permissions_list else "[]",
        **{
            field: (getattr(payload, field, None) or None)
            for field in STAFF_PROFILE_FIELDS
        },
    )
    session.add(new_staff)
    session.flush()
    ensure_employee_for_user(session, new_staff)
    log_action(
        session=session, username=actor.username, role=getattr(actor, "role", "user"),
        action="CREATE_STAFF",
        details=audit_detail(
            'Nuevo empleado creado: {username}, rol: {role}',
            username=payload.username,
            role=payload.role,
        ),
        after={"role": payload.role, "permissions": permissions_list},
    )
    session.commit()
    session.refresh(new_staff)
    return {"status": "success", "message": "Empleado creado correctamente"}





class ChangePasswordPayload(BaseModel):
    old_password: str
    new_password: str

@router.delete("/api/staff/{staff_id}")
def delete_staff(
    staff_id: int,
    actor: Actor = Depends(RequirePermission("users:manage")),
    session: Session = Depends(get_session),
):
    """删除员工（仅限管理员）"""
    staff = session.get(StaffUser, staff_id)
    if not staff:
        raise HTTPException(status_code=404, detail=t("AUTH_STAFF_NOT_FOUND"))
    
    username = staff.username
    employee = session.exec(select(Employee).where(Employee.user_id == staff_id)).first()
    if employee:
        employee.user_id = None
        employee.updated_by = actor.username
        session.add(employee)
    session.delete(staff)
    log_action(
        session=session, username=actor.username, role=actor.role,
        action="DELETE_STAFF",
        details=audit_detail(
            'Empleado eliminado: {username} (ID: {staff_id})',
            username=username,
            staff_id=staff_id,
        ),
    )
    session.commit()
    return {"status": "success", "message": "Empleado eliminado correctamente"}


class UpdateStaffPayload(BaseModel):
    """员工账号更新入参：只接受账号字段；HR 档案字段留给下方专门的 400 提示。"""

    model_config = ConfigDict(extra="allow")

    username: Optional[str] = None  # 旧前端会回传，忽略（用户名不可改）
    role: Optional[str] = None
    permissions: Optional[list[str]] = None
    password: Optional[str] = None


@router.put("/api/staff/{staff_id}")
def update_staff(
    staff_id: int,
    payload: UpdateStaffPayload,
    actor: Actor = Depends(RequirePermission("users:manage")),
    session: Session = Depends(get_session),
):
    """更新员工的密码、角色或权限（仅限管理员）"""
    staff = session.get(StaffUser, staff_id)
    if not staff:
        raise HTTPException(status_code=404, detail=t("AUTH_STAFF_NOT_FOUND"))

    provided = set(payload.model_fields_set) | set(payload.model_extra or {})
    # HR 档案以 Employee 为唯一真源；这里不再接受档案字段，避免两处写入漂移。
    if any(field in provided for field in STAFF_PROFILE_FIELDS):
        raise HTTPException(
            status_code=400,
            detail="Los datos del empleado se gestionan en Nómina → Empleados",
        )
    unknown = provided - {"username", "role", "permissions", "password"} - set(STAFF_PROFILE_FIELDS)
    if unknown:
        raise HTTPException(
            status_code=400,
            detail=f"Campos no permitidos: {', '.join(sorted(unknown))}",
        )
    allowed_fields = {"role", "permissions", "password"}
    data = {field: getattr(payload, field) for field in allowed_fields if field in provided}

    next_role = data.get("role", staff.role)
    try:
        before_permissions = json.loads(staff.permissions_json or "[]")
    except Exception:
        before_permissions = []

    next_permissions = data.get("permissions", None)
    if next_permissions is None:
        next_permissions = before_permissions

    _validate_staff_grants(
        actor,
        next_role,
        next_permissions,
        existing_permissions=before_permissions,
    )

    # audit:view 已降级为保留码；旧账号下一次保存时顺手清掉，避免界面继续显示
    # 一个实际不生效的“审计权限”。
    next_permissions = [
        permission
        for permission in next_permissions
        if permission not in RESERVED_PERMISSIONS
    ]

    # 权限/角色变更必须留痕：审计里只说「修改了员工」等于没说。
    before_role = staff.role

    if "role" in data:
        staff.role = next_role

    if "permissions" in data:
        staff.permissions_json = json.dumps(next_permissions)

    # 只有当密码不为空时才更新密码
    if data.get("password"):
        if len(data["password"]) < 8:
            raise HTTPException(status_code=400, detail=t("PASSWORD_TOO_SHORT"))
        staff.password_hash = hash_password(data["password"])
        staff.token_version = (getattr(staff, "token_version", 0) or 0) + 1

    session.add(staff)
    before_snapshot = {
        "role": before_role,
        "permissions": before_permissions,
    }
    after_snapshot = {
        "role": staff.role,
        "permissions": next_permissions,
    }
    if data.get("password"):
        # 只记「改过」，绝不落明文或哈希。
        before_snapshot["password"] = "(sin cambios)"
        after_snapshot["password"] = "(actualizada)"
    changed_before, changed_after = diff_fields(before_snapshot, after_snapshot)
    log_action(
        session=session, username=actor.username, role=actor.role,
        action="UPDATE_STAFF",
        details=audit_detail(
            'Empleado modificado: {username} (ID: {staff_id})',
            username=staff.username,
            staff_id=staff_id,
        ),
        before=changed_before,
        after=changed_after,
    )
    session.commit()
    return {"status": "success", "message": "Empleado actualizado correctamente"}


@router.put("/api/auth/password")
def change_password(
    payload: ChangePasswordPayload,
    request: Request,
    session: Session = Depends(get_session),
    auth_session: Session = Depends(get_auth_session),
    actor: Actor = Depends(get_current_actor),
):
    # 查找当前用户（正确导入 AdminUser 和 StaffUser）
    from app.models import AdminUser, StaffUser, ALL_PERMISSIONS
    
    db = auth_session if IS_MIRROR else session
    user = db.exec(select(AdminUser).where(AdminUser.username == actor.username)).first()
    if not user:
        user = db.exec(select(StaffUser).where(StaffUser.username == actor.username)).first()
        
    if not user:
        raise HTTPException(status_code=404, detail=t("USER_NOT_FOUND"))
        
    if not verify_password(payload.old_password, user.password_hash):
        raise HTTPException(status_code=400, detail=t("CURRENT_PASSWORD_WRONG"))
        
    if len(payload.new_password) < 8:
        raise HTTPException(status_code=400, detail=t("PASSWORD_TOO_SHORT"))
        
    user.password_hash = hash_password(payload.new_password)
    user.token_version = (getattr(user, "token_version", 0) or 0) + 1
    db.add(user)
    log_action(
        session=db,
        username=actor.username,
        role=actor.role,
        action="CHANGE_PASSWORD",
        details=audit_detail('Contraseña de usuario actualizada'),
        before={"password": "(sin cambios)"},
        after={"password": "(actualizada)"},
        ip_address=_client_ip(request),
    )
    db.commit()
    
    return {"ok": True}


# 出厂/首装标记：存在即要求走 Setup，与库里已有几个账号无关。
# 安装器和 hard reset 都会写这个文件；Setup 成功后才删除。
SETUP_MARKER = setup_marker()


@router.get("/api/auth/setup-status")
def check_setup_status(session: Session = Depends(get_session)):
    """检查系统是否还需要首次初始化。

    判据：标记文件存在 → 必须 Setup（客户机首次装机就靠它，即使安装器
    已经预置了 superadmin 救场账号）；标记不存在时才回退到「库里没账号」。
    """
    from app.models import AdminUser
    if IS_MIRROR:
        # 镜像端没有本地 Setup 流程，账号由启动时的 TK_MIRROR_OWNER_* 创建。
        return {"setup_needed": False}
    if SETUP_MARKER.exists():
        return {"setup_needed": True}
    admin = session.exec(select(AdminUser)).first()
    return {"setup_needed": admin is None}

class SetupPayload(BaseModel):
    username: str
    password: str

@router.post("/api/auth/setup")
def setup_admin(payload: SetupPayload, request: Request, session: Session = Depends(get_session)):
    """首次初始化：创建超级管理员（仅限本机；有标记时可与 superadmin 并存）"""
    from app.models import AdminUser
    from app.security import hash_password

    if not _is_local_setup_request(request):
        raise HTTPException(
            status_code=403,
            detail="La inicialización solo está permitida desde el equipo local.",
        )

    username = (payload.username or "").strip()
    if not username:
        raise HTTPException(status_code=400, detail="El nombre de usuario es obligatorio.")

    # 用户名不能和已有账号重名（典型场景：客户把 superadmin 当成自己的号）。
    name_taken = (
        session.exec(select(AdminUser).where(AdminUser.username == username)).first()
        or session.exec(select(StaffUser).where(StaffUser.username == username)).first()
    )
    if name_taken:
        raise HTTPException(
            status_code=400,
            detail="Ese nombre de usuario ya existe. Elija otro.",
        )

    # 没有标记时维持旧语义：一旦初始化过就拒绝第二次。
    if not SETUP_MARKER.exists() and session.exec(select(AdminUser)).first():
        raise HTTPException(status_code=400, detail=t("AUTH_ALREADY_INITIALIZED"))

    if len(payload.password) < 8:
        raise HTTPException(status_code=400, detail=t("PASSWORD_TOO_SHORT"))

    admin = AdminUser(
        username=username,
        password_hash=hash_password(payload.password),
        role="super_admin"
    )
    session.add(admin)
    log_action(
        session=session,
        username=username,
        role="super_admin",
        action="SETUP_ADMIN",
        details=audit_detail('Administrador inicial creado: {username}', username=username),
        ip_address=_client_ip(request),
    )
    session.commit()

    # 首次 Setup 完成：删掉出厂重建标记，恢复正常启动流程（下次启动可再按 .env 兜底）
    try:
        SETUP_MARKER.unlink(missing_ok=True)
    except OSError:
        pass

    return {"status": "success", "message": "Administrador creado"}
