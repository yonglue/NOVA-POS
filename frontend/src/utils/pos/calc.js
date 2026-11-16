// src/utils/pos/calc.js
// POS 所有金额计算纯函数。保留原有的“分(cents)”计算以避免浮点误差。

/** 货品总价（含税，USD） */
export function goodsTotalUsd(items) {
  const totalCents = items.reduce((sum, item) => {
    // 与后端 money(price × qty) 对齐：先算行总额再舍入，不能先舍单价再乘数量
    return sum + Math.round(item.price * item.quantity * 100);
  }, 0);
  return totalCents / 100;
}

/** 反推税前总价（USD） */
export function baseTotalUsd(items) {
  let totalCents = 0;
  items.forEach((item) => {
    const rate = item.tax_rate ?? 0.16;
    const lineTotalCents = Math.round(item.price * item.quantity * 100);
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
  const r = rate || 1;
  // 与后端一致：先把所有渠道折算成 USD 求和，最后只舍入一次，
  // 避免每个渠道先舍入造成 1+1+1 Bs @ rate=3 得到 0.99 而不是 1.00。
  const totalUsd =
    (Number(split.cardPos) || 0) / r +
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
