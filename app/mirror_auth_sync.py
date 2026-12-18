"""把门店业务库里的账号同步到云端镜像的独立认证库。

镜像业务库每 5 分钟会被门店快照整库替换，因此店铺里新建/改密码的员工
不能只留在业务库里；API 每次随快照重启时，把 AdminUser / StaffUser 同步到
auth.db，登录与 token 校验就能立刻识别这些账号。

云端老板账号（默认 admin）是云端独立凭据，始终由 ensure_mirror_owner 管理，
这里不覆盖、也不删除它。
"""

from __future__ import annotations

import os

from sqlmodel import Session, select

from app.models import AdminUser, StaffUser


def _as_int(value) -> int:
    try:
        return int(value or 0)
    except (TypeError, ValueError):
        return 0


def _clean_username(value) -> str:
    return str(value or "").strip()


def sync_accounts_from_business_db(
    source_engine=None,
    target_engine=None,
    owner_username: str | None = None,
) -> dict:
    """把 source 业务库的账号 upsert 到 target 独立认证库。

    返回计数供启动日志与测试断言；不打印密码或哈希。
    """
    if source_engine is None:
        from app.database import engine as source_engine
    if target_engine is None:
        from app.auth_database import auth_engine as target_engine
    if owner_username is None:
        from app.config import DEFAULT_ADMIN_USERNAME

        owner_username = (
            os.getenv("TK_MIRROR_OWNER_USER", DEFAULT_ADMIN_USERNAME).strip() or "admin"
        )
    owner_username = _clean_username(owner_username)

    stats = {
        "admins_added": 0,
        "admins_updated": 0,
        "admins_removed": 0,
        "staff_added": 0,
        "staff_updated": 0,
        "staff_removed": 0,
    }

    with Session(source_engine) as source, Session(target_engine) as target:
        desired_admins: dict[str, AdminUser] = {}
        for row in source.exec(select(AdminUser)).all():
            name = _clean_username(row.username)
            if not name or name == owner_username:
                continue
            desired_admins[name] = row

        desired_staff: dict[str, StaffUser] = {}
        for row in source.exec(select(StaffUser)).all():
            name = _clean_username(row.username)
            if not name or name == owner_username:
                continue
            # 同名同时存在时登录逻辑优先 AdminUser，这里保持同一优先级。
            if name in desired_admins:
                continue
            desired_staff[name] = row

        existing_admins = {
            _clean_username(row.username): row
            for row in target.exec(select(AdminUser)).all()
        }
        existing_staff = {
            _clean_username(row.username): row
            for row in target.exec(select(StaffUser)).all()
        }

        # 先删除云端多余/已删除账号；云端老板账号永远跳过。
        for name, row in existing_staff.items():
            if name not in desired_staff:
                target.delete(row)
                stats["staff_removed"] += 1
        for name, row in existing_admins.items():
            if name == owner_username:
                continue
            if name not in desired_admins:
                target.delete(row)
                stats["admins_removed"] += 1

        for name, src in desired_admins.items():
            dst = existing_admins.get(name)
            if dst is not None:
                changed = False
                if dst.password_hash != src.password_hash:
                    dst.password_hash = src.password_hash
                    changed = True
                role = src.role or "admin"
                if dst.role != role:
                    dst.role = role
                    changed = True
                tv = _as_int(src.token_version)
                if _as_int(dst.token_version) != tv:
                    dst.token_version = tv
                    changed = True
                if changed:
                    target.add(dst)
                    stats["admins_updated"] += 1
            else:
                target.add(
                    AdminUser(
                        username=name,
                        password_hash=src.password_hash,
                        role=src.role or "admin",
                        token_version=_as_int(src.token_version),
                    )
                )
                stats["admins_added"] += 1

        for name, src in desired_staff.items():
            dst = existing_staff.get(name)
            if dst is not None:
                changed = False
                if dst.password_hash != src.password_hash:
                    dst.password_hash = src.password_hash
                    changed = True
                role = src.role or "staff"
                if dst.role != role:
                    dst.role = role
                    changed = True
                permissions_json = src.permissions_json or "[]"
                if dst.permissions_json != permissions_json:
                    dst.permissions_json = permissions_json
                    changed = True
                tv = _as_int(src.token_version)
                if _as_int(dst.token_version) != tv:
                    dst.token_version = tv
                    changed = True
                if changed:
                    target.add(dst)
                    stats["staff_updated"] += 1
            else:
                target.add(
                    StaffUser(
                        username=name,
                        password_hash=src.password_hash,
                        role=src.role or "staff",
                        permissions_json=src.permissions_json or "[]",
                        token_version=_as_int(src.token_version),
                    )
                )
                stats["staff_added"] += 1

        target.commit()

    return stats