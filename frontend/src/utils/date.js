// @ts-check
// src/utils/date.js
// 日期/时间格式化工具 —— 委内瑞拉市场，固定 es-VE
//
// 保留第三参数 _lang 以维持函数签名兼容（receipt.js 等调用点传入），
// 内部不再使用，统一输出 es-VE 格式。

const LOCALE = "es-VE";

// 保留 localeFor 导出以维持外部 API 兼容
export function localeFor() {
  return LOCALE;
}

export function localeDate(input = new Date(), opts, _lang) {
  const d = input instanceof Date ? input : new Date(input);
  return d.toLocaleDateString(LOCALE, opts);
}

export function localeDateTime(input = new Date(), opts, _lang) {
  const d = input instanceof Date ? input : new Date(input);
  return d.toLocaleString(LOCALE, opts);
}
