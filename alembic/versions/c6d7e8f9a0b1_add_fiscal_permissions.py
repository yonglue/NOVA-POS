"""给已有店长账号补齐税控配置与手工补票权限。

Revision ID: c6d7e8f9a0b1
Revises: b5a6c7d8e9f0
Create Date: 2026-11-30
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
import json

revision: str = "c6d7e8f9a0b1"
down_revision: Union[str, Sequence[str], None] = "b5a6c7d8e9f0"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """店长保留税控能力，但权限码从 users:manage/settings:manage 中显式拆出。"""
    bind = op.get_bind()
    staff = sa.table(
        "staffuser",
        sa.column("id", sa.Integer),
        sa.column("role", sa.String),
        sa.column("permissions_json", sa.Text),
    )
    rows = bind.execute(
        sa.select(staff.c.id, staff.c.permissions_json).where(
            staff.c.role == "manager"
        )
    ).all()
    for staff_id, raw in rows:
        try:
            permissions = json.loads(raw or "[]")
        except Exception:
            permissions = []
        if not isinstance(permissions, list):
            permissions = []
        changed = False
        for permission in ("fiscal:manage", "fiscal:manual", "fiscal:internal_sale"):
            if permission not in permissions:
                permissions.append(permission)
                changed = True
        if changed:
            bind.execute(
                staff.update()
                .where(staff.c.id == staff_id)
                .values(permissions_json=json.dumps(permissions, ensure_ascii=False))
            )


def downgrade() -> None:
    # 不自动回收权限：管理员可能已手动调整，降级删除会误伤。
    pass
