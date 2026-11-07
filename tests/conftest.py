import pytest
from fastapi.testclient import TestClient
from sqlalchemy import event
from sqlmodel import Session, SQLModel, create_engine

from app.main import app
from app.database import get_session
from app.deps import get_current_actor, Actor
from app import models  # noqa: F401  触发所有模型注册到 SQLModel.metadata


@pytest.fixture(name="session")
def session_fixture(tmp_path):
    """
    默认使用 SQLite（快、隔离好）。
    若设置了环境变量 TEST_DB_URL，则跑在真实的 PG 上（用于验证方言兼容性）。
    """
    import os
    test_db_url = os.getenv("TEST_DB_URL")

    if test_db_url:
        # PG 模式
        test_engine = create_engine(test_db_url)
        SQLModel.metadata.drop_all(test_engine) # 先清空
        SQLModel.metadata.create_all(test_engine)
    else:
        # SQLite 模式
        db_file = tmp_path / "test_erp.db"
        test_engine = create_engine(
            f"sqlite:///{db_file}",
            connect_args={"check_same_thread": False},
        )
        SQLModel.metadata.create_all(test_engine)

    try:
        with Session(test_engine) as session:
            yield session
    finally:
        SQLModel.metadata.drop_all(test_engine)
        test_engine.dispose()


@pytest.fixture(name="client")
def client_fixture(session: Session):
    def get_session_override():
        return session

    # 覆盖鉴权：直接返回拥有所有权限的 super_admin
    def get_actor_override():
        return Actor(username="test_bot", role="super_admin", permissions=["*"])

    app.dependency_overrides[get_session] = get_session_override
    app.dependency_overrides[get_current_actor] = get_actor_override

    client = TestClient(app)
    yield client
    app.dependency_overrides.clear()

# ────────────────────────── 并发测试专用 fixture ──────────────────────────
# 与上面的 session/client 不同：并发测试**不能**共享同一个 Session（否则
# SQLite 会把并发请求串行化，测不出竞态）。这里每次 HTTP 请求通过依赖注入
# 拿全新 Session，多线程调用 TestClient 时真正并发进入业务逻辑。
import pytest as _pytest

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
    db_file = tmp_path / "concurrent.db"
    engine = create_engine(
        f"sqlite:///{db_file}",
        connect_args={"check_same_thread": False, "timeout": 30},
    )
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
            yield session

    def _actor():
        return Actor(username="test_bot", role="super_admin", permissions=["*"])

    app.dependency_overrides[get_session] = _per_request_session
    app.dependency_overrides[get_current_actor] = _actor

    client = TestClient(app)
    try:
        yield client
    finally:
        app.dependency_overrides.clear()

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

    client = TestClient(app)
    try:
        yield client
    finally:
        app.dependency_overrides.clear()
