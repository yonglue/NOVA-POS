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

def stamp_legacy_if_needed(cfg: Config, engine) -> bool:
    from alembic import command
    if _current_revision(engine):
        return False
    tables = set(inspect(engine).get_table_names())
    if "orders" not in tables or "products" not in tables:
        return False
        
    # 如果存在最新表，说明是用最新模型 create_all 出来的，直接 stamp 到 head
    if "units" in tables and "categories" in tables:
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
