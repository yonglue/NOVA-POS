import JsBarcode from "jsbarcode";
import { formatBs, formatMoney } from "../utils/money";
import { isValidEan13 } from "../utils/barcode";

// 与 PC 端 PartLabelModal 保持一致的竖版价格标签预设。
export const LABEL_PRESETS = [
  {
    id: "compact",
    label: "30 × 50",
    w: 30,
    h: 50,
    padding: 1.5,
    nameSize: 7.2,
    nameLines: 2,
    nameHeight: 9,
    barcodeMaxH: 11,
    oemSize: 5.8,
    priceSize: 10.6,
    typeSize: 5.4,
    a4Cols: 6,
    a4Rows: 5,
    gapX: 2.8,
    gapY: 3,
    previewBarcodeH: 22,
    previewBarcodeW: 0.8,
  },
  {
    id: "standard",
    label: "40 × 60",
    w: 40,
    h: 60,
    padding: 2,
    nameSize: 8.6,
    nameLines: 3,
    nameHeight: 12,
    barcodeMaxH: 14,
    oemSize: 6.6,
    priceSize: 13,
    typeSize: 6,
    a4Cols: 4,
    a4Rows: 4,
    gapX: 6,
    gapY: 6,
    previewBarcodeH: 28,
    previewBarcodeW: 1.0,
  },
  {
    id: "large",
    label: "50 × 70",
    w: 50,
    h: 70,
    padding: 2.2,
    nameSize: 9.6,
    nameLines: 3,
    nameHeight: 15,
    barcodeMaxH: 17,
    oemSize: 7.2,
    priceSize: 15,
    typeSize: 6.6,
    a4Cols: 3,
    a4Rows: 3,
    gapX: 6,
    gapY: 6,
    previewBarcodeH: 34,
    previewBarcodeW: 1.15,
  },
];

export const PRICE_TYPES = [
  { value: "retail", label: "DETAL" },
  { value: "wholesale", label: "MAYOR" },
  { value: "special", label: "ESPECIAL" },
];

export const CURRENCIES = [
  { value: "USD", label: "USD" },
  { value: "BS", label: "Bs" },
  { value: "BOTH", label: "USD + Bs" },
];

export const getLabelPreset = (id) =>
  LABEL_PRESETS.find((item) => item.id === id) || LABEL_PRESETS[1];

export const typeLabelFor = (priceType) =>
  PRICE_TYPES.find((item) => item.value === priceType)?.label || "DETAL";

export const priceFor = (part, priceType = "retail") => {
  if (priceType === "wholesale") {
    return Number(part?.mayorista_price) > 0 ? Number(part.mayorista_price) : Number(part?.price) || 0;
  }
  if (priceType === "special") {
    return Number(part?.taller_price) > 0 ? Number(part.taller_price) : Number(part?.price) || 0;
  }
  return Number(part?.price) || 0;
};

export function displayPrice(
  part,
  { mode = "thermal", priceType = "retail", currency = "USD", bcvRate = 0 } = {},
) {
  const usd = priceFor(part, priceType);
  // A4 标签打印不带美元 $ 符号；80mm 热敏标签保持原样。
  const usdText = formatMoney(usd, { withSymbol: mode !== "a4" });
  if (currency === "BS") {
    return { primary: formatBs(usd, bcvRate), secondary: "" };
  }
  if (currency === "BOTH") {
    return { primary: usdText, secondary: formatBs(usd, bcvRate) };
  }
  return { primary: usdText, secondary: "" };
}

export function flattenLabels(parts = [], copies = 1) {
  const count = Math.max(1, Math.min(99, Math.trunc(Number(copies) || 1)));
  const list = [];
  for (const part of parts || []) {
    for (let i = 0; i < count; i += 1) list.push(part);
  }
  return list;
}

export function calculateA4Pages(totalLabels, preset, startCell = 1) {
  const perSheet = Math.max(1, preset.a4Cols * preset.a4Rows);
  const offset = Math.max(0, Math.min(perSheet - 1, (Number(startCell) || 1) - 1));
  return Math.max(1, Math.ceil((offset + Math.max(0, totalLabels)) / perSheet));
}

export function calculateTotalPages({
  partsCount = 0,
  copies = 1,
  mode = "thermal",
  preset = LABEL_PRESETS[1],
  startCell = 1,
} = {}) {
  const totalLabels = Math.max(0, partsCount) * Math.max(1, Math.min(99, Math.trunc(Number(copies) || 1)));
  if (mode === "a4") return calculateA4Pages(totalLabels, preset, startCell);
  return Math.max(1, totalLabels);
}

