// @ts-check
// 业务日期固定按委内瑞拉时区（America/Caracas）切日。
// 只返回 YYYY-MM-DD 字符串，避免把 Caracas 日期再转回浏览器本地时区。
const VE_TIME_ZONE = "America/Caracas";

const keyFormatter = new Intl.DateTimeFormat("en-CA", {
  timeZone: VE_TIME_ZONE,
  year: "numeric",
  month: "2-digit",
  day: "2-digit",
});

export function veDateKey(date = new Date()) {
  const parts = Object.fromEntries(
    keyFormatter.formatToParts(date).map((part) => [part.type, part.value]),
  );
  return `${parts.year}-${parts.month}-${parts.day}`;
}

export function veAddDays(key, days) {
  const [year, month, day] = key.split("-").map(Number);
  return new Date(Date.UTC(year, month - 1, day + days))
    .toISOString()
    .slice(0, 10);
}

export function veMonthStart(key) {
  return `${key.slice(0, 7)}-01`;
}

export function veMonthEnd(key) {
  const [year, month] = key.split("-").map(Number);
  return new Date(Date.UTC(year, month, 0)).toISOString().slice(0, 10);
}

export function vePreviousMonthRange(key) {
  const [year, month] = key.split("-").map(Number);
  const start = new Date(Date.UTC(year, month - 2, 1))
    .toISOString()
    .slice(0, 10);
  const end = new Date(Date.UTC(year, month - 1, 0))
    .toISOString()
    .slice(0, 10);
  return { start, end };
}
