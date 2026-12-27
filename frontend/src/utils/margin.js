// @ts-check
// 商品成本加成统一口径：Markup = (售价 - 成本) / 成本。
// 成本 <= 0 视为“成本未录入”，返回 null，避免把默认 0 显示成无限大加成。
export function markupPct(price, cost) {
  const p = Number(price) || 0;
  const c = Number(cost) || 0;
  if (p <= 0 || c <= 0) return null;
  return ((p - c) / c) * 100;
}

// 商品价格页统一使用“销售毛利率”：Gross margin = (售价 - 成本) / 售价。
// 与成本加成的区别是分母为售价；售价或成本未录入时返回 null，界面显示 —。
export function grossMarginPct(price, cost) {
  const p = Number(price) || 0;
  const c = Number(cost) || 0;
  if (p <= 0 || c <= 0) return null;
  return ((p - c) / p) * 100;
}

// 已知成本和目标销售毛利率，反推售价。毛利率必须小于 100%，否则分母 <= 0。
export function priceFromGrossMargin(cost, marginPct) {
  const c = Number(cost) || 0;
  const pct = Number(marginPct);
  if (c <= 0 || !Number.isFinite(pct) || pct >= 100) return null;
  const price = c / (1 - pct / 100);
  if (!Number.isFinite(price) || price <= 0) return null;
  return Math.round(price * 100) / 100;
}

export function formatMarkupPct(value, digits = 1) {
  if (value == null || !Number.isFinite(Number(value))) return "—";
  return `${Number(value).toFixed(digits)}%`;
}

export function formatGrossMarginPct(value, digits = 1) {
  if (value == null || !Number.isFinite(Number(value))) return "—";
  return `${Number(value).toFixed(digits)}%`;
}
