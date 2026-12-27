/**
 * 打印格式模板的前端缓存（读多写少）。
 *
 * - 打印路径只做同步读取 readPrintTemplateLayout()，拿不到就回退内置版式，绝不阻塞出票；
 * - refreshPrintTemplate() 负责从 /api/print-templates 拉取并写入 memory + localStorage 缓存；
 * - 只有 source === "custom" 的模板才返回 body：内置默认仍走各渲染器原有代码，保证零变化。
 */

import { ref } from "vue";
import { printTemplatesApi } from "../api/printTemplates";

const CACHE_PREFIX = "nova.printTemplate.v2:";
const DEFAULT_MAX_AGE_MS = 60000;

const memory = new Map();
const inflight = new Map();

/** 缓存版本号：设置页保存/发布/恢复默认后 +1，相关预览可 watch 它。 */
export const printTemplateRevision = ref(0);

const cacheKey = (docType, paper, renderer) => `${CACHE_PREFIX}${docType}:${paper}:${renderer}`;

// 后端把热敏小票 80/58mm 的 html 与 escpos 存成同一份模板（统一落 html 键，escpos 只是别名）。
// 前端缓存跟后端同口径：任一渲染器写入时同步两个键，避免设置页保存新模板后实打还命中旧缓存。
const SHARED_THERMAL_PAPERS = new Set(["thermal80", "thermal58"]);
export const rendererAliases = (docType, paper, renderer) =>
  docType === "sales_receipt" &&
  SHARED_THERMAL_PAPERS.has(paper) &&
  (renderer === "html" || renderer === "escpos")
    ? ["html", "escpos"]
    : [renderer];

const storage = () => {
  try {
    return typeof localStorage !== "undefined" ? localStorage : null;
  } catch {
    return null;
  }
};

const readStored = (key) => {
  const ls = storage();
  if (!ls) return null;
  try {
    const raw = ls.getItem(key);
    if (!raw) return null;
    const entry = JSON.parse(raw);
    return entry && typeof entry === "object" ? entry : null;
  } catch {
    return null;
  }
};

const writeStored = (key, entry) => {
  const ls = storage();
  if (!ls) return;
  try {
    ls.setItem(key, JSON.stringify(entry));
  } catch {
    // 存储配额满 / 隐私模式：只保留内存缓存。
  }
};

const entryFor = (docType, paper, renderer) => {
  for (const r of rendererAliases(docType, paper, renderer)) {
    const key = cacheKey(docType, paper, r);
    const hit = memory.get(key) || readStored(key);
    if (hit) return hit;
  }
  return null;
};

/** 把一条模板记录（GET 响应）写入缓存；热敏小票 html/escpos 共享同一份记录。 */
export const cachePrintTemplateRecord = (docType, paper, renderer, record) => {
  if (!record) return;
  const entry = { record, fetchedAt: Date.now() };
  for (const r of rendererAliases(docType, paper, renderer)) {
    const key = cacheKey(docType, paper, r);
    memory.set(key, entry);
    writeStored(key, entry);
  }
  printTemplateRevision.value += 1;
};

/** 清空全部模板缓存（退出登录时调用）。 */
export const clearPrintTemplateCache = () => {
  memory.clear();
  const ls = storage();
  if (ls) {
    try {
      const keys = [];
      for (let i = 0; i < ls.length; i += 1) {
        const k = ls.key(i);
        if (k && k.startsWith(CACHE_PREFIX)) keys.push(k);
      }
      keys.forEach((k) => ls.removeItem(k));
    } catch {
      // ignore
    }
  }
  inflight.clear();
  printTemplateRevision.value += 1;
};

const layoutOf = (entry) =>
  entry && entry.record && entry.record.source === "custom" && entry.record.body ? entry.record.body : null;

/** 同步读取生效模板 body；内置默认或没有缓存 → null（走旧渲染路径）。 */
export const readPrintTemplateLayout = (docType, paper, renderer) =>
  layoutOf(entryFor(docType, paper, renderer));

/**
 * 刷新并返回生效模板 body。
 * maxAgeMs 内直接用缓存；请求失败保留旧缓存，不会抛错打断打印。
 */
export const refreshPrintTemplate = async (
  docType,
  paper,
  renderer,
  { maxAgeMs = DEFAULT_MAX_AGE_MS, force = false } = {},
) => {
  const key = cacheKey(docType, paper, renderer);
  const cached = entryFor(docType, paper, renderer);
  if (!force && cached && Date.now() - Number(cached.fetchedAt || 0) < maxAgeMs) {
    return layoutOf(cached);
  }
  if (inflight.has(key)) return inflight.get(key);

  const task = (async () => {
    try {
      const record = await printTemplatesApi.get(docType, paper, renderer);
      cachePrintTemplateRecord(docType, paper, renderer, record);
      return layoutOf({ record });
    } catch {
      return layoutOf(cached);
    } finally {
      inflight.delete(key);
    }
  })();
  inflight.set(key, task);
  return task;
};

export function usePrintTemplate() {
  return {
    revision: printTemplateRevision,
    readLayout: readPrintTemplateLayout,
    refresh: refreshPrintTemplate,
    cache: cachePrintTemplateRecord,
    clear: clearPrintTemplateCache,
  };
}