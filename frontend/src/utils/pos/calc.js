// @ts-check
// src/utils/pos/calc.js
// POS 所有金额计算纯函数。保留原有的“分(cents)”计算以避免浮点误差。

const CUSTOM_SPLIT_RE = /^custom_\d+$/;

/** 自定义支付渠道（Cashea 等）均按 Bs 录入，这里汇总其原币金额。 */
export function customBsPart(split) {
  const s = split || {};
  return Object.keys(s).reduce(
    (sum, key) => (CUSTOM_SPLIT_RE.test(key) ? sum + (Number(s[key]) || 0) : sum),
    0,
  );
}

const normPct = (value) => Math.min(100, Math.max(0, Number(value) || 0));

/** 单行折扣：先算毛额到分，再按折扣率舍入到分，与后端完全同口径。 */
export function lineAmountCents(item, discountPercent = 0) {
  const grossCents = Math.round(Number(item.price || 0) * Number(item.quantity || 0) * 100);
  const discountCents = Math.round((grossCents * normPct(discountPercent)) / 100);
  return grossCents - discountCents;
}

/** 货品总价（含税，折后 USD） */
export function goodsTotalUsd(items, discountPercent = 0) {
  const totalCents = items.reduce(
    (sum, item) => sum + lineAmountCents(item, discountPercent),
    0,
  );
  return totalCents / 100;
}

/** 折扣前货品总价（含税，USD） */
export function grossGoodsTotalUsd(items) {
  const totalCents = items.reduce(
    (sum, item) => sum + Math.round(Number(item.price || 0) * Number(item.quantity || 0) * 100),
    0,
  );
  return totalCents / 100;
}

/** 反推税前总价（USD，折后） */
export function baseTotalUsd(items, discountPercent = 0) {
  let totalCents = 0;
  items.forEach((item) => {
    const rate = item.tax_rate ?? 0.16;
    const lineTotalCents = lineAmountCents(item, discountPercent);
    if (rate > 0) {
      totalCents += Math.round(lineTotalCents / (1.0 + rate));
    } else {
      totalCents += lineTotalCents;
    }
  });
  return totalCents / 100;
}

/** 税额（USD） */
export function taxTotalUsd(goodsTotal, baseTotal) {
  const diffCents = Math.round(goodsTotal * 100) - Math.round(baseTotal * 100);
  return diffCents / 100;
}

/** 已付合计（USD） */
export function paidTotalUsd(split, rate) {
  const r = Number(rate) || 0;
  // 汇率不可用时不能拿 1 冒充；只保留美元现金，玻利瓦尔渠道视为 0，
  // 前端会同时用 rateReady 拦住结账。
  if (r <= 0) {
    return Math.round((Number(split.cashUsd) || 0) * 100) / 100;
  }
  // 与后端一致：先把所有渠道折算成 USD 求和，最后只舍入一次，
  // 避免每个渠道先舍入造成 1+1+1 Bs @ rate=3 得到 0.99 而不是 1.00。
  const totalUsd =
    (Number(split.cardPos) || 0) / r +
    (Number(split.biopago) || 0) / r +
    (Number(split.pagoMovil) || 0) / r +
    (Number(split.cashBs) || 0) / r +
    customBsPart(split) / r +
    (Number(split.cashUsd) || 0);
  return Math.round(totalUsd * 100) / 100;
}

/** 已收玻利瓦尔原币合计：Bs 渠道直接相加，美元现金按汇率折算，不先经过 USD 分舍入反乘。 */
export function paidTotalBs(split, rate) {
  const r = Number(rate) || 0;
  const s = split || {};
  const bsPart =
    (Number(s.cardPos) || 0) +
    (Number(s.biopago) || 0) +
    (Number(s.pagoMovil) || 0) +
    (Number(s.cashBs) || 0) +
    customBsPart(s);
  const totalBs = bsPart + (r > 0 ? (Number(s.cashUsd) || 0) * r : 0);
  return Math.round((totalBs + Number.EPSILON) * 100) / 100;
}

