import JsBarcode from "jsbarcode";
import { formatBs, formatMoney, formatNumber } from "../utils/money";
import { isValidEan13 } from "../utils/barcode";
import { qrSvg } from "../utils/print/qr";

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

const escapeHtml = (value) =>
  String(value ?? "")
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#039;");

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

const clampInt = (value, min, max, fallback) => {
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

export function barcodeMarkup(part, options = {}) {
  const value = String(part?.code || "").trim();
  if (!value) return "";
  if (options.format === "qr") return qrSvg(value, { label: value });
  const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
  try {
    const format =
      options.format === "ean13"
        ? "EAN13"
        : options.format === "code128"
          ? "CODE128"
          : isValidEan13(value)
            ? "EAN13"
            : "CODE128";
    JsBarcode(svg, value, {
      format,
      height: options.height || 26,
      width: options.width || 1.15,
      fontSize: options.fontSize || 7,
      displayValue: options.displayValue !== false,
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
  preset: basePreset = LABEL_PRESETS[1],
  mode = "thermal",
  priceType = "retail",
  currency = "USD",
  bcvRate = 0,
  copies = 1,
  startCell = 1,
  showName = true,
  showBarcode = true,
  showProductCode = true,
  showPriceType = true,
  template = null,
} = {}) {
  const templateBlocks = labelTemplateBlocks(template);
  const preset = templateBlocks ? labelPresetForTemplate(basePreset, template) : basePreset;
  const layout = templateBlocks ? labelLayoutForTemplate(template) : null;
  const positioned = templateBlocks ? labelTemplatePositions(template, templateBlocks) : null;
  const templateSettings =
    templateBlocks && template.settings && typeof template.settings === "object" ? template.settings : {};
  const hideEmptyBlocks = Boolean(templateSettings.hide_empty_blocks);
  const rootCopies = clampInt(templateSettings.copies, 1, 5, 1);
  const fontScale = layout ? layout.font_scale / 100 : 1;
  const pt = (value) => `${Math.max(3, Math.round(Number(value) * fontScale * 10) / 10)}pt`;
  const paddingMm =
    layout && layout.padding_mm > 0
      ? Math.min(layout.padding_mm, Math.max(0.5, Math.min(preset.w, preset.h) / 4))
      : preset.padding;
  const borderWidthMm = layout && layout.border_width > 0 ? layout.border_width : 0.2;
  const borderStyle = layout ? layout.border_style : "auto";
  const borderCss =
    borderStyle === "none"
      ? "0"
      : borderStyle === "auto"
        ? mode === "a4"
          ? "0"
          : `${borderWidthMm}mm solid #111`
        : `${borderWidthMm}mm ${borderStyle} #111`;
  const blockGapMm = layout && layout.block_gap_mm > 0 ? layout.block_gap_mm : 0;
  const blockGapCss = blockGapMm > 0 ? ` gap: ${blockGapMm}mm;` : "";
  const blockOpts = {};
  if (templateBlocks) {
    for (const block of templateBlocks) blockOpts[block.type] = block.options || {};
  }
  const bOpt = (type, key, fallback) =>
    blockOpts[type] && blockOpts[type][key] !== undefined ? blockOpts[type][key] : fallback;
  const barcodeMaxH =
    templateBlocks && blockOpts.barcode
      ? Math.max(5, Math.min(25, Number(bOpt("barcode", "height_mm", preset.barcodeMaxH)) || preset.barcodeMaxH))
      : preset.barcodeMaxH;
  const typeLabel = typeLabelFor(priceType);
  const effectiveCopies = Number(copies) > 1 ? copies : rootCopies;
  const flatLabels = flattenLabels(parts, effectiveCopies);
  const labelHtml = (part, options = {}) => {
    const price = displayPrice(part, { mode, priceType, currency, bcvRate });
    const barcode = showBarcode ? barcodeMarkup(part, options.barcode) : "";
    return `<div class="label${barcode ? "" : " no-barcode"}">
      ${showName ? `<div class="name">${escapeHtml(part?.name || part?.code || "")}</div>` : ""}
      ${barcode ? `<div class="barcode">${barcode}</div>` : ""}
      <div class="foot">
        ${showProductCode ? `<span class="product-code">${escapeHtml(part?.code || "")}</span>` : "<span></span>"}
        <div class="price">
          ${showPriceType ? `<span class="ptype">${escapeHtml(typeLabel)}</span>` : ""}
          <span class="main">${escapeHtml(price.primary)}</span>
          ${price.secondary ? `<span class="secondary">${escapeHtml(price.secondary)}</span>` : ""}
        </div>
      </div>
    </div>`;
  };

  /** 模板版标签：区块顺序/开关/尺寸全部来自模板 body。 */
  const templateLabelHtml = (part, options = {}) => {
    const html = [];
    let hasBarcode = false;
    const boxStyle = (type) => {
      const box = positioned ? positioned[type] : null;
      if (!box) return "";
      return `position:absolute;left:${box.x_mm}mm;top:${box.y_mm}mm;width:${box.w_mm}mm;height:${box.h_mm}mm;`;
    };
    for (const block of templateBlocks) {
      const boxCss = boxStyle(block.type);
      if (block.type === "name") {
        if (!showName) continue;
        const lines = Math.max(1, Math.min(4, Number(bOpt("name", "lines", 2)) || 2));
        const fontSize = Math.max(0, Math.min(24, Number(bOpt("name", "font_size", 0)) || 0));
        const alignRaw = String(bOpt("name", "align", "center"));
        const align = ["left", "center", "right"].includes(alignRaw) ? alignRaw : "center";
        const justify = align === "left" ? "flex-start" : align === "right" ? "flex-end" : "center";
        const uppercase = Boolean(bOpt("name", "uppercase", false));
        const nameText = uppercase
          ? String(part?.name || part?.code || "").toUpperCase()
          : String(part?.name || part?.code || "");
        if (hideEmptyBlocks && !nameText.trim() && !(bOpt("name", "show_brand", true) && part?.brand)) continue;
        const brandSize = Math.max(5, Math.round(fontSize * 0.55));
        const brand =
          bOpt("name", "show_brand", true) && part?.brand
            ? `<div class="brand"${fontSize > 0 ? ` style="font-size:${pt(brandSize)}"` : ""}>${escapeHtml(part.brand)}</div>`
            : "";
        const nameStyle = `-webkit-line-clamp:${lines};text-align:${align};justify-content:${justify};${fontSize > 0 ? `font-size:${pt(fontSize)};` : ""}${boxCss}`;
        html.push(
          `<div class="name" data-block-type="name" style="${nameStyle}">${brand}${escapeHtml(nameText)}</div>`,
        );
      } else if (block.type === "barcode") {
        if (!showBarcode) continue;
        const svg = barcodeMarkup(part, {
          ...(options.barcode || {}),
          format: bOpt("barcode", "format", "auto"),
          displayValue: bOpt("barcode", "show_text", true),
        });
        if (svg) {
          hasBarcode = true;
          html.push(`<div class="barcode" data-block-type="barcode"${boxCss ? ` style="${boxCss}"` : ""}>${svg}</div>`);
        }
      } else if (block.type === "price") {
        const usd = priceFor(part, priceType);
        const showUsd = Boolean(bOpt("price", "show_usd", true));
        const showBs = Boolean(bOpt("price", "show_bs", true));
        const usdText = formatMoney(usd, { withSymbol: mode !== "a4" });
        const bsText = bcvRate > 0 ? formatBs(usd, bcvRate) : "";
        const primary = showUsd ? usdText : showBs ? bsText : "";
        if (!primary) continue;
        const secondary = showUsd && showBs ? bsText : "";
        const discountPct = bOpt("price", "show_discount", false)
          ? Number(part?.discount_percent) || 0
          : 0;
        const fontSize = Math.max(0, Math.min(28, Number(bOpt("price", "font_size", 0)) || 0));
        const alignRaw = String(bOpt("price", "align", "right"));
        const align = ["left", "center", "right"].includes(alignRaw) ? alignRaw : "right";
        const secondarySize = fontSize > 0 ? Math.max(6, Math.round(fontSize * 0.55)) : 0;
        const pricePos = boxCss
          ? `${boxCss}display:flex;flex-direction:column;justify-content:center;align-items:${align === "center" ? "center" : align === "left" ? "flex-start" : "flex-end"};`
          : "align-self:stretch;width:100%;";
        html.push(`<div class="price" data-block-type="price" style="${pricePos}text-align:${align};">
          <span class="main"${fontSize > 0 ? ` style="font-size:${pt(fontSize)}"` : ""}>${escapeHtml(primary)}</span>
          ${secondary ? `<span class="secondary"${secondarySize > 0 ? ` style="font-size:${pt(secondarySize)}"` : ""}>${escapeHtml(secondary)}</span>` : ""}
          ${discountPct > 0 ? `<span class="discount">-${escapeHtml(formatNumber(discountPct, 0))}%</span>` : ""}
        </div>`);
      } else if (block.type === "product_code") {
        if (!showProductCode) continue;
        const parts_text = [];
        if (bOpt("product_code", "show_product_code", true) && part?.code) parts_text.push(part.code);
        if (bOpt("product_code", "show_code", true) && part?.internal_code) parts_text.push(part.internal_code);
        const fontSize = Math.max(0, Math.min(18, Number(bOpt("product_code", "font_size", 0)) || 0));
        const alignRaw = String(bOpt("product_code", "align", "left"));
        const align = ["left", "center", "right"].includes(alignRaw) ? alignRaw : "left";
        if (parts_text.length) {
          const alignFlex = boxCss
            ? `display:flex;align-items:center;justify-content:${align === "center" ? "center" : align === "right" ? "flex-end" : "flex-start"};`
            : "";
          html.push(
            `<div class="product-code" data-block-type="product_code" style="${boxCss}${alignFlex}text-align:${align};${fontSize > 0 ? `font-size:${pt(fontSize)};` : ""}">${escapeHtml(parts_text.join(" · "))}</div>`,
          );
        }
      } else if (block.type === "type") {
        if (!showPriceType || !bOpt("type", "show_type", true)) continue;
        if (hideEmptyBlocks && !String(typeLabel || "").trim()) continue;
        const fontSize = Math.max(0, Math.min(18, Number(bOpt("type", "font_size", 0)) || 0));
        const alignRaw = String(bOpt("type", "align", "left"));
        const align = ["left", "center", "right"].includes(alignRaw) ? alignRaw : "left";
        const typeFlex = boxCss
          ? `display:flex;align-items:center;justify-content:${align === "center" ? "center" : align === "right" ? "flex-end" : "flex-start"};`
          : "";
        html.push(
          `<div class="ptype" data-block-type="type" style="${boxCss}${typeFlex}text-align:${align};${fontSize > 0 ? `font-size:${pt(fontSize)};` : ""}">${escapeHtml(typeLabel)}</div>`,
        );
      }
    }
    return `<div class="label${hasBarcode ? "" : " no-barcode"}${positioned ? " positioned" : ""}">${html.join("")}</div>`;
  };

  const barcodeBaseWidth = preset.w >= 50 ? 1.2 : preset.w >= 40 ? 1.05 : 1.0;
  const commonCss = `
    * { box-sizing: border-box; -webkit-print-color-adjust: exact; print-color-adjust: exact; }
    html, body { margin: 0; padding: 0; background: #fff; color: #000; font-family: Arial, Helvetica, sans-serif; }
    .label { width: ${preset.w}mm; height: ${preset.h}mm; padding: ${paddingMm}mm; overflow: hidden; border: ${borderCss}; display: flex; flex-direction: column; align-items: stretch; justify-content: space-between;${blockGapCss} background: #fff; }
    .name { font-size: ${pt(preset.nameSize)}; font-weight: 800; line-height: 1.1; text-align: center; height: ${preset.nameHeight}mm; overflow: hidden; display: -webkit-box; -webkit-line-clamp: ${preset.nameLines}; -webkit-box-orient: vertical; }
    .label.no-barcode .name { flex: 1; height: auto; display: flex; align-items: center; justify-content: center; padding: 1mm 0; -webkit-line-clamp: unset; }
    .barcode { flex: 1; min-height: 0; display: flex; align-items: center; justify-content: center; overflow: hidden; padding: 0.6mm 0; }
    .barcode svg { max-width: 100%; max-height: ${barcodeMaxH}mm; width: auto; height: auto; display: block; }
    .foot { display: flex; flex-direction: column; align-items: stretch; gap: 0.8mm; flex-shrink: 0; }
    .product-code { font-size: ${pt(preset.codeSize)}; font-family: "Courier New", monospace; color: #333; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; max-width: 100%; }
    .price { margin-left: auto; text-align: right; line-height: 1; white-space: nowrap; }
    .ptype { display: block; font-size: ${pt(preset.typeSize)}; font-weight: 800; letter-spacing: 0.04em; color: #444; }
    .main { display: block; font-size: ${pt(preset.priceSize)}; font-weight: 900; }
    .secondary { display: block; font-size: ${pt(Math.max(6, preset.codeSize))}; font-weight: 700; margin-top: 0.3mm; }
    .brand { font-size: ${pt(Math.max(5, preset.codeSize))}; font-weight: 700; letter-spacing: 0.04em; color: #444; text-align: center; text-transform: uppercase; }
    .discount { display: block; font-size: ${pt(Math.max(6, preset.typeSize))}; font-weight: 800; color: #b00000; }
    .label > .price { align-self: flex-end; }
    .label > .product-code { align-self: stretch; }
    .label.positioned { position: relative; display: block; padding: 0; }
    .label.positioned > * { margin: 0; }
    .label.positioned .barcode { padding: 0.2mm; }
    .label.positioned .barcode svg { max-height: 100%; }
    .label.positioned .name { height: auto; }
  `;

  if (mode === "thermal") {
    return `<!doctype html><html><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>Etiquetas 80mm</title>
      <style>
        @page { size: 80mm ${preset.h}mm; margin: 0; }
        ${commonCss}
        .page { width: 80mm; height: ${preset.h}mm; display: flex; align-items: center; justify-content: center; page-break-after: always; overflow: hidden; }
        .page:last-child { page-break-after: auto; }
      </style></head><body>
      ${(flatLabels.length ? flatLabels : [null]).map((part) => `<div class="page">${part ? (templateBlocks ? templateLabelHtml(part, { barcode: { height: Math.round(preset.barcodeMaxH * 3.2), width: barcodeBaseWidth, fontSize: 7 } }) : labelHtml(part, { barcode: { height: Math.round(preset.barcodeMaxH * 3.2), width: barcodeBaseWidth, fontSize: 7 } })) : ""}</div>`).join("")}
      </body></html>`;
  }

  const perSheet = preset.a4Cols * preset.a4Rows;
  const templateStart = layout && layout.start_cell > 1 ? layout.start_cell : 1;
  const effectiveStartCell = Number(startCell) > 1 ? Number(startCell) : templateStart;
  const offset = Math.max(0, Math.min(perSheet - 1, (Number(effectiveStartCell) || 1) - 1));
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

  const a4MarginMm = layout ? layout.a4_margin_mm : 8;
  const sheetW = Math.max(10, 210 - a4MarginMm * 2);
  const sheetH = Math.max(10, 297 - a4MarginMm * 2);
  const keepExplicitBorder = borderStyle !== "auto";
  return `<!doctype html><html><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>Etiquetas A4</title>
    <style>
      @page { size: A4; margin: ${a4MarginMm}mm; }
      ${commonCss}
      .sheet { width: ${sheetW}mm; height: ${sheetH}mm; display: grid; grid-template-columns: repeat(${preset.a4Cols}, ${preset.w}mm); grid-template-rows: repeat(${preset.a4Rows}, ${preset.h}mm); gap: ${preset.gapY}mm ${preset.gapX}mm; align-content: start; page-break-after: always; }
      .sheet:last-child { page-break-after: auto; }
      .slot { width: ${preset.w}mm; height: ${preset.h}mm; overflow: hidden; }
      ${keepExplicitBorder ? "" : ".slot .label { border: 0; }"}
    </style></head><body>
    ${pages.map((slots) => `<div class="sheet">${slots.map((part) => `<div class="slot">${part ? (templateBlocks ? templateLabelHtml(part, { barcode: { height: Math.round(preset.barcodeMaxH * 2.8), width: barcodeBaseWidth * 0.92, fontSize: 6.2 } }) : labelHtml(part, { barcode: { height: Math.round(preset.barcodeMaxH * 2.8), width: barcodeBaseWidth * 0.92, fontSize: 6.2 } })) : ""}</div>`).join("")}</div>`).join("")}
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
  const frameDoc = frame.contentWindow?.document;
  if (!frameDoc) {
    frame.remove();
    throw new Error("print_unavailable");
  }
  try {
    frameDoc.open();
    frameDoc.write(html);
    frameDoc.close();
  } catch (err) {
    frame.remove();
    throw err;
  }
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