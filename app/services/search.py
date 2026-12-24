"""统一搜索服务：词级前缀匹配 + 词序无关 + 精确优先。

约定（见 docs/ARCHITECTURE.md「搜索」）：
- 索引：`Product.search_words` 保存「小写 / 去重音 / 数字字母分离」的词串
- 查询：切词后每个词只要求是某个词的前缀，顺序不限，全部命中
- 排序：商品编码精确 > 内部编码精确 > 整串短语 > 前缀 > 包含；同分时有库存优先
- 兜底：主查询无结果时才放宽为「词内包含 + 允许 1 个字符误差」
"""

from __future__ import annotations

import unicodedata
from difflib import SequenceMatcher
from typing import Iterable, Optional, Sequence

from sqlalchemy import and_, func, literal, or_
from sqlmodel import Session, select

from app.models import Order, OrderItem, Product, Client, Supplier  # noqa: F401
from app.utils.search_text import build_search_words, compact, query_tokens, split_words

MAX_CANDIDATES = 200


def _words_column():
    """给词串前后补空格，`LIKE '% tok%'` 才能稳定命中首词。"""
    # 只补尾部时，搜索词串的第一个词（通常是商品编码）永远匹配不到 "% 318%"。
    # 318 被 442 顶掉就是这个原因：442 的内部编码 318 在词串中间。
    return literal(" ").concat(func.coalesce(Product.search_words, "")).concat(" ")


def _prefix_clause(token: str):
    return _words_column().like(f"% {token}%")


def _infix_clause(token: str):
    return func.coalesce(Product.search_words, "").like(f"%{token}%")


def _row_words(product: Product) -> list[str]:
    if product.search_words:
        return product.search_words.split()
    # 兜底：历史数据尚未回填时按字段现算，保证结果不丢
    return split_words(
        build_search_words(
            product.code,
            product.internal_code,
            product.name,
            product.brand,
            product.category,
            product.cross_references,
        )
    )


def _fuzzy_hit(token: str, words: Sequence[str], key: str) -> bool:
    if token in key:
        return True
    if len(token) < 4:
        return False
    for word in words:
        if abs(len(word) - len(token)) <= 1 and SequenceMatcher(None, token, word).ratio() >= 0.82:
            return True
    return False


def _score(
    product: Product,
    tokens: Sequence[str],
    phrase: str,
    query_compact: str,
    fuzzy: bool,
) -> float:
    words = _row_words(product)
    key = " ".join(words)
    score = 0.0
    # 商品编码是收银员实际扫描/输入的编码，必须压过内部编码：
    # 例如商品编码 318 与内部编码 318 同时存在时，318 必须排在 442 前面。
    if query_compact and query_compact == compact(product.code):
        score += 80.0
    if query_compact and product.internal_code and query_compact == compact(product.internal_code):
        score += 40.0
    if phrase and f" {phrase} " in f" {key} ":
        score += 10.0
    for token in tokens:
        weight = 0.5 if len(token) <= 2 else 1.0
        if token in words:
            score += 4.0 * weight
        elif any(word.startswith(token) for word in words):
            score += 3.0 * weight
        elif token in key:
            score += 2.0 * weight
        else:
            score += (1.0 if _fuzzy_hit(token, words, key) else 0.0) * weight
    if (product.stock or 0) > 0:
        score += 0.5
    if fuzzy:
        score *= 0.75
    return score


def _load(session: Session, clauses: Iterable, include_inactive: bool, limit: int) -> list[Product]:
    stmt = select(Product)
    if not include_inactive:
        stmt = stmt.where(Product.is_active == True)  # noqa: E712
    stmt = stmt.where(*clauses).limit(limit)
    return list(session.exec(stmt).all())


