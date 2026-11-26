// src/utils/money.js
// 金额显示的唯一入口（Step 4 会把散落的 236 处 toFixed / 407 处手写 "$" 迁移到这里）
//
// 约定：
// - 业务计算保留数值，不在计算中间态做字符串格式化
// - 界面显示统一千分位 + 两位小数，美元符号统一 "$"，本币（Bs）走 formatBs
// - 金额符号与数字之间有空格（"$ 1,234.56"），与现有界面观感一致

/** 数值归一：四舍五入到 2 位，返回 number（用于计算或提交后端） */
export function toMoney(value) {
  const n = Number(value);
  if (!Number.isFinite(n)) return 0;
  return Math.round((n + Number.EPSILON) * 100) / 100;
}

/** 千分位数字（不含符号），默认 2 位小数 */
export function formatNumber(value, decimals = 2) {
  const n = Number(value);
  if (!Number.isFinite(n)) return (0).toFixed(decimals);
  return n.toLocaleString("en-US", {
    minimumFractionDigits: decimals,
    maximumFractionDigits: decimals,
  });
}

/**
 * 美元金额
 * @param {number} value
 * @param {{ withSymbol?: boolean, decimals?: number }} [options]
 * @returns {string} "$ 1,234.56" / "1,234.56"
 */
export function formatMoney(value, options = {}) {
  const { withSymbol = true, decimals = 2 } = options;
  const body = formatNumber(toMoney(value), decimals);
  return withSymbol ? `$ ${body}` : body;
}

/**
 * 紧凑美元金额：首页/卡片用，详情仍用 formatMoney 显示完整值。
 * 例：$ 141.7K / $ 68.3M / $ 2.46M
 * @param {number} value
 * @param {{ withSymbol?: boolean }} [options]
 */
export function formatCompactMoney(value, options = {}) {
  const { withSymbol = true } = options;
  const n = Number(value);
  if (!Number.isFinite(n)) return withSymbol ? "$ 0.00" : "0.00";

  const abs = Math.abs(n);
  if (abs < 1_000) return formatMoney(n, { withSymbol });

  let divisor = 1_000;
  let suffix = "K";
  if (abs >= 1_000_000_000) {
    divisor = 1_000_000_000;
    suffix = "B";
  } else if (abs >= 1_000_000) {
    divisor = 1_000_000;
    suffix = "M";
  }

  const scaled = abs / divisor;
  const decimals = scaled < 10 ? 2 : 1;
  const body = `${scaled.toLocaleString("en-US", {
    minimumFractionDigits: decimals,
    maximumFractionDigits: decimals,
  })}${suffix}`;
  return `${withSymbol ? "$ " : ""}${n < 0 ? "-" : ""}${body}`;
}

/**
 * 玻利瓦尔金额（按 BCV 汇率换算后显示）
 * @param {number} usd
 * @param {number} rate BCV 汇率（Bs/USD），为 0 或空时直接显示 0
 */
export function formatBs(usd, rate, options = {}) {
  const { withSymbol = true, decimals = 2 } = options;
  const amount = toMoney(Number(usd) * (Number(rate) || 0));
  const body = formatNumber(amount, decimals);
  return withSymbol ? `Bs. ${body}` : body;
}

/**
 * 已经是玻利瓦尔金额（不再乘汇率）时使用
 * @param {number} amount
 * @returns {string} "Bs. 18,000.00"
 */
export function formatBsAmount(amount, options = {}) {
  const { withSymbol = true, decimals = 2 } = options;
  const body = formatNumber(toMoney(amount), decimals);
  return withSymbol ? `Bs. ${body}` : body;
}

/** 百分比，默认 0 位小数 */
export function formatPercent(value, decimals = 0) {
  return `${formatNumber(value, decimals)}%`;
}
