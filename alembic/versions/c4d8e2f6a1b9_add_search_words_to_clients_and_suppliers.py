"""add search_words to client and suppliers

Revision ID: c4d8e2f6a1b9
Revises: b6d4e2f1a9c3
Create Date: 2026-11-20

客户 / 供应商搜索索引词串：小写 / 去重音 / 数字字母切分后的词串。
新增列 + 分批回填（回填函数与运行时共用 app.utils.search_text）。
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "c4d8e2f6a1b9"
down_revision: Union[str, None] = "b6d4e2f1a9c3"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

BATCH = 500


def upgrade() -> None:
    op.add_column("client", sa.Column("search_words", sa.Text(), nullable=True))
    op.add_column("suppliers", sa.Column("search_words", sa.Text(), nullable=True))

    from app.utils.search_text import client_search_words, supplier_search_words

    bind = op.get_bind()

    while True:
        rows = bind.execute(
            sa.text(
                "SELECT id, name, store_name, phone, rif_or_cedula, client_code "
                "FROM client WHERE search_words IS NULL LIMIT :limit"
            ),
            {"limit": BATCH},
        ).fetchall()
        if not rows:
            break
        for row in rows:
            bind.execute(
                sa.text("UPDATE client SET search_words = :words WHERE id = :id"),
                {
                    "words": client_search_words(
                        row.name, row.store_name, row.phone, row.rif_or_cedula, row.client_code
                    ),
                    "id": row.id,
                },
            )

    while True:
        rows = bind.execute(
            sa.text(
                "SELECT id, name, contact_person, phone, address "
                "FROM suppliers WHERE search_words IS NULL LIMIT :limit"
            ),
            {"limit": BATCH},
        ).fetchall()
        if not rows:
            break
        for row in rows:
            bind.execute(
                sa.text("UPDATE suppliers SET search_words = :words WHERE id = :id"),
                {
                    "words": supplier_search_words(row.name, row.contact_person, row.phone, row.address),
                    "id": row.id,
                },
            )


def downgrade() -> None:
    op.drop_column("suppliers", "search_words")
    op.drop_column("client", "search_words")
