"""grant shift:manage to existing manager accounts

新权限 shift:manage 用于后台代管收银员钱箱；已有经理账号历史上只有
shift:report，升级时补上 shift:manage。只处理 role=manager，不动会计/只读账号。

Revision ID: c1d2e3f4a5b6
Revises: a8b9c0d1e2f3
Create Date: 2026-11-22
"""
import json
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "c1d2e3f4a5b6"
down_revision: Union[str, Sequence[str], None] = "a8b9c0d1e2f3"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    conn = op.get_bind()
    rows = conn.execute(
        sa.text("select id, permissions_json from staffuser where role = 'manager'")
    ).fetchall()
    for row_id, raw in rows:
        try:
            permissions = json.loads(raw) if raw else []
        except (TypeError, ValueError):
            continue
        if not isinstance(permissions, list) or "shift:manage" in permissions:
            continue
        permissions.append("shift:manage")
        conn.execute(
            sa.text("update staffuser set permissions_json = :permissions where id = :id"),
            {"permissions": json.dumps(permissions, ensure_ascii=False), "id": row_id},
        )


def downgrade() -> None:
    # 回滚到没有 shift:manage 的版本时，收回本迁移授予经理的该权限。
    # 只动 role=manager 的 permissions_json，其他权限原样保留。
    conn = op.get_bind()
    rows = conn.execute(
        sa.text("select id, permissions_json from staffuser where role = 'manager'")
    ).fetchall()
    for row_id, raw in rows:
        try:
            permissions = json.loads(raw) if raw else []
        except (TypeError, ValueError):
            continue
        if not isinstance(permissions, list) or "shift:manage" not in permissions:
            continue
        permissions = [permission for permission in permissions if permission != "shift:manage"]
        conn.execute(
            sa.text("update staffuser set permissions_json = :permissions where id = :id"),
            {"permissions": json.dumps(permissions, ensure_ascii=False), "id": row_id},
        )
