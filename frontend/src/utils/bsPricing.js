// @ts-check
// 分类级 Bs 汇率与取整（前端唯一入口），规则与后端 app/services/bs_pricing.py 对齐：
// - 分类 exchange_rate > 0 时用分类汇率，否则用当日全局 BCV 汇率；
// - 分类 rounding_step > 0 时四舍五入到该步长（0.1/0.5/1/5/10/50/100），0 = 取整到分。

export const BS_ROUNDING_OPTIONS = [
  { value: 0, label: "Al centavo (0,01)" },
  { value: 0.1, label: "0,10" },
  { value: 0.5, label: "0,50" },
  { value: 1, label: "1" },
  { value: 5, label: "5" },
  { value: 10, label: "10" },
  { value: 50, label: "50" },
  { value: 100, label: "100" },
];

/** Bs 金额取整：step>0 取整到步长（HALF_UP），step<=0 四舍五入到分。 */
export function roundBs(value, step = 0) {
  const n = Number(value) || 0;
  const s = Number(step) || 0;
  if (s > 0) {
    const units = Math.floor(n / s + 0.5 + 1e-9);
    return Math.round(units * s * 100) / 100;
  }
  return Math.round((n + Number.EPSILON) * 100) / 100;
}

/** 解析某分类的生效 Bs 规则：{ rate, step }。 */
export function resolveBsRule(category, rules, globalRate) {
  const entry = rules && category ? rules[category] : null;
  const override = Number(entry?.exchange_rate) || 0;
  const step = Number(entry?.rounding_step ?? entry?.bs_rounding_step) || 0;
  const rate = override > 0 ? override : Number(globalRate) || 0;
  return { rate, step };
}

/** USD × 汇率后按步长取整为 Bs。 */
export function usdToBs(usd, rate, step = 0) {
  return roundBs((Number(usd) || 0) * (Number(rate) || 0), step);
}

/** 按商品所属分类的 Bs 规则把 USD 换算成 Bs。 */
export function usdToBsForCategory(usd, category, rules, globalRate) {
  const { rate, step } = resolveBsRule(category, rules, globalRate);
  return usdToBs(usd, rate, step);
}

/** 按行换算取整后求和，得到订单货品 Bs 总额（与后端 goods_bs_total 同口径）。 */
export function totalBsFromLines(lines, rules, globalRate) {
  let cents = 0;
  for (const line of lines || []) {
    cents += Math.round(
      usdToBsForCategory(line.usd, line.category, rules, globalRate) * 100,
    );
  }
  return cents / 100;
}

/** 订单实际 Bs 结算汇率 = Bs 总额 / USD 总额；缺失时回退全局汇率。 */
export function effectiveBsRate(totalUsd, totalBs, globalRate) {
  const usd = Number(totalUsd) || 0;
  const bs = Number(totalBs) || 0;
  if (usd > 0 && bs > 0) return bs / usd;
  return Number(globalRate) || 0;
}