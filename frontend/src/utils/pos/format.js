// @ts-check
// src/utils/pos/format.js
import { formatMoney, formatBsAmount, formatNumber, toMoney } from "../money";

const usd = (value) => `$${formatMoney(value, { withSymbol: false })}`;
const bs = (value) => formatBsAmount(value);

export function fmtUsd(v) {
  return usd(v);
}

export function fmtBs(v) {
  return bs(v);
}

export function fmt2(v) {
  return formatMoney(v, { withSymbol: false });
}

export function fmtSigned(v) {
  const n = toMoney(v);
  return `${n >= 0 ? "+" : ""}${formatNumber(n, 2)}`;
}

/** 通用主货币格式化：输入的是 USD */
export function fmtPrimary(usdVal, rate, primary) {
  const n = toMoney(usdVal);
  if (primary === "USD") return usd(n);
  return bs(n * (Number(rate) || 1));
}

/** 支付通道-玻利瓦尔：输入的是 Bs */
export function fmtBsChannel(valBs, rate, primary) {
  const n = toMoney(valBs);
  if (primary === "USD") return `≈ $${formatMoney(n / (Number(rate) || 1), { withSymbol: false })}`;
  return bs(n);
}

/** 支付通道-美元：输入的是 USD */
export function fmtUsdChannel(valUsd, rate, primary) {
  const n = toMoney(valUsd);
  if (primary === "USD") return `≈ $${formatMoney(n, { withSymbol: false })}`;
  return `≈ ${bs(n * (Number(rate) || 1))}`;
}
