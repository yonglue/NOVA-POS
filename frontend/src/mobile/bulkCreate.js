import { formatPlainNumber } from "../utils/money";

export const normalizeBulkCode = (value) => String(value ?? "").trim().toUpperCase();
export const normalizeBulkBrand = (value) => String(value ?? "").trim().toUpperCase() || "GENERAL";

export const normalizeBulkPack = (value) => {
  const text = String(value ?? "").trim();
  const lower = text.toLowerCase();
  if (!text || ["sin empaque", "ninguno", "none", "-", "—", "unidad"].includes(lower)) return "";
  return text;
};

export const parseBulkNum = (value) => {
  if (value === null || value === undefined || value === "") return null;
  if (typeof value === "number") return Number.isFinite(value) ? value : null;
  let text = String(value).trim();
  if (!text) return null;
  text = String(text)
    .replace(/US\$/gi, "")
    .replace(/\$/g, "")
    .replace(/USD/gi, "")
    .replace(/%/g, "")
    .replace(/\s/g, "");
  if (text.includes(",") && text.includes(".")) {
    text = text.lastIndexOf(",") > text.lastIndexOf(".")
      ? text.replace(/\./g, "").replace(",", ".")
      : text.replace(/,/g, "");
  } else if (text.includes(",")) {
    text = text.replace(",", ".");
  }
  const num = Number(text);
  return Number.isFinite(num) ? num : null;
};

export const roundBulk2 = (value) => Math.round((Number(value) + Number.EPSILON) * 100) / 100;

export const createBulkUidFactory = (start = 1) => {
  let seed = start;
  return () => seed++;
};

export function mapBulkRow(data = {}, uid) {
  const code = normalizeBulkCode(data.code ?? data.code ?? "");
  const name = String(data.name ?? data.description ?? "").trim();
  const brand = normalizeBulkBrand(data.brand);
  const cost = parseBulkNum(data.cost_price ?? data.cost ?? data.costo) ?? 0;
  let price = parseBulkNum(data.price ?? data.precio ?? data.sale);
  let margin = parseBulkNum(data.margin_pct ?? data.margin ?? data.margen);
  if ((price === null || price <= 0) && cost > 0) {
    const useMargin = margin === null ? 35 : margin;
    price = roundBulk2(cost * (1 + useMargin / 100));
    margin = useMargin;
  }
  if ((margin === null || margin === undefined) && cost > 0 && price > 0) {
    margin = roundBulk2((price / cost - 1) * 100);
  }
  let ivaPct;
  if (data.iva_pct !== undefined && data.iva_pct !== null && data.iva_pct !== "") {
    ivaPct = parseBulkNum(data.iva_pct) ?? 16;
  } else {
    const rawTax = parseBulkNum(data.tax_rate);
    if (rawTax === null) ivaPct = 16;
    else if (rawTax <= 1) ivaPct = Math.round(rawTax * 100);
    else ivaPct = Math.round(rawTax);
  }
  const pack = normalizeBulkPack(data.packaging_unit ?? data.empaque ?? data.pack);
  const qty = parseBulkNum(data.packaging_qty ?? data.unitsPerPack);
  return {
    uid,
    code,
    name,
    brand,
    category: String(data.category ?? data.categoria ?? "").trim() || "Sin categoría",
    base_unit: String(data.base_unit ?? data.unit ?? data.unidad ?? "").trim() || "Unidad",
    packaging_unit: pack,
    packaging_qty: String(pack && qty && qty >= 1 ? Math.trunc(qty) : 1),
    iva_pct: String(Math.max(0, Math.min(100, ivaPct))),
    cost_price: formatPlainNumber(cost, 2),
    margin_pct: margin === null || margin === undefined ? "35" : String(margin),
    price: formatPlainNumber(price ?? 0, 2),
  };
}

const stripAccents = (value) =>
  String(value || "")
    .normalize("NFKD")
    .replace(/[\u0300-\u036f]/g, "")
    .toLowerCase()
    .replace(/[^0-9a-z]+/g, "");

