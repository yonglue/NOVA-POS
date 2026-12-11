from sqlalchemy.exc import IntegrityError
from sqlmodel import Session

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


def get_system_settings(session: Session = None) -> SystemSettings:
    """获取系统配置，如果没有则初始化默认配置（单行表）。

    首次初始化可能被多个请求同时触发：插入方在 UNIQUE(id=1) 上竞争，
    输的一方回滚后重新读取赢家写入的行，而不是把 500 抛给业务接口。
    """
    if session is not None:
        settings = session.get(SystemSettings, 1)
        if not settings:
            if IS_MIRROR:
                # 镜像库只读，绝不能为读配置而补默认行。
                return SystemSettings(id=1)
            settings = SystemSettings(id=1)
            session.add(settings)
            try:
                session.commit()
                session.refresh(settings)
            except IntegrityError:
                session.rollback()
                settings = session.get(SystemSettings, 1)
                if settings is None:
                    raise
        return settings
    else:
        with Session(engine) as new_session:
            return get_system_settings(new_session)