def search_products(
    session: Session,
    query: str,
    *,
    limit: int = 50,
    include_inactive: bool = False,
) -> list[Product]:
    """商品搜索：先严格前缀匹配，结果不足时才启用模糊兜底。"""
    tokens = query_tokens(query)
    if not tokens:
        return []
    phrase = " ".join(tokens)
    query_compact = "".join(tokens)

    clauses = [_prefix_clause(token) for token in tokens]
    rows = _load(session, clauses, include_inactive, max(limit * 4, MAX_CANDIDATES))

    fuzzy = False
    accepted = [row for row in rows if all(t in " ".join(_row_words(row)) for t in tokens)]
    if not accepted:
        fuzzy = True
        broad = _load(session, [or_(*[_infix_clause(token) for token in tokens])], include_inactive, MAX_CANDIDATES)
        accepted = [
            row
            for row in broad
            if all(_fuzzy_hit(token, _row_words(row), " ".join(_row_words(row))) for token in tokens)
        ]

    scored = sorted(
        ((_score(row, tokens, phrase, query_compact, fuzzy), row) for row in accepted),
        key=lambda pair: (-pair[0], pair[1].name or "", pair[1].id or 0),
    )
    return [row for _, row in scored[:limit]]


def search_clauses(model, query: str) -> list:
    """分页列表用的过滤条件：每个查询词都必须出现在词串里（AND）。

    与 POS/搜索面板的「前缀 + 打分」不同，分页接口需要 count 与稳定分页，
    因此这里用包含式过滤，放宽到「词内出现」；排序仍由页面自己的字段决定。
    """
    tokens = query_tokens(query)
    if not tokens:
        return []
    column = func.coalesce(model.search_words, "").concat(" ")
    return [column.like(f"%{token}%") for token in tokens]


# ── 单据（订单号 / 客户名 / 商品名）搜索 ─────────────────────────────
# 数据库侧归一化：去重音 + 小写 + 非字母数字转空格，等价于 search_text 的规则。
# 用 translate() 而不是 unaccent 扩展，避免依赖 PG 扩展（安装包里不一定有）。
_ACCENT_CHARS = "ÁÉÍÓÚÜÑÀÈÌÒÙÂÊÎÔÛÃÕÇáéíóúüñàèìòùâêîôûãõç"
# 逐字符去重音：Ü→U、Ñ→N、Ç→C……保证与 _ACCENT_CHARS 一一对应
_PLAIN_CHARS = "".join(
    "".join(ch for ch in unicodedata.normalize("NFD", ch) if not unicodedata.combining(ch))
    for ch in _ACCENT_CHARS
)
assert len(_ACCENT_CHARS) == len(_PLAIN_CHARS)


def sql_words(column, regexp: bool = True):
    """把一列转成「小写、去重音、标点当空格」的词串，用于 LIKE 包含匹配。

    PG 用 translate + regexp_replace（不依赖 unaccent 扩展）；
    SQLite（测试环境）没有这两个函数，退回 lower + replace 的近似写法。
    """
    if regexp:
        return func.regexp_replace(
            func.lower(func.translate(column, _ACCENT_CHARS, _PLAIN_CHARS)), r"[^a-z0-9]+", " ", "g"
        )
    return func.lower(
        func.replace(func.replace(func.replace(func.replace(column, "-", " "), ".", " "), ",", " "), "/", " ")
    )


def order_search_clauses(order, item, query: str, *, regexp: bool = True) -> list:
    """订单搜索：单号 / 客户名 / 明细商品名或商品编码，任一命中即可，词与词之间是 AND。"""
    tokens = query_tokens(query)
    if not tokens:
        return []
    order_no = sql_words(order.order_no, regexp)
    client_name = sql_words(order.client_name, regexp)
    clauses = []
    for token in tokens:  # noqa: PLC0206
        item_ids = select(item.order_id).where(
            or_(
                sql_words(item.name, regexp).like(f"%{token}%"),
                sql_words(item.code, regexp).like(f"%{token}%"),
            )
        )
        clauses.append(
            or_(order_no.like(f"%{token}%"), client_name.like(f"%{token}%"), order.id.in_(item_ids))
        )
    return clauses