const HEADER_ALIASES = {
  code: ["codigo", "codigoproducto", "codigoarticulo", "referencia", "sku", "code"],
  name: ["descripcion", "nombre", "producto", "name", "descripcionproducto"],
  brand: ["marca", "brand"],
  category: ["categoria", "category"],
  base_unit: ["unidad", "unidaddeventa", "unidadbase", "baseunit"],
  packaging_unit: ["empaque", "unidaddeempaque", "empacado", "packaging", "packagingunit"],
  packaging_qty: ["udsporempaque", "udsemp", "udsxemp", "unidadesporempaque", "packagingqty"],
  iva_pct: ["iva", "ivapct", "ivatasa"],
  cost_price: ["costo", "costousd", "costoprecio", "costprice", "cost"],
  margin_pct: ["margen", "margenpct", "margin"],
  price: ["precio", "precioreg", "precioregular", "precioventa", "price", "precio venta"],
};

const splitDelimited = (line, delimiter) => {
  const out = [];
  let current = "";
  let quoted = false;
  for (let i = 0; i < line.length; i += 1) {
    const ch = line[i];
    if (ch === '"') {
      if (quoted && line[i + 1] === '"') {
        current += '"';
        i += 1;
      } else {
        quoted = !quoted;
      }
    } else if (ch === delimiter && !quoted) {
      out.push(current.trim());
      current = "";
    } else {
      current += ch;
    }
  }
  out.push(current.trim());
  return out;
};

const detectDelimiter = (line) => {
  const tabs = (line.match(/\t/g) || []).length;
  const semis = (line.match(/;/g) || []).length;
  const commas = (line.match(/,/g) || []).length;
  if (tabs >= semis && tabs >= commas && tabs > 0) return "\t";
  if (semis > commas) return ";";
  return ",";
};

export function parseBulkPasteRows(raw, nextUid = createBulkUidFactory()) {
  const lines = String(raw || "")
    .split(/\r?\n/)
    .map((line) => line.trim())
    .filter(Boolean);
  if (!lines.length) return [];
  const delimiter = detectDelimiter(lines[0]);
  const firstCells = splitDelimited(lines[0], delimiter);
  const headerMap = {};
  firstCells.forEach((cell, index) => {
    const key = stripAccents(cell);
    for (const [field, aliases] of Object.entries(HEADER_ALIASES)) {
      if (aliases.some((alias) => stripAccents(alias) === key)) {
        if (headerMap[field] === undefined) headerMap[field] = index;
        break;
      }
    }
  });
  const hasHeader = headerMap.code !== undefined && headerMap.name !== undefined;
  const positional = [
    "code",
    "name",
    "brand",
    "category",
    "base_unit",
    "packaging_unit",
    "packaging_qty",
    "iva_pct",
    "cost_price",
    "margin_pct",
    "price",
  ];
  const dataLines = hasHeader ? lines.slice(1) : lines;
  const out = [];
  for (const line of dataLines) {
    const cells = splitDelimited(line, detectDelimiter(line));
    if (!cells.some((cell) => cell !== "")) continue;
    const data = {};
    if (hasHeader) {
      for (const [field, index] of Object.entries(headerMap)) {
        data[field] = cells[index] ?? "";
      }
    } else {
      positional.forEach((field, index) => {
        if (cells[index] !== undefined) data[field] = cells[index];
      });
    }
    if (!String(data.code || "").trim() && !String(data.name || "").trim()) continue;
    out.push(mapBulkRow(data, nextUid()));
  }
  return out;
}

export const bulkPairKey = (row) =>
  `${normalizeBulkCode(row?.code)}|${normalizeBulkBrand(row?.brand)}`;

export function existingBulkPairs(existingParts = []) {
  const set = new Set();
  for (const part of existingParts || []) {
    if (!part?.code) continue;
    set.add(bulkPairKey(part));
  }
  return set;
}

