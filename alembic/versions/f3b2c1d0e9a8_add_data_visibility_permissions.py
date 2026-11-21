"""给已有店长/会计账号补齐成本与利润字段权限。

Revision ID: f3b2c1d0e9a8
Revises: d7a2f4c9e6b1
Create Date: 2026-11-20
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
import json

revision: str = "f3b2c1d0e9a8"
down_revision: Union[str, Sequence[str], None] = "d7a2f4c9e6b1"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    bind = op.get_bind()
    staff = sa.table(
        "staffuser",
        sa.column("id", sa.Integer),
        sa.column("role", sa.String),
        sa.column("permissions_json", sa.Text),
    )
    rows = bind.execute(
        sa.select(staff.c.id, staff.c.role, staff.c.permissions_json).where(
            staff.c.role.in_(["manager", "accountant"])
        )
    ).all()
    for staff_id, role, raw in rows:
        try:
            permissions = json.loads(raw or "[]")
        except Exception:
            permissions = []
        if not isinstance(permissions, list):
            permissions = []
        changed = False
        for permission in ("data:cost_view", "data:profit_view"):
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
    # 不自动回收权限：管理员可能在升级后手动调整过账号，降级时删除会误伤。
    pass
