"""数据库接入层：全项目唯一的 engine / Session / 依赖注入。"""
import logging

logger = logging.getLogger(__name__)

from sqlalchemy import event
from sqlalchemy import Float


from typing import Iterator
from app.config import DATABASE_URL, AUTO_CREATE_TABLES

from sqlmodel import Session, SQLModel, create_engine
from app.config import DATABASE_URL, SQLITE_ENFORCE_FK
from app.services.money import is_money_column, quantize_change_usd, quantize_money

# 全项目唯一引擎。SQLite 默认禁止跨线程复用连接，FastAPI 的线程池需要放开该限制。
_IS_SQLITE = DATABASE_URL.strip().lower().startswith("sqlite")
_engine_options: dict = {}
if _IS_SQLITE:
    _engine_options["connect_args"] = {"check_same_thread": False, "timeout": 30}
else:
    _engine_options.update(pool_pre_ping=True, pool_recycle=1800)
engine = create_engine(DATABASE_URL, **_engine_options)

# SQLite：默认不校验外键（PRAGMA foreign_keys=OFF）。迁移里已经把外键建好了，
# 但只有打开这个 PRAGMA 才会真正生效。默认关闭以保持既有行为。
if engine.dialect.name == "sqlite":
    @event.listens_for(engine, "connect")
    def _configure_sqlite(dbapi_connection, _connection_record):
        cursor = dbapi_connection.cursor()
        try:
            # 多连接写入时减少 database is locked；WAL 让读不阻塞写。
            cursor.execute("PRAGMA journal_mode=WAL")
            cursor.execute("PRAGMA busy_timeout=30000")
            if SQLITE_ENFORCE_FK:
                cursor.execute("PRAGMA foreign_keys=ON")
        except Exception as exc:
            logger.warning(f"SQLite PRAGMA 配置失败（继续使用默认值）: {exc}")
        finally:
            cursor.close()

SessionLocal = Session


@event.listens_for(Session, "before_flush")
def _quantize_money_fields(session, flush_context, instances):
    """Float 金额列入库前统一到 4 位小数，避免长期累计二进制尾差。"""
    seen: set[int] = set()
    for obj in list(session.new) + list(session.dirty):
        if id(obj) in seen:
            continue
        seen.add(id(obj))
        table = getattr(obj, "__table__", None)
        if table is None:
            continue
        for column in table.columns:
            if not isinstance(column.type, Float):
                continue
            if not is_money_column(column.name):
                continue
            value = getattr(obj, column.name, None)
            if isinstance(value, bool) or not isinstance(value, (int, float)):
                continue
            quantizer = quantize_change_usd if column.name == "change_usd" else quantize_money
            setattr(obj, column.name, quantizer(value))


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
        logger.info("⏭️  TK_AUTO_CREATE_TABLES=0，已跳过 create_all（表结构由 Alembic 管理）。")
        return

    SQLModel.metadata.create_all(engine)
    logger.info("✅ 数据库表结构初始化完成 (由 SQLModel 接管)。")
