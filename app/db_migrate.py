"""Alembic 升级入口：统一处理「全新库 / 历史库 / 已纳管库」三种启动情况。

历史库（表是 create_all 建的、没有 alembic_version 记录）如果直接 upgrade，
会在 baseline 的 create_table 上失败。这里先 stamp 到 baseline 再增量迁移。
"""

from __future__ import annotations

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
    """只在「没有版本记录」且「核心表已存在」时打 baseline 标记。"""
    if _current_revision(engine):
        return False
    tables = set(inspect(engine).get_table_names())
    if "orders" not in tables or "autopart" not in tables:
        return False
    command.stamp(cfg, BASELINE_REVISION)
    return True


def _known_revisions(cfg: Config) -> set:
    from alembic.script import ScriptDirectory
    script = ScriptDirectory.from_config(cfg)
    return {rev.revision for rev in script.walk_revisions()}


def assert_known_revision(cfg: Config, engine) -> None:
    """当前库的版本号必须能在 alembic/versions 里找到。

    历史迁移曾被整体移到 alembic/versions.bak/ 并重建 baseline；
    如果某个库的 alembic_version 还停在旧链上，upgrade 只会报
    "Can't locate revision"，看不出该怎么办。这里提前给出可操作的提示。
    """
    current = _current_revision(engine)
    if not current or current in _known_revisions(cfg):
        return
    raise RuntimeError(
        "数据库当前迁移版本 %s 不在 alembic/versions 中"
        "（历史迁移可能被移到了 alembic/versions.bak/）。\n"
        "请先确认该库的表结构，然后二选一：\n"
        "  1) 确认无误后：alembic stamp 8d4738dec4d2 再启动；\n"
        "  2) 把 versions.bak 里对应 revision 的文件移回 alembic/versions/。\n"
        "在确认之前不要启动应用，避免带着不匹配的 schema 运行。" % current
    )


def upgrade_to_head(cfg: Config, engine) -> None:
    from alembic import command
    assert_known_revision(cfg, engine)
    if stamp_legacy_if_needed(cfg, engine):
        print("🩹 历史库无版本记录，已 stamp 到 baseline，继续增量迁移。")
    command.upgrade(cfg, "head")
