"""金额写入口径：所有 Float 金额列在入库前统一到 4 位小数。

审计遗留：历史金额列仍是数据库 Float。全表迁移到 Numeric 成本高，先在 ORM
层保证写入值已定点化，并提供 `scripts/audit_money_precision.py` 做存量对账。
"""

from __future__ import annotations

import re
from decimal import Decimal, ROUND_HALF_UP

MONEY_QUANT = Decimal("0.0001")

# 这些字段是比率、百分比、数量或工期，不做金额定点化。
_NON_MONEY_MARKERS = (
    "rate",
    "percent",
    "pct",
    "quantity",
    "qty",
    "days",
    "years",
    "value",
    "margin",
)

# 名字恰好撞上黑名单词、但确实是金额的列，显式豁免（审计批次1 F11）：
# 例如 PriceAdjustmentLog.adjustment_value 是调价金额，此前被 "value" 误跳过。
_MONEY_COLUMN_OVERRIDES = frozenset({"adjustment_value"})


def is_money_column(name: str) -> bool:
    lowered = name.lower()
    if lowered in _MONEY_COLUMN_OVERRIDES:
        return True
    # 按下划线/空格切词后做全词匹配，避免 "days" 误伤 "holidays_pay" 之类
    # 的金额列；只有独立成词的 marker 才算非金额。
    tokens = re.split(r"[_\s]+", lowered)
    return not any(marker in tokens for marker in _NON_MONEY_MARKERS)


def quantize_money(value: object) -> float:
    """Decimal 四舍五入到 4 位，再转 float 写回 Float 列。"""
    return float(Decimal(str(value)).quantize(MONEY_QUANT, rounding=ROUND_HALF_UP))