/** 余额（USD） */
export function balanceUsd(total, paid) {
  const balanceCents = Math.round(total * 100) - Math.round(paid * 100);
  return balanceCents / 100;
}

/**
 * 现金 USD 需要收多少，才能刚好覆盖“货款剩余 + 该笔现金产生的 IGTF”。
 *
 * 服务端按 min(cashUsd, 商品总额) 计 3%，多付的美元只找零、不再计税。
 * 因此其他渠道已付金额 O 不同，解也不同：
 * - O <= G × rate：现金会超过商品总额，直接补 G + G×rate - O；
 * - O >  G × rate：现金低于商品总额，按 C = (G - O) / (1 - rate) 反推，
 *   否则会把 IGTF 本身再计一次税，结账时永远差几分钱。
 */
export function cashUsdToSettle(goodsTotal, otherPaidUsd, igtfRate) {
  const goods = Math.max(0, Number(goodsTotal) || 0);
  const other = Math.max(0, Number(otherPaidUsd) || 0);
  const rate = Math.max(0, Number(igtfRate) || 0);
  const needed = Math.max(0, goods - other);
  if (needed <= 0) return 0;
  if (rate <= 0) return needed;
  const maxIgtf = goods * rate;
  if (other <= maxIgtf + 0.009) return needed + maxIgtf;
  return needed / (1 - rate);
}

/**
 * IGTF resultante del MISMO punto fijo que aplica compute_order_totals:
 * normaliza el desglose tras el cambio y recalcula el IGTF sobre el efectivo
 * USD que realmente queda en caja. Usar cashUsd bruto para el IGTF (como
 * hacía la pantalla) hace que el monto declarado no coincida con el servidor
 * cuando hay cambio y el checkout fiscal se rechaza con IGTF_MISMATCH.
 *
 * El redondeo imita money() del backend (2 decimales; cambio a 6) para que
 * el importe declarado y el esperado coincidan al centavo.
 */
export function settledIgtfUsd(goodsTotal, split, bcvRate, igtfRate) {
  const goods = Math.max(0, Number(goodsTotal) || 0);
  const rate = Math.max(0, Number(igtfRate) || 0);
  const bcv = Number(bcvRate) || 0;
  if (goods <= 0 || rate <= 0 || bcv <= 0) return 0;
  const cents = (value) =>
    Math.round((Number(value) + Number.EPSILON) * 100) / 100;
  const s = split || {};
  let cashUsd = cents(s.cashUsd || 0);
  const cashBs = cents(s.cashBs || 0);
  const card = cents(s.cardPos || 0);
  const biopago = cents(s.biopago || 0);
  const movil = cents(s.pagoMovil || 0);
  const bsTotal = cashBs + card + biopago + movil + customBsPart(s);
  const rawIgtf = cents(Math.min(cashUsd, goods) * rate);
  let total = cents(goods + rawIgtf);
  for (let step = 0; step < 32; step += 1) {
    const tendered = cashUsd + bsTotal / bcv;
    const rawChange = Math.max(0, tendered - total);
    const change = rawChange <= 0.005 ? 0 : Math.round(rawChange * 1e6) / 1e6;
    let remaining = change;
    let netCashBs = cashBs;
    let netCashUsd = cashUsd;
    if (remaining > 0 && netCashBs > 0) {
      const deductBs = Math.min(netCashBs, cents(remaining * bcv));
      netCashBs = cents(netCashBs - deductBs);
      remaining -= deductBs / bcv;
      if (remaining <= 0.005) remaining = 0;
    }
    if (remaining > 0) {
      const deductUsd = Math.min(netCashUsd, cents(remaining));
      netCashUsd = cents(netCashUsd - deductUsd);
      remaining = cents(remaining - deductUsd);
    }
    const expected = cents(Math.min(netCashUsd, goods) * rate);
    const nextTotal = cents(goods + expected);
    if (Math.abs(nextTotal - total) < 1e-9) return expected;
    total = nextTotal;
  }
  return cents(Math.min(cashUsd, goods) * rate);
}
