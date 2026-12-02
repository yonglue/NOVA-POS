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
_GENERIC_BRANDS = {"general", "generico", "genérico"}
_GENERIC_CATEGORY_PREFIXES = ("sin categor", "未分类", "uncategorized")


def _normalize_text(value: object) -> str:
    import re
    import unicodedata

    text = unicodedata.normalize("NFKD", str(value or ""))
    text = "".join(ch for ch in text if not unicodedata.combining(ch))
    text = text.casefold()
    text = re.sub(r"[^a-z0-9]+", " ", text)
    return " ".join(text.split())


def _build_search_words(*values: object) -> str:
    import re

    words: list[str] = []
    seen: set[str] = set()
    for value in values:
        for word in re.findall(r"[a-z]+|[0-9]+", _normalize_text(value)):
            if word not in seen:
                seen.add(word)
                words.append(word)
    return " ".join(words)


def _product_search_words(
    oem: object = "",
    name: object = "",
    brand: object = "",
    category: object = "",
    cross_references: object = "",
    barcode: object = "",
) -> str:
    # 迁移内自带归一化逻辑，避免历史迁移依赖后来会变化的运行时模块。
    brand_text = str(brand or "").strip()
    if _normalize_text(brand_text) in _GENERIC_BRANDS:
        brand_text = ""
    category_text = str(category or "").strip()
    if _normalize_text(category_text).startswith(_GENERIC_CATEGORY_PREFIXES):
        category_text = ""
    return _build_search_words(
        oem, name, brand_text, category_text, cross_references, barcode
    )


def upgrade() -> None:
    op.add_column("products", sa.Column("search_words", sa.Text(), nullable=True))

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
                    "words": _product_search_words(
                        row.oem, row.name, row.brand, row.category, row.cross_references, row.barcode
                    ),
                    "id": row.id,
                },
            )


def downgrade() -> None:
    op.drop_column("products", "search_words")
