import os

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import event
from sqlmodel import Session, SQLModel, create_engine

from app.main import app
from app.database import get_session
from app.deps import get_current_actor, Actor
from app import models  # noqa: F401  触发所有模型注册到 SQLModel.metadata

# 测试库的方言由这一个环境变量决定：
#   * 不设置   → 每个测试一个临时 SQLite 文件（本地快速反馈）
#   * TEST_DB_URL=postgresql+psycopg://... → 跑真实 PostgreSQL（CI 以此为准）
TEST_DB_URL = os.getenv("TEST_DB_URL")


def _build_engine(tmp_path, name: str):
    """按 TEST_DB_URL 决定测试引擎：PG 或临时 SQLite 文件。"""
    if TEST_DB_URL:
        return create_engine(TEST_DB_URL, pool_pre_ping=True)
    return create_engine(
        f"sqlite:///{tmp_path / (name + '.db')}",
        connect_args={"check_same_thread": False, "timeout": 30},
    )


@pytest.fixture(name="session")
def session_fixture(tmp_path):
    """每个测试一个干净的表结构。

    PG 模式下会先 drop_all —— 所以 TEST_DB_URL 必须指向**专用测试库**，
    绝不要指向开发库或生产库。
    """
    engine = _build_engine(tmp_path, "test_erp")
    if TEST_DB_URL:
        SQLModel.metadata.drop_all(engine)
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

    client = TestClient(app)
    yield client
    app.dependency_overrides.clear()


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
    engine = _build_engine(tmp_path, "concurrent")
    if engine.dialect.name == "sqlite":
        event.listen(engine, "connect", _sqlite_pg_compat)
    if TEST_DB_URL:
        SQLModel.metadata.drop_all(engine)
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
