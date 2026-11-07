"""change expense created_at to datetime (PostgreSQL only)

Revision ID: 39ae7a74192d
Revises: 24a553950624
Create Date: 2026-11-06 22:30:00.000000
"""
from typing import Sequence, Union

from alembic import op

revision: str = "39ae7a74192d"
down_revision: Union[str, Sequence[str], None] = "24a553950624"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    if op.get_bind().dialect.name != "postgresql":
        return
    op.execute(
        "ALTER TABLE expenses ALTER COLUMN created_at TYPE timestamp without time zone "
        "USING created_at::timestamp without time zone"
    )


def downgrade() -> None:
    if op.get_bind().dialect.name != "postgresql":
        return
    op.execute(
        "ALTER TABLE expenses ALTER COLUMN created_at TYPE varchar USING created_at::varchar"
    )
