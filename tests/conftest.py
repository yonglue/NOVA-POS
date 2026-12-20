import os

# IGTF 由服务端权威计算；测试默认按 0% 计，避免历史夹具被迫改动。
# 专门的 IGTF 测试会 monkeypatch 回 3%。
os.environ["TK_IGTF_RATE"] = "0"

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import event, text
from sqlmodel import Session, SQLModel, create_engine

from app.main import app
from app.database import get_session
from app.deps import get_current_actor, Actor
from app import models  # noqa: F401  触发所有模型注册到 SQLModel.metadata

# 测试库的方言由这一个环境变量决定：
#   * 不设置   → 每个测试一个临时 SQLite 文件（本地快速反馈）
#   * TEST_DB_URL=postgresql+psycopg://... → 跑真实 PostgreSQL（CI 以此为准）
TEST_DB_URL = os.getenv("TEST_DB_URL")


@pytest.fixture(autouse=True)
def _reset_public_rate_limiters():
    """公开接口的新增限流器是进程级状态；每个测试前清空，避免用例间互相污染。"""
    from app.routers.devices import device_enroll_limiter
    from app.routers.fiscal_terminals import fiscal_agent_register_limiter

    device_enroll_limiter.clear()
    fiscal_agent_register_limiter.clear()
    yield
    device_enroll_limiter.clear()
    fiscal_agent_register_limiter.clear()


@pytest.fixture(autouse=True)
def _isolate_fx_network(monkeypatch):
    """隔离测试中的 BCV 外网请求，默认提供稳定汇率。

    专门验证断网/异常/自定义汇率的测试可局部 monkeypatch
    ``app.services.fx.fetch_official_rate`` 覆盖；直接测试
    ``app.services.bcv.fetch_official_rate`` 本身不受影响。
    """
    monkeypatch.setattr("app.services.fx.fetch_official_rate", lambda: 100.0)


def _build_engine(tmp_path, name: str):
    """按 TEST_DB_URL 决定测试引擎：PG 或临时 SQLite 文件。"""
    if TEST_DB_URL:
        return create_engine(TEST_DB_URL, pool_pre_ping=True)
    return create_engine(
        f"sqlite:///{tmp_path / (name + '.db')}",
        connect_args={"check_same_thread": False, "timeout": 30},
    )


_pg_engine = None
_pg_migrated = False


def _get_pg_engine():
    """会话级 PG 引擎：迁移只跑一次，全测试共享。"""
    global _pg_engine, _pg_migrated
    if _pg_engine is None:
        _pg_engine = create_engine(TEST_DB_URL, pool_pre_ping=True)
    if not _pg_migrated:
        _run_migrations(TEST_DB_URL)
        _truncate_all(_pg_engine)
        _pg_migrated = True
    return _pg_engine


def _run_migrations(url: str) -> None:
    """用 alembic 迁移建库（而非 create_all），确保测试跑的是迁移产物。"""
    from types import SimpleNamespace
    from alembic import command
    from alembic.config import Config

    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    cfg = Config(os.path.join(root, "alembic.ini"))
    cfg.cmd_opts = SimpleNamespace(x=[f"url={url}"])
    command.upgrade(cfg, "head")


def _truncate_all(engine) -> None:
    """PG 模式清场：TRUNCATE 所有业务表（保留 alembic_version）。"""
    names = ", ".join(f'"{t.name}"' for t in SQLModel.metadata.sorted_tables)
    with engine.begin() as conn:
        conn.execute(text(f"TRUNCATE {names} RESTART IDENTITY CASCADE"))


@pytest.fixture(name="session")
def session_fixture(tmp_path):
    """每个测试一个干净的表结构。

    PG 模式：会话级跑一次 alembic upgrade head 建库，每测试 TRUNCATE 清场。
    SQLite 模式：每测试临时文件 + create_all，保持原有快速路径。
    TEST_DB_URL 必须指向**专用测试库**，绝不要指向开发库或生产库。
    """
    if TEST_DB_URL:
        engine = _get_pg_engine()
        try:
            with Session(engine) as session:
                yield session
        finally:
            _truncate_all(engine)
    else:
        engine = _build_engine(tmp_path, "test_erp")
        SQLModel.metadata.create_all(engine)
        try:
            with Session(engine) as session:
                yield session
        finally:
            SQLModel.metadata.drop_all(engine)
            engine.dispose()