export function validateBulkRows(rows = [], existingParts = [], { includeCost = true } = {}) {
  const existing = existingParts instanceof Set ? existingParts : existingBulkPairs(existingParts);
  const map = new Map();
  const seen = new Set();
  for (const row of rows) {
    const code = normalizeBulkCode(row.code);
    const name = String(row.name || "").trim();
    const key = bulkPairKey(row);
    if (!code) {
      map.set(row.uid, { type: "error", code: "missingCode" });
      continue;
    }
    if (seen.has(key)) {
      map.set(row.uid, { type: "error", code: "duplicate" });
      continue;
    }
    seen.add(key);
    if (existing.has(key)) {
      map.set(row.uid, { type: "existing", code: "existing" });
      continue;
    }
    if (!name) {
      map.set(row.uid, { type: "error", code: "missingName" });
      continue;
    }
    const cost = parseBulkNum(row.cost_price);
    const price = parseBulkNum(row.price);
    const iva = parseBulkNum(row.iva_pct);
    const qty = parseBulkNum(row.packaging_qty);
    if (includeCost && (cost === null || cost < 0)) {
      map.set(row.uid, { type: "error", code: "invalidCost" });
    } else if (price === null || price <= 0) {
      map.set(row.uid, { type: "error", code: "invalidPrice" });
    } else if (iva === null || iva < 0 || 100 < iva) {
      map.set(row.uid, { type: "error", code: "invalidIva" });
    } else if (row.packaging_unit && (qty === null || qty < 1 || Math.trunc(qty) !== qty)) {
      map.set(row.uid, { type: "error", code: "invalidUnits" });
    } else {
      map.set(row.uid, { type: "ready", code: "ready" });
    }
  }
  return map;
}

export function summarizeBulkRows(validationMap, rows = []) {
  let ready = 0;
  let existing = 0;
  let error = 0;
  for (const row of rows) {
    const type = validationMap.get(row.uid)?.type;
    if (type === "ready") ready += 1;
    else if (type === "existing") existing += 1;
    else error += 1;
  }
  return { ready, existing, error, total: rows.length };
}

export function buildBulkPayload(rows = [], validationMap, { includeCost = true } = {}) {
  return rows
    .filter((row) => {
      const type = validationMap.get(row.uid)?.type;
      return type === "ready" || type === "existing";
    })
    .map((row) => ({
      code: normalizeBulkCode(row.code),
      name: String(row.name || "").trim(),
      brand: normalizeBulkBrand(row.brand),
      category: row.category || "Sin categoría",
      base_unit: row.base_unit || "Unidad",
      packaging_unit: normalizeBulkPack(row.packaging_unit),
      packaging_qty: Math.max(1, Math.trunc(parseBulkNum(row.packaging_qty) || 1)),
      price: formatPlainNumber(parseBulkNum(row.price) ?? 0, 2),
      cost_price: formatPlainNumber(includeCost ? parseBulkNum(row.cost_price) ?? 0 : 0, 2),
      tax_rate: String((parseBulkNum(row.iva_pct) ?? 16) / 100),
    }));
}

export function applyBulkFormToRows(rows = [], form = {}, { includeCost = true } = {}) {
  const hasAny =
    Boolean(form.category) ||
    Boolean(form.unit) ||
    Boolean(form.pack) ||
    String(form.units ?? "") !== "" ||
    String(form.iva ?? "") !== "" ||
    (includeCost && String(form.margin ?? "") !== "");
  if (!hasAny) return { ok: false, code: "empty" };
  const units = parseBulkNum(form.units);
  if (String(form.units ?? "") !== "" && !(units >= 1 && Math.trunc(units) === units)) {
    return { ok: false, code: "invalidUnits" };
  }
  for (const row of rows) {
    if (form.category) row.category = form.category;
    if (form.unit) row.base_unit = form.unit;
    if (form.pack === "__none__") {
      row.packaging_unit = "";
      row.packaging_qty = "1";
    } else if (form.pack) {
      row.packaging_unit = form.pack;
      if (!(parseBulkNum(row.packaging_qty) >= 1)) row.packaging_qty = "1";
    }
    if (String(form.units ?? "") !== "" && units >= 1 && row.packaging_unit) {
      row.packaging_qty = String(units);
    }
    if (String(form.iva ?? "") !== "") row.iva_pct = String(form.iva);
    if (includeCost && String(form.margin ?? "") !== "") {
      row.margin_pct = String(form.margin);
      const cost = parseBulkNum(row.cost_price);
      if (cost !== null && cost >= 0) {
        row.price = String(roundBulk2(cost * (1 + Number(form.margin) / 100)));
      }
    }
  }
  return { ok: true, count: rows.length };
}