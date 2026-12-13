"""补货建议的纯规则：按安全库存与当前库存算出建议补货量。

不查库、不鉴权；路由负责取商品与序列化。
规则（与历史行为一致）：
- 安全库存 = 商品 min_stock；为 0 时用请求的 threshold 兜底；
- 只有 stock <= 安全库存才建议补货；
- 目标库存 = max(安全库存 × 2, 当前库存 + 20)，至少补 20；
- 预估金额一律用成本价，绝不用售价。
"""

from __future__ import annotations

from decimal import Decimal


def suggested_quantity(product, threshold: int = 5) -> int:
    safe_stock = product.min_stock if product.min_stock > 0 else threshold
    if product.stock > safe_stock:
        return 0

    target_stock = max(safe_stock * 2, product.stock + 20)
    quantity = target_stock - product.stock
    return quantity if quantity > 0 else 20


def build_suggestions(products, threshold: int = 5) -> list[dict]:
    suggestions = []
    for product in products:
        quantity = suggested_quantity(product, threshold)
        if quantity <= 0:
            continue

        # 精度保护：必须用成本价 (cost_price) 计算预估金额，绝不能用售价 (price)
        cost_price = Decimal(str(product.cost_price or 0.0))
        suggestions.append({
            "id": product.id,
            "oem": product.oem,
            "code": product.oem,
            "name": product.name,
            "brand": product.brand,
            "category": product.category,
            "current_stock": product.stock,
            "suggested_qty": quantity,
            "unit_price": float(Decimal(str(product.price))),
            "cost_price": float(cost_price),
            "estimated_cost": float(cost_price * quantity),
        })

    # 按当前库存从低到高排序，最缺的排最前面
    suggestions.sort(key=lambda row: row["current_stock"])
    return suggestions
