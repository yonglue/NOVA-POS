"""搜索文本归一化：去重音、切词、数字与字母分离。

规则（与 POS 搜索约定一致）：
- 小写 + 去重音（NFKD）+ 标点/连字符统一当空格
- 词内再按「字母段 / 数字段」切开：350ml → 350 | ml，ABC-123 → abc | 123
- 查询侧只要求「是某个词的前缀」，顺序不限、全部命中

这一层是纯函数，不碰数据库，SQLite 与 PostgreSQL 行为一致。
"""

from __future__ import annotations

import re
import unicodedata

MAX_QUERY_TOKENS = 8
_RUN_RE = re.compile(r"[a-z]+|[0-9]+")


def normalize_text(value: object) -> str:
    """小写、去重音、非字母数字转空格、折叠空格。"""
    text = unicodedata.normalize("NFKD", str(value or ""))
    text = "".join(ch for ch in text if not unicodedata.combining(ch))
    text = text.casefold()
    text = re.sub(r"[^a-z0-9]+", " ", text)
    return " ".join(text.split())


def split_words(value: object) -> list[str]:
    """把一段文本拆成可匹配的词：字母段与数字段分开。"""
    normalized = normalize_text(value)
    return _RUN_RE.findall(normalized)


def build_search_words(*values: object) -> str:
    """多字段合成索引词串（去重、保序）。"""
    words: list[str] = []
    seen: set[str] = set()
    for value in values:
        for word in split_words(value):
            if word not in seen:
                seen.add(word)
                words.append(word)
    return " ".join(words)


def query_tokens(query: object) -> list[str]:
    """查询词：去重、限长，避免一次打十几个前缀条件。"""
    tokens: list[str] = []
    for word in split_words(query):
        if word not in tokens:
            tokens.append(word)
    return tokens[:MAX_QUERY_TOKENS]


def compact(value: object) -> str:
    """去掉所有空格的归一化串，用于商品编码 / 单号精确比对。"""
    return "".join(split_words(value))


def word_score(token: str, words: list[str], key: str) -> float:
    """单个查询词对候选标题的得分：精确 > 前缀 > 词内包含，短词降权。"""
    weight = 0.5 if len(token) <= 2 else 1.0
    if token in words:
        base = 4.0
    elif any(word.startswith(token) for word in words):
        base = 3.0
    elif token in key:
        base = 2.0
    else:
        base = 0.0
    return base * weight


def score_candidate(
    tokens: list[str],
    words: list[str],
    phrase: str,
    compact_text: str = "",
    in_stock: bool = False,
) -> float:
    """整条候选的得分：短语命中 + 逐词命中 + 有库存微调。"""
    if not tokens:
        return 0.0
    key = " ".join(words)
    score = sum(word_score(token, words, key) for token in tokens)
    if phrase and f" {phrase} " in f" {key} ":
        score += 8.0
    if compact_text and phrase and compact_text == "".join(tokens):
        score += 20.0
    if in_stock:
        score += 0.5
    return score


GENERIC_BRANDS = {"general", "generico", "genérico"}
GENERIC_CATEGORY_PREFIXES = ("sin categor", "general", "未分类", "uncategorized")


def product_search_words(
    code: object = "",
    name: object = "",
    brand: object = "",
    category: object = "",
    cross_references: object = "",
    internal_code: object = "",
) -> str:
    """商品词串：默认品牌/占位分类不进索引，避免「general / sin」这类噪音词。"""
    brand_text = str(brand or "").strip()
    if normalize_text(brand_text) in GENERIC_BRANDS:
        brand_text = ""
    category_text = str(category or "").strip()
    if normalize_text(category_text).startswith(GENERIC_CATEGORY_PREFIXES):
        category_text = ""
    return build_search_words(
        code, internal_code, name, brand_text, category_text, cross_references
    )

def client_search_words(
    name: object = "",
    store_name: object = "",
    phone: object = "",
    rif_or_cedula: object = "",
    client_code: object = "",
) -> str:
    """客户词串：姓名、店名、电话、税号/身份证、客户编号。"""
    return build_search_words(name, store_name, phone, rif_or_cedula, client_code)


def supplier_search_words(
    name: object = "",
    contact_person: object = "",
    phone: object = "",
    address: object = "",
    rif_or_cedula: object = "",
) -> str:
    """供应商词串：名称、联系人、电话、地址、RIF。"""
    return build_search_words(name, contact_person, phone, address, rif_or_cedula)
