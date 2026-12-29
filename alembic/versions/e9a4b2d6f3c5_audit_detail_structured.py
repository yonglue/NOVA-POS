"""audit_detail_structured: 审计详情结构化模板 + 参数

Revision ID: e9a4b2d6f3c5
Revises: d8f3a1c5e2b4
Create Date: 2026-12-29

auditlog 新增 detail_template / detail_params_json（Nullable Text）：
写入存西语源模板与 JSON 参数，前端按当前语言渲染，details 保留西语渲染文本。
"""

import sqlalchemy as sa
from alembic import op

revision = "e9a4b2d6f3c5"
down_revision = "d8f3a1c5e2b4"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("auditlog", sa.Column("detail_template", sa.Text(), nullable=True))
    op.add_column("auditlog", sa.Column("detail_params_json", sa.Text(), nullable=True))


def downgrade() -> None:
    op.drop_column("auditlog", "detail_params_json")
    op.drop_column("auditlog", "detail_template")
