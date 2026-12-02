"""给已有店长/会计账号补齐全店销售历史、客户 PII 与审计权限。

Revision ID: e8f9a0b1c2d3
Revises: c6d7e8f9a0b1
Create Date: 2026-11-30
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
import json

revision: str = "e8f9a0b1c2d3"
down_revision: Union[str, Sequence[str], None] = "c6d7e8f9a0b1"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """新权限码默认不收回旧账号能力：按岗位补齐一次。"""
    bind = op.get_bind()
    staff = sa.table(
        "staffuser",
        sa.column("id", sa.Integer),
        sa.column("role", sa.String),
        sa.column("permissions_json", sa.Text),
    )
    grants = {
        "manager": ("sales:history_all", "clients:pii", "audit:view"),
        "accountant": ("sales:history_all", "clients:pii"),
    }
    for role, permissions_to_add in grants.items():
        rows = bind.execute(
            sa.select(staff.c.id, staff.c.permissions_json).where(staff.c.role == role)
        ).all()
        for staff_id, raw in rows:
            try:
                permissions = json.loads(raw or "[]")
            except Exception:
                permissions = []
            if not isinstance(permissions, list):
                permissions = []
            changed = False
            for permission in permissions_to_add:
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
