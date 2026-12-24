/**
 * 移动端统一扫码查询入口：在线走 /api/parts/search（含 UPC/EAN 变体重试），
 * 失败或离线时回退本地缓存；精确编码/交叉引用优先由 prioritizeScannedParts 统一处理。
 */
import { getAllParts, putParts } from "../offline/db";
import { fetchMobileCached, isMobileOnline } from "./offline";
import {
  barcodeQueryVariants,
  cleanScannedCode,
  fallbackCachedPartSearch,
  findExactCodeMatch,
  prioritizeScannedParts,
} from "./inventoryOps";

function mergeUniqueParts(target, items) {
  const seen = new Set(target.map((item) => item?.id ?? `${item?.code || ""}|${item?.name || ""}`));
  for (const item of Array.isArray(items) ? items : []) {
    const key = item?.id ?? `${item?.code || ""}|${item?.name || ""}`;
    if (seen.has(key)) continue;
    seen.add(key);
    target.push(item);
  }
}

/**
 * @returns {Promise<{code: string, items: Array, fromCache: boolean, offline: boolean, error: Error|null}>}
 */
export async function searchByBarcode(rawCode, { timeoutMs = 6000 } = {}) {
  const code = cleanScannedCode(rawCode);
  if (!code) return { code: "", items: [], fromCache: false, offline: false, error: null };

  const variants = barcodeQueryVariants(code);
  let items = [];
  let fromCache = false;
  let networkError = null;

  for (const variant of variants) {
    try {
      const res = await fetchMobileCached(`/api/parts/search?q=${encodeURIComponent(variant)}`, { timeoutMs });
      if (!res.ok) throw new Error("search_failed");
      const data = res.data;
      const nextItems = Array.isArray(data) ? data : (data?.items || []);
      if (res.fromCache) fromCache = true;
      if (nextItems.length > 0) {
        mergeUniqueParts(items, nextItems);
        void putParts(nextItems).catch(() => {});
        if (findExactCodeMatch(nextItems, code)) break;
      }
    } catch (error) {
      networkError = error;
      break;
    }
  }

  if (items.length === 0) {
    let cached = [];
    try {
      cached = await getAllParts();
    } catch (error) {
      cached = [];
    }
    for (const variant of variants) {
      const found = fallbackCachedPartSearch(cached, variant);
      if (found.length > 0) {
        items = found;
        fromCache = true;
        break;
      }
    }
  }

  const prioritized = prioritizeScannedParts(items, code);
  const offline = !isMobileOnline.value;
  if (networkError && prioritized.length === 0) {
    if (offline) {
      return { code, items: [], fromCache: true, offline: true, error: null };
    }
    return { code, items: [], fromCache, offline: false, error: networkError };
  }
  return { code, items: prioritized, fromCache, offline, error: null };
}