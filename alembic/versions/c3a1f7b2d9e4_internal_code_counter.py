"""内部编码改为公司级自动序号。

Revision ID: c3a1f7b2d9e4
Revises: a6b7c8d9e0f1
Create Date: 2026-12-08
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "c3a1f7b2d9e4"
down_revision: Union[str, Sequence[str], None] = "a6b7c8d9e0f1"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "internal_code_counter",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "next_value", sa.Integer(), nullable=False, server_default=sa.text("1")
        ),
    )

    conn = op.get_bind()
    rows = conn.execute(
        sa.text("SELECT id, internal_code FROM products ORDER BY id")
    ).fetchall()

    used_numbers = {
        int(str(code).strip())
        for _, code in rows
        if code is not None and str(code).strip().isdigit()
    }
    next_value = max(used_numbers, default=0) + 1

    for product_id, code in rows:
        if code is not None and str(code).strip():
            continue
        conn.execute(
            sa.text("UPDATE products SET internal_code = :code WHERE id = :id"),
            {"code": str(next_value), "id": product_id},
        )
        next_value += 1

    conn.execute(
        sa.text(
            "INSERT INTO internal_code_counter (id, next_value) "
            "VALUES (1, :next_value)"
        ),
        {"next_value": next_value},
    )


def downgrade() -> None:
    op.drop_table("internal_code_counter")