@pytest.fixture(name="client")
def client_fixture(session: Session):
    def get_session_override():
        return session

    # 覆盖鉴权：直接返回拥有所有权限的 super_admin
    def get_actor_override():
        return Actor(username="test_bot", role="super_admin", permissions=["*"])

    app.dependency_overrides[get_session] = get_session_override
    app.dependency_overrides[get_current_actor] = get_actor_override
    # 终端中间件会用独立 session 解析 pos_device；测试里必须指向测试库，
    # 不能用生产 engine，也不能复用请求线程里的同一个 Session。
    app.state.device_session_factory = lambda: Session(session.get_bind())

    client = TestClient(app)
    try:
        yield client
    finally:
        # TestClient 不 close 时，挂起的 yield 依赖可能把请求 Session 的
        # idle-in-transaction 留在连接池里，PG 下会卡住下一次 TRUNCATE 清场。
        client.close()
        app.dependency_overrides.clear()
        app.state.device_session_factory = None


# ────────────────────────── 并发测试专用 fixture ──────────────────────────
# 与上面的 session/client 不同：并发测试**不能**共享同一个 Session（否则
# SQLite 会把并发请求串行化，测不出竞态）。这里每次 HTTP 请求通过依赖注入
# 拿全新 Session，多线程调用 TestClient 时真正并发进入业务逻辑。
# PG 模式下这些用例会真正跑在 PostgreSQL 的行锁/事务语义上。


def _sqlite_pg_compat(dbapi_conn, _):
    """给 SQLite 补上 PostgreSQL 的 GREATEST / LEAST（忽略 None）"""
    dbapi_conn.create_function(
        "greatest", -1,
        lambda *args: max((a for a in args if a is not None), default=None),
    )
    dbapi_conn.create_function(
        "least", -1,
        lambda *args: min((a for a in args if a is not None), default=None),
    )


@pytest.fixture(name="concurrent_engine")
def concurrent_engine_fixture(tmp_path):
    if TEST_DB_URL:
        engine = _get_pg_engine()
        _truncate_all(engine)
        try:
            yield engine
        finally:
            _truncate_all(engine)
    else:
        engine = _build_engine(tmp_path, "concurrent")
        if engine.dialect.name == "sqlite":
            event.listen(engine, "connect", _sqlite_pg_compat)
        SQLModel.metadata.create_all(engine)
        try:
            yield engine
        finally:
            SQLModel.metadata.drop_all(engine)
            engine.dispose()


@pytest.fixture(name="concurrent_client")
def concurrent_client_fixture(concurrent_engine):
    def _per_request_session():
        with Session(concurrent_engine) as session:
            try:
                yield session
            finally:
                session.rollback()

    def _actor():
        return Actor(username="test_bot", role="super_admin", permissions=["*"])

    app.dependency_overrides[get_session] = _per_request_session
    app.dependency_overrides[get_current_actor] = _actor
    app.state.device_session_factory = lambda: Session(concurrent_engine)

    client = TestClient(app)
    try:
        yield client
    finally:
        client.close()
        app.dependency_overrides.clear()
        app.state.device_session_factory = None


# ────────────────────────── 真鉴权 fixture ──────────────────────────
# 与 client / concurrent_client 不同：**不** override get_current_actor，
# 让真实的鉴权链路（JWT 解码 → 查库 → token_version 比对 → Actor）执行。
# 用于覆盖 app/deps.py 的 get_current_actor。
@pytest.fixture(name="real_auth_client")
def real_auth_client_fixture(session):
    def get_session_override():
        return session

    app.dependency_overrides[get_session] = get_session_override
    app.dependency_overrides.pop(get_current_actor, None)
    app.state.device_session_factory = lambda: Session(session.get_bind())

    client = TestClient(app)
    try:
        yield client
    finally:
        client.close()
        app.dependency_overrides.clear()
        app.state.device_session_factory = None
