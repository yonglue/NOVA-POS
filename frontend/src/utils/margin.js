// 商品成本加成统一口径：Markup = (售价 - 成本) / 成本。
// 成本 <= 0 视为“成本未录入”，返回 null，避免把默认 0 显示成无限大加成。
export function markupPct(price, cost) {
  const p = Number(price) || 0;
  const c = Number(cost) || 0;
  if (p <= 0 || c <= 0) return null;
  return ((p - c) / c) * 100;
}

export function formatMarkupPct(value, digits = 1) {
  if (value == null || !Number.isFinite(Number(value))) return "—";
  return `${Number(value).toFixed(digits)}%`;
}
