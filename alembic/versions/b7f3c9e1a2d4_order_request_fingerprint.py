"""POS 订单幂等 payload 指纹。

Revision ID: b7f3c9e1a2d4
Revises: 9c1d2e3f4a5b
Create Date: 2026-12-01
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "b7f3c9e1a2d4"
down_revision: Union[str, Sequence[str], None] = "9c1d2e3f4a5b"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    bind = op.get_bind()
    columns = {column["name"] for column in sa.inspect(bind).get_columns("orders")}
    if "request_fingerprint" not in columns:
        op.add_column(
            "orders",
            sa.Column("request_fingerprint", sa.String(length=64), nullable=True),
        )


def downgrade() -> None:
    bind = op.get_bind()
    columns = {column["name"] for column in sa.inspect(bind).get_columns("orders")}
    if "request_fingerprint" in columns:
        op.drop_column("orders", "request_fingerprint")
