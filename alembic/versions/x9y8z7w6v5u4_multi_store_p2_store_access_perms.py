"""multi-store P2：员工门店授权回填权限（旧行 permissions_json=[] 继承账号权限）

Revision ID: x9y8z7w6v5u4
Revises: b0d1e2f3a4c5
Create Date: 2026-12-29
"""

from alembic import op

revision = "x9y8z7w6v5u4"
down_revision = "b0d1e2f3a4c5"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute(
        "UPDATE staff_store_access SET permissions_json = ("
        "SELECT staffuser.permissions_json FROM staffuser "
        "WHERE staffuser.id = staff_store_access.staff_id"
        ") WHERE permissions_json IS NULL OR permissions_json = '' OR permissions_json = '[]'"
    )


def downgrade() -> None:
    pass
