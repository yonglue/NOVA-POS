"""add search_words to products

Revision ID: b6d4e2f1a9c3
Revises: e3c9b1d4f2a7
Create Date: 2026-11-20

商品搜索索引词串：小写 / 去重音 / 数字字母切分后的词串。
新增列 + 分批回填历史数据（回填函数与运行时共用 app.utils.search_text）。
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "b6d4e2f1a9c3"
down_revision: Union[str, None] = "e3c9b1d4f2a7"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

BATCH = 500


def upgrade() -> None:
    op.add_column("products", sa.Column("search_words", sa.Text(), nullable=True))

    from app.utils.search_text import product_search_words

    bind = op.get_bind()
    while True:
        rows = bind.execute(
            sa.text(
                "SELECT id, oem, name, brand, category, cross_references, barcode "
                "FROM products WHERE search_words IS NULL LIMIT :limit"
            ),
            {"limit": BATCH},
        ).fetchall()
        if not rows:
            break
        for row in rows:
            bind.execute(
                sa.text("UPDATE products SET search_words = :words WHERE id = :id"),
                {
                    "words": product_search_words(
                        row.oem, row.name, row.brand, row.category, row.cross_references, row.barcode
                    ),
                    "id": row.id,
                },
            )


def downgrade() -> None:
    op.drop_column("products", "search_words")
