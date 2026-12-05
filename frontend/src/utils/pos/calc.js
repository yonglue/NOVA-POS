// src/utils/pos/calc.js
// POS 所有金额计算纯函数。保留原有的“分(cents)”计算以避免浮点误差。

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
    (Number(split.cashUsd) || 0);
  return Math.round(totalUsd * 100) / 100;
}

/** 余额（USD） */
export function balanceUsd(total, paid) {
  const balanceCents = Math.round(total * 100) - Math.round(paid * 100);
  return balanceCents / 100;
}
