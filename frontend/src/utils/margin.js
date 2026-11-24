// 商品毛利统一口径：毛利率 = (售价 - 成本) / 售价。
// 成本 <= 0 视为“成本未录入”，返回 null，避免把默认 0 显示成 100% 毛利。
export function grossMarginPct(price, cost) {
  const p = Number(price) || 0;
  const c = Number(cost) || 0;
  if (p <= 0 || c <= 0) return null;
  return ((p - c) / p) * 100;
}

export function formatGrossMarginPct(value, digits = 1) {
  if (value == null || !Number.isFinite(Number(value))) return "—";
  return `${Number(value).toFixed(digits)}%`;
}
