"""库存/盘点写操作幂等表。

Revision ID: 9c1d2e3f4a5b
Revises: e8f9a0b1c2d3
Create Date: 2026-12-01
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "9c1d2e3f4a5b"
down_revision: Union[str, Sequence[str], None] = ("e8f9a0b1c2d3", "f9a0b1c2d3e4")
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    bind = op.get_bind()
    if bind.dialect.has_table(bind, "operation_requests"):
        return
    op.create_table(
        "operation_requests",
        sa.Column("key", sa.String(length=96), primary_key=True),
        sa.Column("operation", sa.String(length=48), nullable=False),
        sa.Column("payload_hash", sa.String(length=64), nullable=False),
        sa.Column("result_json", sa.Text(), nullable=False, server_default="{}"),
        sa.Column("created_at", sa.DateTime(), nullable=False),
    )
    op.create_index("ix_operation_requests_operation", "operation_requests", ["operation"])


def downgrade() -> None:
    op.drop_index("ix_operation_requests_operation", table_name="operation_requests")
    op.drop_table("operation_requests")
