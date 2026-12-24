"""编码类字段的统一归一化。

只处理商品编码/品牌这类“标识符”，不碰客户名称、地址、备注等自然语言字段。
数据库唯一键仍是 (code, brand)，但比较时应忽略大小写和首尾空格。
"""

from __future__ import annotations


def normalize_product_code(value) -> str:
    return str(value or "").strip().upper()


def normalize_brand(value) -> str:
    return str(value or "").strip().upper() or "GENERAL"