export function buildFirstA4Slots({
  parts = [],
  copies = 1,
  preset = LABEL_PRESETS[1],
  startCell = 1,
} = {}) {
  const perSheet = Math.max(1, preset.a4Cols * preset.a4Rows);
  const labels = flattenLabels(parts, copies);
  const slots = Array(perSheet).fill(null);
  const offset = Math.max(0, Math.min(perSheet - 1, (Number(startCell) || 1) - 1));
  let cursor = 0;
  for (let i = offset; i < perSheet && cursor < labels.length; i += 1) {
    slots[i] = labels[cursor];
    cursor += 1;
  }
  return { slots, hasMore: cursor < labels.length };
}

const escapeHtml = (value) =>
  String(value ?? "")
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#039;");

export function barcodeMarkup(part, options = {}) {
  const value = String(part?.oem || "").trim();
  if (!value) return "";
  const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
  try {
    JsBarcode(svg, value, {
      format: isValidEan13(value) ? "EAN13" : "CODE128",
      height: options.height || 26,
      width: options.width || 1.15,
      fontSize: options.fontSize || 7,
      displayValue: true,
      margin: 0,
      background: "#ffffff",
      lineColor: "#000000",
    });
  } catch {
    return "";
  }
  return svg.outerHTML;
}

export function buildLabelPrintDocument({
  parts = [],
  preset = LABEL_PRESETS[1],
  mode = "thermal",
  priceType = "retail",
  currency = "USD",
  bcvRate = 0,
  copies = 1,
  startCell = 1,
  showName = true,
  showBarcode = true,
  showOem = true,
  showPriceType = true,
} = {}) {
  const typeLabel = typeLabelFor(priceType);
  const flatLabels = flattenLabels(parts, copies);
  const labelHtml = (part, options = {}) => {
    const price = displayPrice(part, { mode, priceType, currency, bcvRate });
    const barcode = showBarcode ? barcodeMarkup(part, options.barcode) : "";
    return `<div class="label${barcode ? "" : " no-barcode"}">
      ${showName ? `<div class="name">${escapeHtml(part?.name || part?.oem || "")}</div>` : ""}
      ${barcode ? `<div class="barcode">${barcode}</div>` : ""}
      <div class="foot">
        ${showOem ? `<span class="oem">${escapeHtml(part?.oem || "")}</span>` : "<span></span>"}
        <div class="price">
          ${showPriceType ? `<span class="ptype">${escapeHtml(typeLabel)}</span>` : ""}
          <span class="main">${escapeHtml(price.primary)}</span>
          ${price.secondary ? `<span class="secondary">${escapeHtml(price.secondary)}</span>` : ""}
        </div>
      </div>
    </div>`;
  };

  const barcodeBaseWidth = preset.w >= 50 ? 1.2 : preset.w >= 40 ? 1.05 : 1.0;
  const commonCss = `
    * { box-sizing: border-box; -webkit-print-color-adjust: exact; print-color-adjust: exact; }
    html, body { margin: 0; padding: 0; background: #fff; color: #000; font-family: Arial, Helvetica, sans-serif; }
    .label { width: ${preset.w}mm; height: ${preset.h}mm; padding: ${preset.padding}mm; overflow: hidden; border: 0.2mm solid #111; display: flex; flex-direction: column; align-items: stretch; justify-content: space-between; background: #fff; }
    .name { font-size: ${preset.nameSize}pt; font-weight: 800; line-height: 1.1; text-align: center; height: ${preset.nameHeight}mm; overflow: hidden; display: -webkit-box; -webkit-line-clamp: ${preset.nameLines}; -webkit-box-orient: vertical; }
    .label.no-barcode .name { flex: 1; height: auto; display: flex; align-items: center; justify-content: center; padding: 1mm 0; -webkit-line-clamp: unset; }
    .barcode { flex: 1; min-height: 0; display: flex; align-items: center; justify-content: center; overflow: hidden; padding: 0.6mm 0; }
    .barcode svg { max-width: 100%; max-height: ${preset.barcodeMaxH}mm; width: auto; height: auto; display: block; }
    .foot { display: flex; flex-direction: column; align-items: stretch; gap: 0.8mm; flex-shrink: 0; }
    .oem { font-size: ${preset.oemSize}pt; font-family: "Courier New", monospace; color: #333; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; max-width: 100%; }
    .price { margin-left: auto; text-align: right; line-height: 1; white-space: nowrap; }
    .ptype { display: block; font-size: ${preset.typeSize}pt; font-weight: 800; letter-spacing: 0.04em; color: #444; }
    .main { display: block; font-size: ${preset.priceSize}pt; font-weight: 900; }
    .secondary { display: block; font-size: ${Math.max(6, preset.oemSize)}pt; font-weight: 700; margin-top: 0.3mm; }
  `;

  if (mode === "thermal") {
    return `<!doctype html><html><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>Etiquetas 80mm</title>
      <style>
        @page { size: 80mm ${preset.h}mm; margin: 0; }
        ${commonCss}
        .page { width: 80mm; height: ${preset.h}mm; display: flex; align-items: center; justify-content: center; page-break-after: always; overflow: hidden; }
        .page:last-child { page-break-after: auto; }
      </style></head><body>
      ${(flatLabels.length ? flatLabels : [null]).map((part) => `<div class="page">${part ? labelHtml(part, { barcode: { height: Math.round(preset.barcodeMaxH * 3.2), width: barcodeBaseWidth, fontSize: 7 } }) : ""}</div>`).join("")}
      </body></html>`;
  }

  const offset = Math.max(0, Math.min(preset.a4Cols * preset.a4Rows - 1, (Number(startCell) || 1) - 1));
  const perSheet = preset.a4Cols * preset.a4Rows;
  const pages = [];
  let cursor = 0;
  let pageIndex = 0;
  do {
    const slots = Array(perSheet).fill(null);
    let slot = pageIndex === 0 ? offset : 0;
    while (slot < perSheet && cursor < flatLabels.length) {
      slots[slot] = flatLabels[cursor];
      slot += 1;
      cursor += 1;
    }
    pages.push(slots);
    pageIndex += 1;
  } while (cursor < flatLabels.length && pageIndex < 1000);

  return `<!doctype html><html><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>Etiquetas A4</title>
    <style>
      @page { size: A4; margin: 8mm; }
      ${commonCss}
      .sheet { width: 194mm; height: 281mm; display: grid; grid-template-columns: repeat(${preset.a4Cols}, ${preset.w}mm); grid-template-rows: repeat(${preset.a4Rows}, ${preset.h}mm); gap: ${preset.gapY}mm ${preset.gapX}mm; align-content: start; page-break-after: always; }
      .sheet:last-child { page-break-after: auto; }
      .slot { width: ${preset.w}mm; height: ${preset.h}mm; overflow: hidden; }
      .slot .label { border: 0; }
    </style></head><body>
    ${pages.map((slots) => `<div class="sheet">${slots.map((part) => `<div class="slot">${part ? labelHtml(part, { barcode: { height: Math.round(preset.barcodeMaxH * 2.8), width: barcodeBaseWidth * 0.92, fontSize: 6.2 } }) : ""}</div>`).join("")}</div>`).join("")}
    </body></html>`;
}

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
    add(part?.oem, part);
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

