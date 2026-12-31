const normLabel = (value) => String(value || "").trim().toUpperCase();
const normLabelBrand = (value) => normLabel(value || "GENERAL") || "GENERAL";

export function parseLabelLine(original) {
  const line = String(original || "").trim();
  const cells = line.split(/[\t,;]+/).map((cell) => cell.trim()).filter(Boolean);
  let code = cells[0] || "";
  let quantity = 1;
  let brand = "";

  if (cells.length === 1) {
    const match = line.match(/^(.+?)\s+(\d+)\s*$/);
    if (match) {
      code = match[1].trim();
      quantity = Number(match[2]);
    }
  } else if (cells.length > 1) {
    const numericIndexes = cells
      .map((cell, index) => (index > 0 && /^\d+(?:[.,]\d+)?$/.test(cell) ? index : -1))
      .filter((index) => index >= 0);
    if (numericIndexes.length) {
      const qtyIndex = numericIndexes[numericIndexes.length - 1];
      quantity = Number(cells[qtyIndex].replace(",", "."));
      brand = cells
        .slice(1)
        .filter((_, offset) => offset + 1 !== qtyIndex)
        .join(" ")
        .trim();
    } else {
      brand = cells.slice(1).join(" ").trim();
    }
  }
  return { code, quantity, brand, raw: line };
}

export function resolveLabelList(raw, catalogParts = []) {
  const index = new Map();
  const add = (key, part) => {
    const code = normLabel(key);
    if (!code) return;
    const list = index.get(code) || [];
    if (!list.includes(part)) list.push(part);
    index.set(code, list);
  };
  for (const part of catalogParts || []) {
    add(part?.code, part);
    add(part?.internal_code, part);
  }

  const rows = [];
  const missing = [];
  const ambiguous = [];
  const invalid = [];

  for (const original of String(raw || "").split(/\r?\n/)) {
    if (!original.trim()) continue;
    const line = parseLabelLine(original);
    if (!line.code) continue;
    if (!Number.isFinite(line.quantity) || line.quantity <= 0) {
      invalid.push(line.raw);
      continue;
    }
    const candidates = index.get(normLabel(line.code)) || [];
    let part = null;
    if (line.brand) {
      const brand = normLabelBrand(line.brand);
      const exact = candidates.filter((candidate) => normLabelBrand(candidate.brand) === brand);
      if (exact.length === 1) part = exact[0];
      else if (exact.length > 1) {
        ambiguous.push({ line: line.raw, code: line.code, count: exact.length });
        continue;
      } else {
        missing.push(line.raw);
        continue;
      }
    } else if (candidates.length === 1) {
      part = candidates[0];
    } else if (candidates.length > 1) {
      ambiguous.push({ line: line.raw, code: line.code, count: candidates.length });
      continue;
    } else {
      missing.push(line.raw);
      continue;
    }
    const count = Math.max(1, Math.min(99, Math.trunc(line.quantity) || 1));
    for (let i = 0; i < count; i += 1) rows.push(part);
  }

  return { rows, missing, ambiguous, invalid };
}
