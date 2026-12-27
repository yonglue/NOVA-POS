// @ts-check
// 客户名称/资料统一展示工具：桌面列表、详情弹窗与移动端共用，避免各处各写一套截断规则。
import { formatNumber } from "./money";

function simplifyName(value) {
  return String(value || "")
    .toLowerCase()
    .normalize("NFD")
    .replace(/[\u0300-\u036f]/g, "")
    .replace(/[^a-z0-9]+/g, " ")
    .replace(/\b(ca|cia|sa|srl)\b/g, "")
    .replace(/\s+/g, " ")
    .trim();
}

/** 去掉旧数据里 "NAME (NAME)" 或 "(NAME, C.A)" 这类重复括号后缀。 */
export function cleanClientName(name) {
  const raw = String(name || "").trim().replace(/\s+/g, " ");
  const match = raw.match(/^(.+?)\s*\((.+)\)\s*$/);
  if (!match) return raw;
  const outer = match[1].trim();
  const inner = match[2].trim();
  const a = simplifyName(outer);
  const b = simplifyName(inner);
  if (a && b && (a === b || a.startsWith(b) || b.startsWith(a))) return outer;
  return raw;
}

/** 主名称：优先店名；没有店名时用清理重复括号后的客户名。 */
export function clientDisplayName(client) {
  const store = cleanClientName(client?.store_name);
  if (store) return store;
  return cleanClientName(client?.name) || "-";
}

/** 副名称：仅当店名与法定名确实不同时显示，避免重复占行。 */
export function clientSecondaryName(client) {
  const store = cleanClientName(client?.store_name);
  const legal = cleanClientName(client?.name);
  if (!store || !legal) return "";
  return store.toLowerCase() === legal.toLowerCase() ? "" : legal;
}

/** 客户折扣最多显示两位小数，整数不拖 4 位零。 */
export function formatDiscountPercent(value) {
  const n = Number(value || 0);
  if (!Number.isFinite(n) || n === 0) return "0%";
  return `${formatNumber(n, Number.isInteger(n) ? 0 : 2)}%`;
}
