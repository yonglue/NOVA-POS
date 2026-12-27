// @ts-check
/**
 * 统一搜索匹配（前端本地版，与 app/utils/search_text.py 规则一致）。
 *
 * 规则：
 * - 小写 + 去重音 + 标点当空格
 * - 词内按「字母段 / 数字段」切开：350ml → 350 | ml
 * - 查询词每个词只要命中「某个词的前缀」即可，顺序不限；前缀不中退回词内包含
 * - 返回分数用于排序；0 分即不匹配
 *
 * 旧行为兼容：query 为空返回 1（“不过滤”）；Código 尾号这类连写串仍可命中。
 */

// 商品搜索统一字段：收银、库存、调价共用核心字段；库存额外保留上下文。
export const PRODUCT_SEARCH_FIELDS = Object.freeze([
  "code",
  "name",
  "brand",
  "cross_references",
]);
export const PRODUCT_SEARCH_FIELDS_WITH_CONTEXT = Object.freeze([
  ...PRODUCT_SEARCH_FIELDS,
  "category",
  "bin_location",
]);

const GENERIC_BRANDS = new Set(["general", "generico"]);
const GENERIC_CATEGORY_PREFIXES = ["sin categor", "未分类", "uncategorized"];

export function normalizeSearchText(value) {
  return String(value ?? "")
    .normalize("NFD")
    .replace(/\p{Diacritic}/gu, "")
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, " ")
    .trim();
}

export function splitSearchWords(value) {
  const normalized = normalizeSearchText(value);
  return normalized.match(/[a-z]+|[0-9]+/g) || [];
}

function collectWords(item, fields) {
  const words = [];
  const seen = new Set();
  for (const field of fields) {
    const raw = item?.[field];
    if (raw === null || raw === undefined) continue;
    if (field === "brand" && GENERIC_BRANDS.has(normalizeSearchText(raw))) continue;
    if (
      field === "category" &&
      GENERIC_CATEGORY_PREFIXES.some((prefix) => normalizeSearchText(raw).startsWith(prefix))
    ) {
      continue;
    }
    for (const word of splitSearchWords(raw)) {
      if (!seen.has(word)) {
        seen.add(word);
        words.push(word);
      }
    }
  }
  return words;
}

export function querySearchTokens(query) {
  const tokens = [];
  for (const word of splitSearchWords(query)) {
    if (!tokens.includes(word)) tokens.push(word);
  }
  return tokens.slice(0, 8);
}

function wordScore(token, words, key) {
  const weight = token.length <= 2 ? 0.5 : 1;
  if (words.includes(token)) return 4 * weight;
  if (words.some((word) => word.startsWith(token))) return 3 * weight;
  if (key.includes(token)) return 2 * weight;
  return 0;
}

/**
 * 单条数据打分：精确词 > 前缀 > 词内包含 > 去分隔符连写包含。
 * query 为空时返回 1，保持“不过滤”的旧行为；0 表示不匹配。
 */
export function smartSearchScore(item, query, fields) {
  if (!query || !String(query).trim()) return 1;
  const tokens = querySearchTokens(query);
  if (!tokens.length) return 1;

  const words = collectWords(item, fields);
  if (!words.length) return 0;
  const key = words.join(" ");
  const compactKey = key.replace(/\s/g, "");

  let score = 0;
  if (` ${key} `.includes(` ${tokens.join(" ")} `)) score += 10;
  for (const token of tokens) {
    const base = wordScore(token, words, key);
    if (base > 0) {
      score += base;
    } else if (compactKey.includes(token)) {
      score += 1;
    } else {
      return 0; // 有词不命中就不匹配（AND）
    }
  }
  if (Number(item?.stock) > 0) score += 0.5;
  return score;
}

/** 兼容旧接口：只判断是否匹配。 */
export function matchSmartSearch(item, query, fields) {
  return smartSearchScore(item, query, fields) > 0;
}

/** 过滤 + 按匹配分排序，供列表 / 搜索面板使用。 */
export function filterBySmartSearch(items, query, fields, limit = Infinity) {
  if (!query || !String(query).trim()) return [];
  return (items || [])
    .map((item) => ({ item, score: smartSearchScore(item, query, fields) }))
    .filter((entry) => entry.score > 0)
    .sort((a, b) => b.score - a.score)
    .slice(0, limit)
    .map((entry) => entry.item);
}

/** 编辑距离：用于容忍 1~2 个字母的拼写错误。 */
function editDistance(a, b) {
  const s = String(a || "");
  const t = String(b || "");
  if (s === t) return 0;
  if (!s.length) return t.length;
  if (!t.length) return s.length;
  if (Math.abs(s.length - t.length) > 2) return 3;
  let prev = Array.from({ length: t.length + 1 }, (_, i) => i);
  for (let i = 1; i <= s.length; i++) {
    const cur = [i];
    for (let j = 1; j <= t.length; j++) {
      cur[j] = Math.min(
        prev[j] + 1,
        cur[j - 1] + 1,
        prev[j - 1] + (s[i - 1] === t[j - 1] ? 0 : 1),
      );
    }
    prev = cur;
  }
  return prev[t.length];
}

function fuzzyWordScore(token, words, key) {
  const direct = wordScore(token, words, key);
  if (direct > 0) return direct;
  // 太短的词不做拼写容错，避免 "j" / "ca" 命中一大片。
  if (token.length < 4) return 0;
  const tolerance = token.length >= 7 ? 2 : 1;
  let best = 0;
  for (const word of words) {
    if (Math.abs(word.length - token.length) > tolerance) continue;
    const distance = editDistance(token, word);
    if (distance <= tolerance) {
      best = Math.max(best, 2.6 - distance * 0.7);
    }
  }
  return best;
}

/**
 * 客户/名录专用模糊搜索：
 * - 保留精确、前缀、包含匹配；
 * - 额外容忍 1 个字母错误（长词 2 个），例如 "peres" → "perez"；
 * - 查询为空返回全部，方便客户弹窗直接浏览。
 */
export function fuzzySearchScore(item, query, fields) {
  if (!query || !String(query).trim()) return 1;
  const tokens = querySearchTokens(query);
  if (!tokens.length) return 1;

  const words = collectWords(item, fields);
  if (!words.length) return 0;
  const key = words.join(" ");
  const compactKey = key.replace(/\s/g, "");

  let score = 0;
  if (` ${key} `.includes(` ${tokens.join(" ")} `)) score += 12;
  for (const token of tokens) {
    const base = fuzzyWordScore(token, words, key);
    if (base > 0) {
      score += base;
    } else if (compactKey.includes(token)) {
      score += 1;
    } else {
      return 0;
    }
  }
  return score;
}

export function filterByFuzzySearch(items, query, fields, limit = Infinity) {
  if (!query || !String(query).trim()) return [...(items || [])];
  return (items || [])
    .map((item) => ({ item, score: fuzzySearchScore(item, query, fields) }))
    .filter((entry) => entry.score > 0)
    .sort((a, b) => b.score - a.score)
    .slice(0, limit)
    .map((entry) => entry.item);
}
