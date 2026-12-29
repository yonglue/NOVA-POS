"""Alembic 升级入口：统一处理「全新库 / 历史库 / 已纳管库」三种启动情况。"""
from __future__ import annotations

import logging

logger = logging.getLogger(__name__)

import os
from sqlalchemy import inspect

BASELINE_REVISION = "8d4738dec4d2"

def make_alembic_config(project_root: str) -> Config:
    from alembic.config import Config
    return Config(os.path.join(project_root, "alembic.ini"))

def _current_revision(engine):
    insp = inspect(engine)
    if "alembic_version" not in insp.get_table_names():
        return None
    with engine.connect() as conn:
        row = conn.exec_driver_sql("SELECT version_num FROM alembic_version").first()
    return row[0] if row else None


def _metadata_matches(engine) -> bool:
    """检查 SQLite/PG 的无版本旧库是否与当前 SQLModel 元数据完全一致。

    只把「表、列、索引都与当前模型一致」的 create_all 新库认作最新库，
    避免仅凭 units/categories 两张表就 stamp(head) 跳过一百多个迁移。
    """
    from sqlmodel import SQLModel
    from app import models as _models  # noqa: F401  确保主模型已注册到元数据
    from app import plugins

    plugins.install_models()
    # 部分业务表（fiscal_* / tax_book_*）只会在 app.main 的路由导入链中被登记；
    # 启动时 main 已加载，但独立调用 upgrade_to_head 的脚本也要拿到同一份完整元数据。
    try:
        import app.main as _main  # noqa: F401
    except Exception:
        pass
    md = SQLModel.metadata
    insp = inspect(engine)
    tables = set(insp.get_table_names()) - {"alembic_version"}
    if tables != set(md.tables):
        return False
    for name, table in md.tables.items():
        have_cols = {c["name"] for c in insp.get_columns(name)}
        want_cols = {c.name for c in table.columns}
        if have_cols != want_cols:
            return False
        have_idx = {i["name"] for i in insp.get_indexes(name) if i.get("name")}
        want_idx = {i.name for i in table.indexes if i.name}
        if not want_idx.issubset(have_idx):
            return False
    return True

def stamp_legacy_if_needed(cfg: Config, engine) -> bool:
    from alembic import command
    if _current_revision(engine):
        return False
    tables = set(inspect(engine).get_table_names())
    if "orders" not in tables or "products" not in tables:
        return False
        
    # 如果存在最新表，说明是用最新模型 create_all 出来的，直接 stamp 到 head。
    # 但只有表/列/索引指纹与当前模型完全一致才允许，否则拒绝静默跳过迁移。
    if "units" in tables and "categories" in tables:
        if not _metadata_matches(engine):
            raise RuntimeError(
                "数据库没有 alembic_version，但已有 units/categories 表且结构与当前模型"
                "不一致。为避免跳过迁移，已拒绝直接 stamp 到 head。请先备份数据库，"
                "核对表结构后用 alembic stamp <实际版本> 处理。"
            )
        command.stamp(cfg, "head")
        logger.info("检测到最新表结构，已直接 stamp 到 head，跳过冗余迁移。")
        return True

    command.stamp(cfg, BASELINE_REVISION)
    logger.info("历史库无版本记录，已 stamp 到 baseline，继续增量迁移。")
    return True

def _known_revisions(cfg: Config) -> set:
    from alembic.script import ScriptDirectory
    script = ScriptDirectory.from_config(cfg)
    return {rev.revision for rev in script.walk_revisions()}

def assert_known_revision(cfg: Config, engine) -> None:
    current = _current_revision(engine)
    if not current or current in _known_revisions(cfg):
        return
    raise RuntimeError(
        "数据库当前迁移版本 %s 不在 alembic/versions 中。\n"
        "请先确认该库的表结构，然后二选一：\n"
        "  1) 确认无误后：alembic stamp 8d4738dec4d2 再启动；\n"
        "  2) 把 versions.bak 里对应 revision 的文件移回 alembic/versions/。" % current
    )

def upgrade_to_head(cfg: Config, engine) -> None:
    from alembic import command
    assert_known_revision(cfg, engine)
    if stamp_legacy_if_needed(cfg, engine):
        pass
    command.upgrade(cfg, "head")
