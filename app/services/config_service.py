from sqlalchemy.dialects import postgresql as pg_dialect
from sqlalchemy.dialects import sqlite as sqlite_dialect
from sqlalchemy.exc import IntegrityError
from sqlmodel import Session, select

from app.config import IS_MIRROR
from app.models import SystemSettings
from app.database import engine

def read_system_settings(session: Session = None):
    """只读获取系统配置：不存在时返回 None，绝不插入/提交。

    打印、导出等“读多写少”的路径应使用本函数，避免并发时争抢
    system_settings(id=1) 造成 UNIQUE 约束冲突或把读操作变成写操作。
    """
    if session is not None:
        return session.get(SystemSettings, 1)
    with Session(engine) as new_session:
        return new_session.get(SystemSettings, 1)


CASH_CONTROL_MODES = ("simple", "strict")


def normalize_cash_control_mode(value) -> str:
    """把任意输入归一为合法模式；未知/空值一律回退 strict（保持强控）。"""
    mode = str(value or "").strip().lower()
    return mode if mode in CASH_CONTROL_MODES else "strict"


def get_cash_control_mode(session: Session = None) -> str:
    """当前收银管控模式（strict / simple）。

    读多写少且要在中间件、设备闸门等没有现成 session 的地方调用：
    - 传入 session 时复用（调用方通常在请求事务内）；
    - 不传时开一个只读短会话；
    - 表不存在/列未迁移/任何异常都回退 strict，绝不把站点打成 500。
    """
    try:
        if session is not None:
            settings = session.get(SystemSettings, 1)
        else:
            with Session(engine) as new_session:
                settings = new_session.get(SystemSettings, 1)
        return normalize_cash_control_mode(
            getattr(settings, "cash_control_mode", None) if settings else None
        )
    except Exception:
        return "strict"


def is_simple_cash_mode(session: Session = None) -> bool:
    return get_cash_control_mode(session) == "simple"


def get_client_credit_control_enabled(session: Session = None) -> bool:
    """当前客户账期与信用额度总开关（默认 True；异常/未迁移时回退 True）。"""
    try:
        if session is not None:
            settings = session.get(SystemSettings, 1)
        else:
            with Session(engine) as new_session:
                settings = new_session.get(SystemSettings, 1)
        if settings is None:
            return True
        value = getattr(settings, "client_credit_control_enabled", True)
        return True if value is None else bool(value)
    except Exception:
        return True


def _insert_default_settings(session: Session) -> bool:
    """幂等插入默认配置行，不提交当前事务；返回是否由本次插入。"""
    table = SystemSettings.__table__
    default = SystemSettings(id=1)
    values = {
        column.name: getattr(default, column.name)
        for column in table.columns
        if column.name != "id"
    }
    values["id"] = 1
    dialect = session.get_bind().dialect.name
    if dialect == "postgresql":
        stmt = pg_dialect.insert(table).values(**values).on_conflict_do_nothing(
            index_elements=["id"]
        )
    elif dialect == "sqlite":
        stmt = sqlite_dialect.insert(table).values(**values).on_conflict_do_nothing(
            index_elements=["id"]
        )
    else:
        if session.get(SystemSettings, 1) is None:
            session.add(default)
            session.flush()
            return True
        return False
    result = session.execute(stmt)
    session.flush()
    return bool(result.rowcount)


def _get_or_create_settings(session: Session) -> tuple[SystemSettings, bool]:
    settings = session.get(SystemSettings, 1)
    if settings:
        return settings, False
    if IS_MIRROR:
        # 镜像库只读，绝不能为读配置而补默认行。
        return SystemSettings(id=1), False
    created = _insert_default_settings(session)
    settings = session.get(SystemSettings, 1)
    if settings is None:
        settings = session.exec(
            select(SystemSettings).where(SystemSettings.id == 1)
        ).first()
    if settings is None:
        raise IntegrityError("SystemSettings default row unavailable", None, None)
    return settings, created


def get_system_settings(session: Session = None) -> SystemSettings:
    """获取系统配置，如果没有则初始化默认配置（单行表）。

    首次初始化可能被多个请求同时触发：插入方在 UNIQUE(id=1) 上竞争，
    输的一方不抛 500；且绝不在外部传入事务中 commit，避免提前释放业务锁。
    """
    if session is not None:
        settings, _created = _get_or_create_settings(session)
        return settings
    with Session(engine) as new_session:
        settings, created = _get_or_create_settings(new_session)
        if created:
            new_session.commit()
            new_session.refresh(settings)
        return settings