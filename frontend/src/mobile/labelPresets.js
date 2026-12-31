import { formatBs, formatMoney } from "../utils/money";

// 与 PC 端 PartLabelModal 保持一致的标签预设（竖向 3 个 + 横向 3 个）。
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
    codeSize: 5.8,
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
    codeSize: 6.6,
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
    codeSize: 7.2,
    priceSize: 15,
    typeSize: 6.6,
    a4Cols: 3,
    a4Rows: 3,
    gapX: 6,
    gapY: 6,
    previewBarcodeH: 34,
    previewBarcodeW: 1.15,
  },
  {
    id: "compact_h",
    label: "50 × 30",
    w: 50,
    h: 30,
    padding: 1.5,
    nameSize: 7.2,
    nameLines: 2,
    nameHeight: 7,
    barcodeMaxH: 8,
    codeSize: 5.8,
    priceSize: 10.6,
    typeSize: 5.4,
    a4Cols: 3,
    a4Rows: 8,
    gapX: 2.8,
    gapY: 3,
    previewBarcodeH: 16,
    previewBarcodeW: 0.8,
  },
  {
    id: "standard_h",
    label: "60 × 40",
    w: 60,
    h: 40,
    padding: 2,
    nameSize: 8.6,
    nameLines: 2,
    nameHeight: 10,
    barcodeMaxH: 11,
    codeSize: 6.6,
    priceSize: 13,
    typeSize: 6,
    a4Cols: 2,
    a4Rows: 6,
    gapX: 6,
    gapY: 6,
    previewBarcodeH: 22,
    previewBarcodeW: 1.0,
  },
  {
    id: "large_h",
    label: "70 × 50",
    w: 70,
    h: 50,
    padding: 2.2,
    nameSize: 9.6,
    nameLines: 2,
    nameHeight: 12,
    barcodeMaxH: 14,
    codeSize: 7.2,
    priceSize: 15,
    typeSize: 6.6,
    a4Cols: 2,
    a4Rows: 5,
    gapX: 6,
    gapY: 6,
    previewBarcodeH: 26,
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
    return Number(part?.mayor2_price) > 0 ? Number(part.mayor2_price) : Number(part?.price) || 0;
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

export const LABEL_BLOCKS = ["name", "barcode", "price", "product_code", "type"];

export const LABEL_LAYOUT_DEFAULTS = {
  padding_mm: 0,
  border_style: "auto",
  border_width: 0,
  block_gap_mm: 0,
  font_scale: 100,
  a4_cols: 0,
  a4_rows: 0,
  a4_margin_mm: 8,
  start_cell: 1,
};

export const clampInt = (value, min, max, fallback) => {
  const n = Math.trunc(Number(value));
  if (!Number.isFinite(n)) return fallback;
  return Math.max(min, Math.min(max, n));
};

export function labelLayoutForTemplate(template) {
  const raw = template && template.layout && typeof template.layout === "object" ? template.layout : {};
  const borderStyle = String(raw.border_style || "auto");
  return {
    padding_mm: clampInt(raw.padding_mm, 0, 6, LABEL_LAYOUT_DEFAULTS.padding_mm),
    border_style: ["auto", "solid", "dashed", "dotted", "none"].includes(borderStyle)
      ? borderStyle
      : "auto",
    border_width: clampInt(raw.border_width, 0, 5, 0),
    block_gap_mm: clampInt(raw.block_gap_mm, 0, 6, 0),
    font_scale: clampInt(raw.font_scale, 70, 130, 100),
    a4_cols: clampInt(raw.a4_cols, 0, 12, 0),
    a4_rows: clampInt(raw.a4_rows, 0, 12, 0),
    a4_margin_mm: clampInt(raw.a4_margin_mm, 0, 20, 8),
    start_cell: clampInt(raw.start_cell, 1, 60, 1),
  };
}

/** 从模板 body 取启用的标签区块（保持模板顺序）；无模板或全关 → null（走旧版式）。 */
export function labelTemplateBlocks(template) {
  if (!template || !Array.isArray(template.blocks)) return null;
  const blocks = template.blocks.filter((b) => b && b.enabled && LABEL_BLOCKS.includes(b.type));
  return blocks.length ? blocks : null;
}

/** 模板 positions 只有在所有启用区块都有合法盒模型时才启用绝对定位，否则保持流式版式。 */
export function labelTemplatePositions(template, blocks = labelTemplateBlocks(template)) {
  const raw = template && template.positions;
  if (!raw || typeof raw !== "object" || !blocks || !blocks.length) return null;
  const out = {};
  for (const block of blocks) {
    const box = raw[block.type];
    if (!box || typeof box !== "object") return null;
    const x = Number(box.x_mm);
    const y = Number(box.y_mm);
    const w = Number(box.w_mm);
    const h = Number(box.h_mm);
    if (![x, y, w, h].every(Number.isFinite) || w <= 0 || h <= 0) return null;
    out[block.type] = {
      x_mm: Math.max(0, Math.round(x * 10) / 10),
      y_mm: Math.max(0, Math.round(y * 10) / 10),
      w_mm: Math.max(1, Math.round(w * 10) / 10),
      h_mm: Math.max(1, Math.round(h * 10) / 10),
    };
  }
  return out;
}

const roundMm = (value) => Math.round(value * 10) / 10;

/** 模板带 paper_size（毫米）时覆盖预设尺寸，并按比例缩放字号与间距。 */
export function labelPresetForTemplate(preset, template) {
  const size = template && template.paper_size;
  const layout = template && template.layout && typeof template.layout === "object" ? template.layout : null;
  const w = Number(size && size.width_mm);
  const h = Number(size && size.height_mm);
  let scaled = preset;
  if (w > 0 && h > 0) {
    const presetLandscape = preset.w > preset.h;
    const targetLandscape = w > h;
    const baseW = presetLandscape === targetLandscape ? preset.w : preset.h;
    const baseH = presetLandscape === targetLandscape ? preset.h : preset.w;
    const factor = Math.min(w / baseW, h / baseH);
    const a4MarginMm = layout ? clampInt(layout.a4_margin_mm, 0, 20, 8) : 8;
    const sheetW = Math.max(10, 210 - a4MarginMm * 2);
    const sheetH = Math.max(10, 297 - a4MarginMm * 2);
    scaled = {
      ...preset,
      w: roundMm(w),
      h: roundMm(h),
      padding: Math.max(0.8, roundMm(preset.padding * factor)),
      nameSize: Math.max(5, preset.nameSize * factor),
      nameHeight: Math.max(4, preset.nameHeight * factor),
      barcodeMaxH: Math.max(5, preset.barcodeMaxH * factor),
      codeSize: Math.max(4.5, preset.codeSize * factor),
      priceSize: Math.max(7, preset.priceSize * factor),
      typeSize: Math.max(4.5, preset.typeSize * factor),
      previewBarcodeH: Math.max(12, preset.previewBarcodeH * factor),
    };
    scaled.a4Cols = Math.max(1, Math.floor(sheetW / (scaled.w + Math.max(1, preset.gapX))));
    scaled.a4Rows = Math.max(1, Math.floor(sheetH / (scaled.h + Math.max(1, preset.gapY))));
  }
  if (layout) {
    const cols = clampInt(layout.a4_cols, 0, 12, 0);
    const rows = clampInt(layout.a4_rows, 0, 12, 0);
    const padding = clampInt(layout.padding_mm, 0, 6, 0);
    if (cols > 0 || rows > 0 || padding > 0) {
      scaled = { ...scaled };
      if (padding > 0) scaled.padding = roundMm(Math.min(padding, 6));
      if (cols > 0) scaled.a4Cols = cols;
      if (rows > 0) scaled.a4Rows = rows;
    }
  }
  return scaled;
}
