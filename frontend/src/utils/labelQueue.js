// @ts-check
// 标签打印清单：独立于表格勾选，跨搜索/筛选保留。
// 队列项只存商品 id 与份数；打印时再与最新 partsList 合并，避免价格/名称过期。

export const LABEL_QUEUE_MAX_COPIES = 99;

function parseLabelPartId(value) {
  if (value === null || value === undefined || value === "" || typeof value === "boolean") {
    return null;
  }
  const id = Number(value);
  if (!Number.isFinite(id) || id <= 0) return null;
  return id;
}

export function clampLabelCopies(value) {
  const n = Math.trunc(Number(value));
  if (!Number.isFinite(n) || n < 1) return 1;
  return Math.min(LABEL_QUEUE_MAX_COPIES, n);
}

export function normalizeLabelQueue(value) {
  if (!Array.isArray(value)) return [];
  const seen = new Set();
  const result = [];
  for (const item of value) {
    const id = parseLabelPartId(item?.id);
    if (id === null || seen.has(id)) continue;
    seen.add(id);
    result.push({ id, copies: clampLabelCopies(item?.copies) });
  }
  return result;
}

export function addLabelQueueItem(queue, partId) {
  const id = parseLabelPartId(partId);
  if (id === null) return { queue: normalizeLabelQueue(queue), added: false };
  const list = normalizeLabelQueue(queue);
  if (list.some((item) => item.id === id)) return { queue: list, added: false };
  return { queue: [...list, { id, copies: 1 }], added: true };
}

export function addLabelQueueItems(queue, partIds) {
  let list = normalizeLabelQueue(queue);
  let added = 0;
  const seen = new Set();
  for (const rawId of partIds || []) {
    const id = parseLabelPartId(rawId);
    if (id === null || seen.has(id)) continue;
    seen.add(id);
    if (list.some((item) => item.id === id)) continue;
    list = [...list, { id, copies: 1 }];
    added += 1;
  }
  return { queue: list, added };
}

export function updateLabelQueueCopies(queue, partId, copies) {
  const id = parseLabelPartId(partId);
  return normalizeLabelQueue(queue).map((item) =>
    item.id === id ? { ...item, copies: clampLabelCopies(copies) } : item,
  );
}

export function removeLabelQueueItem(queue, partId) {
  const id = parseLabelPartId(partId);
  return normalizeLabelQueue(queue).filter((item) => item.id !== id);
}

export function labelQueueTotalCopies(queue) {
  return normalizeLabelQueue(queue).reduce((sum, item) => sum + item.copies, 0);
}

export function buildLabelQueueEntries(queue, partsList) {
  const byId = new Map((partsList || []).map((part) => [Number(part?.id), part]));
  const entries = [];
  for (const item of normalizeLabelQueue(queue)) {
    const part = byId.get(item.id);
    if (!part) continue;
    entries.push({ part, copies: item.copies });
  }
  return entries;
}

export function buildLabelPrintParts(entries) {
  const parts = [];
  for (const entry of entries || []) {
    if (!entry?.part) continue;
    const copies = clampLabelCopies(entry.copies);
    for (let i = 0; i < copies; i += 1) parts.push(entry.part);
  }
  return parts;
}
