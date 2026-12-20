/**
 * 移动端库存作业的纯逻辑：扫码匹配、数量归一与三类请求载荷。
 * 页面只负责交互，接口契约和扫码优先级集中在这里，便于单测。
 */
import { allowsDecimalQty, normalizeQty } from "../utils/quantity";

export function normalizeBarcodeValue(value) {
  return String(value ?? "").trim().toUpperCase();
}

function splitCrossReferences(value) {
  if (Array.isArray(value)) return value;
  if (!value) return [];
  return String(value)
    .split(/[,;|\n]+/)
    .map((item) => item.trim())
    .filter(Boolean);
}

export function partCodeValues(part) {
  const values = new Set();
  const singleFields = [
    part?.oem,
    part?.internal_code,
    part?.internalCode,
    part?.code,
    part?.barcode,
    part?.sku,
    part?.supplier_code,
  ];
  for (const raw of singleFields) {
    const code = normalizeBarcodeValue(raw);
    if (code) values.add(code);
  }
  for (const raw of splitCrossReferences(part?.cross_references ?? part?.crossReferences)) {
    const code = normalizeBarcodeValue(raw);
    if (code) values.add(code);
  }
  return values;
}

export function partMatchesCode(part, code) {
  const target = normalizeBarcodeValue(code);
  if (!target) return false;
  return partCodeValues(part).has(target);
}

/** 精确编码匹配排前面，其余服务端模糊结果保持原顺序。 */
export function prioritizeScannedParts(items, code) {
  const list = Array.isArray(items) ? items : [];
  const exact = [];
  const rest = [];
  for (const part of list) {
    if (partMatchesCode(part, code)) exact.push(part);
    else rest.push(part);
  }
  return [...exact, ...rest];
}

export function findExactCodeMatch(items, code) {
  return (Array.isArray(items) ? items : []).find((part) => partMatchesCode(part, code)) || null;
}

/** 条码/手输编码没有精确命中时，仅当服务端只返回一个结果才自动采用。 */
export function resolveScannedPart(items, code) {
  const list = Array.isArray(items) ? items : [];
  const exact = findExactCodeMatch(list, code);
  if (exact) return exact;
  if (list.length === 1) return list[0];
  return null;
}

export function fallbackCachedPartSearch(cachedParts, code) {
  const target = normalizeBarcodeValue(code);
  if (!target) return [];
  const list = Array.isArray(cachedParts) ? cachedParts : [];
  const exact = list.filter((part) => partMatchesCode(part, target));
  if (exact.length > 0) return exact;
  return list
    .filter((part) => {
      const haystack = [
        part?.oem,
        part?.name,
        part?.brand,
        part?.internal_code,
        ...splitCrossReferences(part?.cross_references),
      ]
        .map((value) => normalizeBarcodeValue(value))
        .join(" ");
      return haystack.includes(target);
    })
    .slice(0, 20);
}

export function normalizeOpsQuantity(part, value, { min = 1 } = {}) {
  return normalizeQty(value, {
    allowDecimal: allowsDecimalQty(part),
    min,
  });
}

export function buildStockInPayload(lines, requestId) {
  return {
    request_id: requestId,
    items: (Array.isArray(lines) ? lines : [])
      .map((line) => ({
        part_id: Number(line?.part?.id ?? line?.part_id),
        quantity: Number(line?.quantity),
      }))
      .filter((item) => Number.isFinite(item.part_id) && item.quantity > 0),
  };
}

export function buildStockOutPayload(lines, { reason, reference, requestId } = {}) {
  return {
    direction: "OUT",
    reason: String(reason || "").trim(),
    reference: String(reference || "").trim(),
    request_id: requestId,
    items: (Array.isArray(lines) ? lines : [])
      .map((line) => ({
        part_id: Number(line?.part?.id ?? line?.part_id),
        quantity: Number(line?.quantity),
        unit: "base",
        unit_price: 0,
      }))
      .filter((item) => Number.isFinite(item.part_id) && item.quantity > 0),
  };
}

export function buildAuditPayload(entries, { reason, note, requestId } = {}) {
  const cleanReason = String(reason || "").trim();
  const cleanNote = String(note || "").trim();
  return {
    reason: cleanReason,
    note: cleanNote,
    request_id: requestId,
    items: (Array.isArray(entries) ? entries : [])
      .map((entry) => ({
        part_id: Number(entry?.part?.id ?? entry?.part_id),
        expected_stock: Number(entry?.expected_stock ?? 0),
        actual_stock: Number(entry?.actual_stock ?? 0),
        reason: cleanReason,
      }))
      .filter((item) => Number.isFinite(item.part_id)),
  };
}

export function auditLineDiff(entry) {
  const diff = Number(entry?.actual_stock ?? 0) - Number(entry?.expected_stock ?? 0);
  if (!Number.isFinite(diff)) return 0;
  return Math.round(diff * 1000) / 1000;
}

export function auditEntriesHaveDiff(entries) {
  return (Array.isArray(entries) ? entries : []).some((entry) => auditLineDiff(entry) !== 0);
}