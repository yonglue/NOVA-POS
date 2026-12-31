"""分类级 Bs 汇率与取整规则（后端唯一真相）。

NOVA 以 USD 为记账本位币；Bs 金额 = USD × 分类汇率（未配则用当日全局 BCV），
再按分类取整步长四舍五入。规则：
- 分类 `exchange_rate` > 0 时覆盖全局汇率；否则用当日 BCV 生效汇率；
- 分类 `bs_rounding_step` > 0 时取整到该步长（0.1/0.5/1/5/10/50/100），
  0 表示按分四舍五入（与原行为一致）；
- 税控财政发票仍按全局 BCV 出票（税务口径），不走分类规则；
- 订单 `total_bs` 按行分别换算取整后求和；收款拆分校验时，非税控单的
  Bs 渠道按订单实际有效汇率（total_bs / total_usd）折算 USD，保证
  客户按屏幕显示的 Bs 总额付款后恰好结清。
"""

from __future__ import annotations

from decimal import Decimal, ROUND_HALF_UP
from typing import Iterable, Mapping, Optional

from sqlmodel import Session, select

from app.models import Category, Product

CENT = Decimal("0.01")

# 分类管理页可选步长（0 = 到分）。
ALLOWED_ROUNDING_STEPS = (0.0, 0.1, 0.5, 1.0, 5.0, 10.0, 50.0, 100.0)


def normalize_rounding_step(value) -> float:
    """校验取整步长，只接受预设档位；非法值抛 ValueError。"""
    try:
        step = float(value or 0)
    except (TypeError, ValueError) as exc:
        raise ValueError("rounding_step inválido") from exc
    if step != step or step < 0:  # NaN / 负数
        raise ValueError("rounding_step inválido")
    for allowed in ALLOWED_ROUNDING_STEPS:
        if abs(step - allowed) < 1e-9:
            return allowed
    raise ValueError("rounding_step inválido")


def normalize_exchange_rate(value) -> float:
    """校验分类汇率覆盖值（0 = 继承全局；正数有效）。"""
    try:
        rate = float(value or 0)
    except (TypeError, ValueError) as exc:
        raise ValueError("exchange_rate inválido") from exc
    if rate != rate or rate < 0 or rate > 1_000_000:
        raise ValueError("exchange_rate inválido")
    return rate


def round_bs(amount, step: float = 0.0) -> Decimal:
    """把 Bs 金额按步长四舍五入到分；step<=0 时直接四舍五入到分。"""
    value = Decimal(str(amount if amount is not None else 0))
    if step and step > 0:
        d_step = Decimal(str(step))
        units = (value / d_step).quantize(Decimal("1"), rounding=ROUND_HALF_UP)
        value = units * d_step
    return value.quantize(CENT, rounding=ROUND_HALF_UP)


def usd_to_bs(usd, rate, step: float = 0.0) -> Decimal:
    """USD × 汇率后按分类步长取整为 Bs。"""
    value = Decimal(str(usd if usd is not None else 0)) * Decimal(str(rate or 0))
    return round_bs(value, step)


def load_category_rules(session: Session) -> dict[str, dict]:
    """读取全部分类的 Bs 规则，按分类名索引。"""
    rules: dict[str, dict] = {}
    for cat in session.exec(select(Category)).all():
        rules[cat.name] = {
            "exchange_rate": float(cat.exchange_rate or 0),
            "rounding_step": float(cat.bs_rounding_step or 0),
        }
    return rules


def rule_for_category(
    category: Optional[str], rules: Mapping[str, Mapping], global_rate
) -> tuple[Decimal, float]:
    """返回 (生效汇率, 取整步长)；分类未配置覆盖时用全局汇率。"""
    entry = rules.get((category or "").strip()) if category else None
    override = float((entry or {}).get("exchange_rate") or 0)
    step = float((entry or {}).get("rounding_step") or 0)
    rate = Decimal(str(override)) if override > 0 else Decimal(str(global_rate or 0))
    return rate, step


def goods_bs_total(
    session: Session,
    order_items: Iterable[Mapping],
    global_rate,
    rules: Optional[Mapping[str, Mapping]] = None,
) -> Decimal:
    """按行计算货品 Bs 总额：每行 USD 净额 × 分类汇率，按分类步长取整后求和。"""
    items = list(order_items)
    if not items:
        return Decimal("0.00")
    rules_map = rules if rules is not None else load_category_rules(session)
    part_ids = {row.get("part_id") for row in items if row.get("part_id") is not None}
    category_by_part: dict[int, str] = {}
    if part_ids:
        for part in session.exec(
            select(Product).where(Product.id.in_(part_ids))
        ).all():
            category_by_part[part.id] = part.category or ""
    total = Decimal("0.00")
    for row in items:
        category = category_by_part.get(row.get("part_id"), "")
        rate, step = rule_for_category(category, rules_map, global_rate)
        total += usd_to_bs(row.get("subtotal_usd", 0), rate, step)
    return total.quantize(CENT, rounding=ROUND_HALF_UP)