/**
 * 打开浏览器打印：优先新窗口（移动浏览器支持更好，可让用户选择系统打印/AirPrint），
 * 弹窗被拦截时回退到隐藏 iframe。
 */
export function printHtmlDocument(html, env = {}) {
  const win = env.window || (typeof window !== "undefined" ? window : null);
  const doc = env.document || (typeof document !== "undefined" ? document : null);
  const popup = win && typeof win.open === "function" ? win.open("", "_blank") : null;
  if (popup && popup.document) {
    try {
      popup.document.open();
      popup.document.write(html);
      popup.document.close();
      setTimeout(() => {
        try {
          popup.focus();
          popup.print();
        } catch {
          /* 浏览器不支持时由用户手动打印 */
        }
      }, 250);
      if (typeof popup.addEventListener === "function") {
        popup.addEventListener(
          "afterprint",
          () => {
            try {
              popup.close();
            } catch {
              /* ignore */
            }
          },
          { once: true },
        );
      }
      return "window";
    } catch {
      try {
        popup.close();
      } catch {
        /* ignore */
      }
    }
  }

  if (!doc || !doc.body) throw new Error("print_unavailable");
  const frame = doc.createElement("iframe");
  frame.setAttribute("aria-hidden", "true");
  frame.dataset.labelPrintFrame = "true";
  frame.style.position = "fixed";
  frame.style.right = "0";
  frame.style.bottom = "0";
  frame.style.width = "0";
  frame.style.height = "0";
  frame.style.border = "0";
  doc.body.appendChild(frame);
  const frameDoc = frame.contentWindow.document;
  frameDoc.open();
  frameDoc.write(html);
  frameDoc.close();
  const cleanup = () => setTimeout(() => frame.remove(), 800);
  frame.contentWindow.addEventListener("afterprint", cleanup, { once: true });
  setTimeout(() => {
    try {
      frame.contentWindow.focus();
      frame.contentWindow.print();
    } finally {
      setTimeout(() => frame.remove(), 15000);
    }
  }, 250);
  return "iframe";
}