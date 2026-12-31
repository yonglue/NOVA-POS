// @ts-check
// src/utils/money.js
// 金额显示的唯一入口（Step 4 会把散落的 236 处 toFixed / 407 处手写 "$" 迁移到这里）
//
// 约定：
// - 业务计算保留数值，不在计算中间态做字符串格式化
// - 界面按当前语言本地化：西语走 es-VE（千分位 "."、小数 ","），中英走 en-US
// - 美元符号 "$" 紧跟数字（"$1.234,56"），玻利瓦尔写 "Bs. 1.234,56"
// - CSV / 导入导出等机器可读场景一律用 formatPlainNumber()，不受界面语言影响

import { getLanguage } from "../composables/useI18n";

const locale = () =>
  getLanguage() === "zh" ? "zh-CN" : getLanguage() === "en" ? "en-US" : "es-VE";

// 列表/详情返回时会在同一帧格式化大量金额，缓存 Intl 实例避免重复构造。
const numberFormatCache = new Map();
function getNumberFormat(langLocale, decimals) {
  const key = `${langLocale}|${decimals}`;
  let formatter = numberFormatCache.get(key);
  if (!formatter) {
    formatter = new Intl.NumberFormat(langLocale, {
      minimumFractionDigits: decimals,
      maximumFractionDigits: decimals,
    });
    numberFormatCache.set(key, formatter);
  }
  return formatter;
}

/** 数值归一：四舍五入到 2 位，返回 number（用于计算或提交后端） */
/**
 * 用户输入金额解析：兼容 1,5 / 1.234,56 / 1,234.56 / 1500
 * 同时有 "." 和 "," 时最右边的是小数点；只有 "," 且末段不是三位按小数处理。
 */
export function parseMoneyInput(raw) {
  let s = String(raw ?? "").trim().replace(/[^\d.,]/g, "");
  if (!s) return 0;

  const lastDot = s.lastIndexOf(".");
  const lastComma = s.lastIndexOf(",");

  if (lastDot > -1 && lastComma > -1) {
    const decimalSep = lastDot > lastComma ? "." : ",";
    const thousandSep = decimalSep === "." ? "," : ".";
    s = s.split(thousandSep).join("");
    const idx = s.lastIndexOf(decimalSep);
    s = s.slice(0, idx) + "." + s.slice(idx + 1);
  } else if (lastComma > -1) {
    const parts = s.split(",");
    const last = parts[parts.length - 1];
    s = parts.length === 2 && last.length !== 3 ? parts.join(".") : parts.join("");
  } else if (lastDot > -1) {
    const parts = s.split(".");
    if (parts.length === 2) {
      s = parts[1].length === 3 && parts[0].length <= 3 ? parts.join("") : s;
    } else {
      // 审计批次5 W8：纯点分隔、末段恰 3 位、前面各段 1–3 位（千分位首组
      // 就是 1–3 位，如 1.000.000）按千分位剥除，否则「1.000.000」会解析成 1000。
      const last = parts[parts.length - 1];
      const isThousands =
        last.length === 3 &&
        parts.slice(0, -1).every((p) => p.length >= 1 && p.length <= 3);
      if (isThousands) {
        s = parts.join("");
      } else {
        s = parts.slice(0, -1).join("") + "." + last;
      }
    }
  }

  const n = Number(s);
  return Number.isFinite(n) ? n : 0;
}

export function toMoney(value) {
  const n = Number(value);
  if (!Number.isFinite(n)) return 0;
  return Math.round((n + Number.EPSILON) * 100) / 100;
}

/** 千分位数字（不含符号），按当前界面语言本地化 */
export function formatNumber(value, decimals = 2) {
  const n = Number(value);
  const formatter = getNumberFormat(locale(), decimals);
  if (!Number.isFinite(n)) {
    return formatter.format(0);
  }
  return formatter.format(n);
}

/**
 * 机器可读数字：固定点小数、可选千分位，不受界面语言影响。
 * CSV、导入模板等场景使用，避免随语言变成 "1.234,56"。
 */
export function formatPlainNumber(value, decimals = 2, { grouping = false } = {}) {
  const n = Number(value);
  if (!Number.isFinite(n)) return (0).toFixed(decimals);
  return grouping
    ? getNumberFormat("en-US", decimals).format(n)
    : n.toFixed(decimals);
}

/**
 * 美元金额
 * @param {number} value
 * @param {{ withSymbol?: boolean, decimals?: number }} [options]
 * @returns {string} "$1.234,56" / "1.234,56"
 */
export function formatMoney(value, options = {}) {
  const { withSymbol = true, decimals = 2 } = options;
  const body = formatNumber(toMoney(value), decimals);
  return withSymbol ? `$${body}` : body;
}

/**
 * 紧凑美元金额：首页/卡片用，详情仍用 formatMoney 显示完整值。
 * 例：$141,7K / $68,3M
 */
export function formatCompactMoney(value, options = {}) {
  const { withSymbol = true } = options;
  const n = Number(value);
  if (!Number.isFinite(n)) return withSymbol ? "$0,00" : "0,00";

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
  const body = `${getNumberFormat(locale(), decimals).format(scaled)}${suffix}`;
  return `${withSymbol ? "$" : ""}${n < 0 ? "-" : ""}${body}`;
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
 * @returns {string} "Bs. 18.000,00"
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
