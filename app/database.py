"""数据库接入层：全项目唯一的 engine / Session / 依赖注入。"""

from sqlalchemy import event


from typing import Iterator
from app.config import DATABASE_URL, AUTO_CREATE_TABLES

from sqlmodel import Session, SQLModel, create_engine
from app.config import DATABASE_URL, SQLITE_ENFORCE_FK

# 全项目唯一引擎。SQLite 默认禁止跨线程复用连接，FastAPI 的线程池需要放开该限制。
engine = create_engine(
    DATABASE_URL,
    connect_args={},
)

# SQLite 默认不校验外键（PRAGMA foreign_keys=OFF）。迁移里已经把外键建好了，
# 但只有打开这个 PRAGMA 才会真正生效。默认关闭以保持既有行为。
if engine.dialect.name == "sqlite" and SQLITE_ENFORCE_FK:

    @event.listens_for(engine, "connect")
    def _enable_sqlite_foreign_keys(dbapi_connection, _connection_record):
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

SessionLocal = Session


def get_session() -> Iterator[Session]:
    """FastAPI 依赖：每个请求一个 Session，退出时自动关闭。"""
    with Session(engine) as session:
        yield session


def init_db() -> None:
    """按模型定义建表（已存在的表不会被改动）。

    🌟 新增或修改字段请用 Alembic，不再在此处写 ALTER TABLE。
    """
    # 必须在此处导入，确保所有 table=True 的模型都已注册到 SQLModel.metadata
    from app import models  # noqa: F401

    if not AUTO_CREATE_TABLES:
        print("⏭️  TK_AUTO_CREATE_TABLES=0，已跳过 create_all（表结构由 Alembic 管理）。")
        return

    SQLModel.metadata.create_all(engine)
    print("✅ 数据库表结构初始化完成 (由 SQLModel 接管)。")