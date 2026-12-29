"""云端镜像端的独立认证/审计库。

镜像业务库每 5 分钟会被整库替换一次，账号、会话和审计绝不能放在里面。
这里单独建一个 engine，只创建 AdminUser / StaffUser / AuditLog 三张表；
本地模式仍沿用原来的业务库，不受影响。
"""
from __future__ import annotations

import logging

logger = logging.getLogger(__name__)


import os
from pathlib import Path
from typing import Iterator

from sqlalchemy import event
from sqlmodel import Session, create_engine, select

from app.config import AUTH_DATABASE_URL


def _connect_args() -> dict:
    if AUTH_DATABASE_URL.startswith("sqlite"):
        return {"check_same_thread": False, "timeout": 30}
    return {}


auth_engine = create_engine(AUTH_DATABASE_URL, connect_args=_connect_args())


if AUTH_DATABASE_URL.startswith("sqlite"):

    @event.listens_for(auth_engine, "connect")
    def _sqlite_auth_pragmas(dbapi_connection, _connection_record):
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA journal_mode=WAL")
        cursor.execute("PRAGMA busy_timeout=30000")
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()


def _ensure_sqlite_parent() -> None:
    """sqlite:///absolute/path 时确保父目录存在。"""
    if not AUTH_DATABASE_URL.startswith("sqlite:///"):
        return
    raw = AUTH_DATABASE_URL[len("sqlite:///") :]
    if raw.startswith("/"):
        Path(raw).parent.mkdir(parents=True, exist_ok=True)


def get_auth_session() -> Iterator[Session | None]:
    # 本地模式不碰 auth 库：依赖仍可注入，但返回 None，调用方回退业务 session。
    from app.config import IS_MIRROR

    if not IS_MIRROR:
        yield None
        return
    with Session(auth_engine) as session:
        yield session


def init_auth_db() -> None:
    """只建认证/审计需要的三张表，绝不 create_all 整库。"""
    from app.models import AdminUser, AuditLog, StaffUser

    _ensure_sqlite_parent()
    for model in (AdminUser, StaffUser, AuditLog):
        model.__table__.create(auth_engine, checkfirst=True)


def ensure_mirror_owner() -> str:
    """镜像端首次启动时创建一个老板账号；已存在则不覆盖密码。"""
    from app.config import (
        ADMIN_PASSWORD_IS_EXPLICIT,
        DEFAULT_ADMIN_PASSWORD,
        DEFAULT_ADMIN_USERNAME,
    )
    from app.models import AdminUser
    from app.security import hash_password

    username = os.getenv("TK_MIRROR_OWNER_USER", DEFAULT_ADMIN_USERNAME).strip() or "admin"
    password = os.getenv("TK_MIRROR_OWNER_PASSWORD", "").strip()
    if not password:
        if not ADMIN_PASSWORD_IS_EXPLICIT:
            raise RuntimeError(
                "mirror 模式必须设置 TK_MIRROR_OWNER_PASSWORD（云端老板账号密码），"
                "不能使用自动生成的临时密码。"
            )
        password = DEFAULT_ADMIN_PASSWORD

    with Session(auth_engine) as session:
        existing = session.exec(
            select(AdminUser).where(AdminUser.username == username)
        ).first()
        if existing is not None:
            return username
        if len(password) < 8:
            raise RuntimeError("TK_MIRROR_OWNER_PASSWORD 至少 8 位")
        session.add(
            AdminUser(
                username=username,
                password_hash=hash_password(password),
                role="admin",
            )
        )
        session.commit()
    logger.info(f"🔐 镜像端已创建老板账号 {username!r}（只读查看用）")
    return username
