"""用户可见文案里的数字/金额格式化（委内瑞拉习惯：千分位点、小数逗号）。

仅用于 API 文案、审计详情、提示消息等人读文本；CSV/XLSX/银行文件等
机器可读导出仍保持英文小数点格式，不改用这里。
"""

from __future__ import annotations

from typing import Any


def format_money_ve(value: Any, *, decimals: int = 2, plus_sign: bool = False) -> str:
    """1234.5 -> "1.234,50"；-1234.5 -> "-1.234,50"；plus_sign 时正数带 "+"。"""
    try:
        number = float(value or 0)
    except (TypeError, ValueError):
        number = 0.0
    sign = "-" if number < 0 else ("+" if plus_sign and number > 0 else "")
    text = f"{abs(number):,.{decimals}f}"
    return sign + text.translate(str.maketrans({",": ".", ".": ","}))
