from logging.config import fileConfig

from sqlalchemy import engine_from_config
from sqlalchemy import pool
from sqlalchemy import create_engine  # 🌟 引入 create_engine

from alembic import context

# this is the Alembic Config object, which provides
# access to the values within the .ini file in use.
config = context.config

# Interpret the config file for Python logging.
# This line sets up loggers basically.
if config.config_file_name is not None:
    fileConfig(config.config_file_name)

# add your model's MetaData object here
# for 'autogenerate' support
import app.models
from app.models import SQLModel  # 引入你的 SQLModel 基类
from app.config import DATABASE_URL # 引入你的数据库地址
import app.fiscal.models  # noqa: F401  税控模型注册到 metadata

# 🌟 触发所有插件模型注册到 SQLModel.metadata（必须在 target_metadata 之前）
from app import plugins
plugins.install_models()

target_metadata = SQLModel.metadata


def _resolve_url() -> str:
    """允许 `alembic -x url=...` 覆盖数据库地址（测试/演练用）。

    未指定时回退到 app.config.DATABASE_URL —— 与原有行为完全一致。
    """
    x_args = context.get_x_argument(as_dictionary=True)
    return x_args.get("url") or DATABASE_URL


def run_migrations_offline() -> None:
    url = _resolve_url()
    context.configure(
        url=url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
    )
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    url = _resolve_url()
    connect_args = {"check_same_thread": False} if url.startswith("sqlite") else {}
    connectable = create_engine(url, connect_args=connect_args)

    with connectable.connect() as connection:
        context.configure(connection=connection, target_metadata=target_metadata)
        with context.begin_transaction():
            context.run_migrations()

if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()