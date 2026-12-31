import JsBarcode from "jsbarcode";
import { formatBs, formatMoney, formatNumber } from "../utils/money";
import { isValidEan13 } from "../utils/barcode";
import { qrSvg } from "../utils/print/qr";
import {
  LABEL_PRESETS,
  clampInt,
  displayPrice,
  flattenLabels,
  labelLayoutForTemplate,
  labelPresetForTemplate,
  labelTemplateBlocks,
  labelTemplatePositions,
  priceFor,
  typeLabelFor,
} from "./labelPresets";

export {
  LABEL_PRESETS,
  PRICE_TYPES,
  CURRENCIES,
  getLabelPreset,
  typeLabelFor,
  priceFor,
  displayPrice,
  flattenLabels,
  calculateA4Pages,
  calculateTotalPages,
  buildFirstA4Slots,
  LABEL_BLOCKS,
  LABEL_LAYOUT_DEFAULTS,
  labelLayoutForTemplate,
  labelTemplateBlocks,
  labelTemplatePositions,
  labelPresetForTemplate,
} from "./labelPresets";
export { parseLabelLine, resolveLabelList } from "./labelListParser";

const escapeHtml = (value) =>
  String(value ?? "")
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#039;");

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

/**
 * 打开浏览器打印：优先新窗口（移动浏览器支持更好，可让用户选择系统打印/AirPrint），
 * 弹窗被拦截时回退到隐藏 iframe。
 */
export function openPrintPopup(env = {}) {
  const win = env.window || (typeof window !== "undefined" ? window : null);
  if (!win || typeof win.open !== "function") return null;
  try {
    return win.open("", "_blank");
  } catch {
    return null;
  }
}

export function printHtmlDocument(html, env = {}) {
  const win = env.window || (typeof window !== "undefined" ? window : null);
  const doc = env.document || (typeof document !== "undefined" ? document : null);
  // 允许调用方在用户点击的同步栈里先开好窗口（避免 iOS Safari 在 await 后拦截弹窗）；
  // 传入 popup 时不重复 open。
  const popup = Object.prototype.hasOwnProperty.call(env, "popup")
    ? env.popup
    : win && typeof win.open === "function"
      ? win.open("", "_blank")
      : null;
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
