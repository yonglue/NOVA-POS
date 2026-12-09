<script setup>
import { ref, computed, watch, onMounted, onBeforeUnmount } from "vue";
import { Printer, X, Tag, FileText, Rows3, Minus, Plus } from "lucide-vue-next";
import JsBarcode from "jsbarcode";
import AppButton from "../ui/AppButton.vue";
import BarcodeSvg from "../ui/BarcodeSvg.vue";
import { formatMoney, formatBs, formatNumber } from "../../utils/money";
import { isValidEan13 } from "../../utils/barcode";
import { useInventory } from "../../composables/useInventory";
import { usePrintAgent } from "../../composables/usePrintAgent";
import { canvasToRasterPayload } from "../../utils/print/thermalBitmap";

// 竖版价格标签预设；80mm 热敏纸每次居中打印一张，A4 按当前预设自动排格。
const LABEL_PRESETS = [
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

const labelPreset = ref("standard");
const activeLabelPreset = computed(
  () => LABEL_PRESETS.find((item) => item.id === labelPreset.value) || LABEL_PRESETS[1],
);
const LABEL_W_MM = computed(() => activeLabelPreset.value.w);
const LABEL_H_MM = computed(() => activeLabelPreset.value.h);
const A4_COLS = computed(() => activeLabelPreset.value.a4Cols);
const A4_ROWS = computed(() => activeLabelPreset.value.a4Rows);
const A4_PER_SHEET = computed(() => A4_COLS.value * A4_ROWS.value);

const visible = ref(false);
const labelError = ref("");
const labelBusy = ref(false);
const { printBitmap } = usePrintAgent();
const parts = ref([]);
const mode = ref("thermal");
const priceType = ref("retail");
const currency = ref("USD");
const copies = ref(1);
const startCell = ref(1);
const showName = ref(true);
const showBarcode = ref(true);
const showOem = ref(true);
const showPriceType = ref(true);

const { bcvRate } = useInventory();
const rateLabel = computed(() => (bcvRate.value ? formatNumber(bcvRate.value, 2) : "—"));

const priceTypes = [
  { value: "retail", label: "DETAL" },
  { value: "wholesale", label: "MAYOR" },
  { value: "special", label: "ESPECIAL" },
];

const currencies = [
  { value: "USD", label: "USD" },
  { value: "BS", label: "Bs" },
  { value: "BOTH", label: "USD + Bs" },
];

const open = (payload, options = {}) => {
  const list = Array.isArray(payload) ? payload : [payload];
  parts.value = list.filter(Boolean);
  mode.value = options.mode || "thermal";
  copies.value = Math.max(1, Math.min(99, Number(options.copies) || 1));
  startCell.value = 1;
  visible.value = true;
};

const close = () => {
  visible.value = false;
};

// 标签弹窗是 Teleport 的独立层，不在 BaseModal 的 Reka 栈里。
// 捕获阶段先处理 Esc，确保只关闭最上层标签，不会把下面的商品详情一起关掉。
const onEscape = (event) => {
  if (!visible.value || event.key !== "Escape") return;
  event.preventDefault();
  event.stopImmediatePropagation();
  close();
};
onMounted(() => window.addEventListener("keydown", onEscape, true));
onBeforeUnmount(() => window.removeEventListener("keydown", onEscape, true));

const totalLabels = computed(() => parts.value.length * copies.value);
const a4Pages = computed(() => {
  const offset = Math.max(0, Number(startCell.value) - 1);
  const slots = offset + totalLabels.value;
  return Math.max(1, Math.ceil(slots / A4_PER_SHEET.value));
});
const thermalPages = computed(() => Math.max(1, totalLabels.value));
const totalPages = computed(() => (mode.value === "a4" ? a4Pages.value : thermalPages.value));

watch(copies, (value) => {
  const n = Number(value);
  if (!Number.isFinite(n) || n < 1) copies.value = 1;
  if (n > 99) copies.value = 99;
});

watch(startCell, (value) => {
  const n = Number(value);
  if (!Number.isFinite(n) || n < 1) startCell.value = 1;
  if (n > A4_PER_SHEET.value) startCell.value = A4_PER_SHEET.value;
});

watch(labelPreset, () => {
  startCell.value = 1;
});

const priceFor = (part) => {
  if (priceType.value === "wholesale") {
    return Number(part?.mayorista_price) > 0 ? Number(part.mayorista_price) : Number(part?.price) || 0;
  }
  if (priceType.value === "special") {
    return Number(part?.taller_price) > 0 ? Number(part.taller_price) : Number(part?.price) || 0;
  }
  return Number(part?.price) || 0;
};

const typeLabel = computed(
  () => priceTypes.find((item) => item.value === priceType.value)?.label || "DETAL",
);

const displayPrice = (part) => {
  const usd = priceFor(part);
  if (currency.value === "BS") {
    return { primary: formatBs(usd, bcvRate.value), secondary: "" };
  }
  if (currency.value === "BOTH") {
    return { primary: formatMoney(usd), secondary: formatBs(usd, bcvRate.value) };
  }
  return { primary: formatMoney(usd), secondary: "" };
};


const flatLabels = computed(() => {
  const list = [];
  for (const part of parts.value) {
    for (let i = 0; i < copies.value; i += 1) list.push(part);
  }
  return list;
});

const a4Slots = computed(() => {
  const slots = Array(A4_PER_SHEET.value).fill(null);
  const offset = Math.max(0, Number(startCell.value) - 1);
  let cursor = 0;
  for (let i = offset; i < A4_PER_SHEET.value && cursor < flatLabels.value.length; i += 1) {
    slots[i] = flatLabels.value[cursor];
    cursor += 1;
  }
  return slots;
});

const barcodeMarkup = (part, options = {}) => {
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
};

const escapeHtml = (value) =>
  String(value ?? "")
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#039;");

const labelHtml = (part, options = {}) => {
  const price = displayPrice(part);
  const barcode = showBarcode.value ? barcodeMarkup(part, options.barcode) : "";
  return `<div class="label${barcode ? "" : " no-barcode"}">
    ${showName.value ? `<div class="name">${escapeHtml(part?.name || part?.oem || "")}</div>` : ""}
    ${barcode ? `<div class="barcode">${barcode}</div>` : ""}
    <div class="foot">
      ${showOem.value ? `<span class="oem">${escapeHtml(part?.oem || "")}</span>` : "<span></span>"}
      <div class="price">
        ${showPriceType.value ? `<span class="ptype">${escapeHtml(typeLabel.value)}</span>` : ""}
        <span class="main">${escapeHtml(price.primary)}</span>
        ${price.secondary ? `<span class="secondary">${escapeHtml(price.secondary)}</span>` : ""}
      </div>
    </div>
  </div>`;
};

const buildPrintDocument = () => {
  const preset = activeLabelPreset.value;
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

  if (mode.value === "thermal") {
    return `<!doctype html><html><head><meta charset="utf-8"><title>Etiquetas 80mm</title>
      <style>
        @page { size: 80mm ${preset.h}mm; margin: 0; }
        ${commonCss}
        .page { width: 80mm; height: ${preset.h}mm; display: flex; align-items: center; justify-content: center; page-break-after: always; overflow: hidden; }
        .page:last-child { page-break-after: auto; }
      </style></head><body>
      ${(flatLabels.value.length ? flatLabels.value : [null]).map((part) => `<div class="page">${part ? labelHtml(part, { barcode: { height: Math.round(preset.barcodeMaxH * 3.2), width: barcodeBaseWidth, fontSize: 7 } }) : ""}</div>`).join("")}
      </body></html>`;
  }

  const labels = flatLabels.value;
  const offset = Math.max(0, Number(startCell.value) - 1);
  const pages = [];
  let cursor = 0;
  let pageIndex = 0;
  do {
    const slots = Array(A4_PER_SHEET.value).fill(null);
    let slot = pageIndex === 0 ? offset : 0;
    while (slot < A4_PER_SHEET.value && cursor < labels.length) {
      slots[slot] = labels[cursor];
      slot += 1;
      cursor += 1;
    }
    pages.push(slots);
    pageIndex += 1;
  } while (cursor < labels.length);

  return `<!doctype html><html><head><meta charset="utf-8"><title>Etiquetas A4</title>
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
};

/** 80mm 标签：画到 canvas 按位图送 print-agent，静默出纸不走浏览器打印框。 */
const drawLabelCanvas = (part) => {
  const DPM = 8;
  const W = 576;
  const preset = activeLabelPreset.value;
  const H = Math.max(120, Math.round(preset.h * DPM));
  const canvas = document.createElement("canvas");
  canvas.width = W;
  canvas.height = H;
  const ctx = canvas.getContext("2d");
  ctx.fillStyle = "#fff";
  ctx.fillRect(0, 0, W, H);
  ctx.strokeStyle = "#000";
  ctx.lineWidth = 2;
  ctx.strokeRect(1, 1, W - 3, H - 3);

  const pad = Math.round(preset.padding * DPM);
  let cursorY = pad + 4;

  if (showName.value) {
    const size = Math.max(18, Math.round(preset.nameSize * 1.9));
    ctx.fillStyle = "#000";
    ctx.font = `800 ${size}px Arial, sans-serif`;
    ctx.textAlign = "center";
    const text = String(part?.name || part?.oem || "");
    const maxWidth = W - pad * 2;
    const lines = [];
    let line = "";
    for (const word of text.split(/\s+/)) {
      const next = line ? `${line} ${word}` : word;
      if (ctx.measureText(next).width > maxWidth && line) {
        lines.push(line);
        line = word;
      } else {
        line = next;
      }
    }
    if (line) lines.push(line);
    for (const l of lines.slice(0, preset.nameLines)) {
      ctx.fillText(l, W / 2, cursorY + size);
      cursorY += Math.round(size * 1.15);
    }
    cursorY += 4;
  }

  const code = String(part?.oem || "").trim();
  if (showBarcode.value && code) {
    const barcodeCanvas = document.createElement("canvas");
    try {
      JsBarcode(barcodeCanvas, code, {
        format: isValidEan13(code) ? "EAN13" : "CODE128",
        width: 2,
        height: Math.max(30, Math.round(preset.barcodeMaxH * 1.6 * DPM * 0.42)),
        displayValue: true,
        fontSize: 16,
        margin: 0,
        background: "#ffffff",
        lineColor: "#000000",
      });
      const maxW = W - pad * 2;
      const maxH = Math.max(40, Math.round(preset.barcodeMaxH * DPM * 0.8));
      const scale = Math.min(1, maxW / barcodeCanvas.width, maxH / barcodeCanvas.height);
      const dw = Math.round(barcodeCanvas.width * scale);
      const dh = Math.round(barcodeCanvas.height * scale);
      ctx.drawImage(barcodeCanvas, Math.round((W - dw) / 2), cursorY, dw, dh);
      cursorY += dh + 2;
    } catch {
      /* 条码内容不合法时只跳条码，不拦整张标签 */
    }
  }

  const footY = H - pad - 4;
  const price = displayPrice(part);
  const priceSize = Math.max(22, Math.round(preset.priceSize * 2.1));
  ctx.fillStyle = "#000";
  ctx.textAlign = "right";
  ctx.font = `900 ${priceSize}px Arial, sans-serif`;
  ctx.fillText(price.primary, W - pad, footY);
  if (price.secondary) {
    ctx.font = `700 ${Math.max(14, Math.round(priceSize * 0.55))}px Arial, sans-serif`;
    ctx.fillText(price.secondary, W - pad, footY - priceSize);
  }
  if (showOem.value) {
    ctx.textAlign = "left";
    ctx.font = `700 ${Math.max(14, Math.round(preset.oemSize * 2))}px "Courier New", monospace`;
    ctx.fillText(String(part?.oem || ""), pad, footY);
  }
  if (showPriceType.value) {
    ctx.textAlign = "left";
    ctx.font = `800 ${Math.max(12, Math.round(preset.typeSize * 2))}px Arial, sans-serif`;
    ctx.fillText(typeLabel.value, pad, footY - priceSize);
  }
  return canvas;
};

const printThermalLabels = async () => {
  if (labelBusy.value) return;
  labelBusy.value = true;
  labelError.value = "";
  try {
    for (const part of flatLabels.value) {
      if (!part) continue;
      await printBitmap(canvasToRasterPayload(drawLabelCanvas(part)));
    }
  } catch (e) {
    labelError.value =
      e?.message || "No se pudo imprimir en la impresora térmica. Revise el agente de impresión.";
  } finally {
    labelBusy.value = false;
  }
};

const printLabels = () => {
  if (!parts.value.length) return;
  if (mode.value === "thermal") {
    printThermalLabels();
    return;
  }
  const frame = document.createElement("iframe");
  frame.setAttribute("aria-hidden", "true");
  frame.style.position = "fixed";
  frame.style.right = "0";
  frame.style.bottom = "0";
  frame.style.width = "0";
  frame.style.height = "0";
  frame.style.border = "0";
  document.body.appendChild(frame);

  const doc = frame.contentWindow.document;
  doc.open();
  doc.write(buildPrintDocument());
  doc.close();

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
};

defineExpose({ open, close });
</script>

<template>
  <Teleport to="body">
    <div
      v-if="visible"
      class="pointer-events-auto fixed inset-0 z-[9999] erp-modal-overlay flex items-center justify-center p-3 sm:p-6"
      @click.self="close"
    >
      <div class="flex max-h-[94vh] w-full max-w-6xl flex-col overflow-hidden rounded-xl border border-line bg-surface shadow-xl">
        <div class="flex shrink-0 items-center justify-between border-b border-line bg-surface-raised/50 px-5 py-3">
          <div class="flex items-center gap-3">
            <span class="flex h-9 w-9 items-center justify-center rounded-lg bg-accent/10 text-accent"><Tag :size="18" /></span>
            <div>
              <h3 class="font-bold text-primary">{{ $tv("Etiquetas de precio") }}</h3>
              <p class="text-[11px] font-medium text-muted">{{ $tv("Elija el formato y el precio antes de imprimir.") }}</p>
            </div>
          </div>
          <AppButton variant="ghost" size="sm" icon-only :icon="X" :tooltip="$tv('Cerrar')" @click="close" />
        </div>

        <div class="grid min-h-0 flex-1 xl:grid-cols-[330px_minmax(0,1fr)]">
          <aside class="space-y-5 overflow-y-auto border-b border-line bg-surface px-5 py-4 xl:border-b-0 xl:border-r">
            <div>
              <p class="mb-2 text-[10px] font-black uppercase tracking-wider text-muted">{{ $tv("Formato de impresión") }}</p>
              <div class="grid grid-cols-2 gap-2">
                <button type="button" class="rounded-xl border px-3 py-3 text-left transition-colors" :class="mode === 'thermal' ? 'border-accent bg-accent/5 text-accent' : 'border-line bg-surface text-secondary hover:border-accent/50'" @click="mode = 'thermal'">
                  <Rows3 :size="18" />
                  <span class="mt-1 block text-xs font-black">80 mm</span>
                  <span class="block text-[10px] font-medium opacity-75">{{ $tv("Etiqueta individual") }}</span>
                </button>
                <button type="button" class="rounded-xl border px-3 py-3 text-left transition-colors" :class="mode === 'a4' ? 'border-accent bg-accent/5 text-accent' : 'border-line bg-surface text-secondary hover:border-accent/50'" @click="mode = 'a4'">
                  <FileText :size="18" />
                  <span class="mt-1 block text-xs font-black">A4</span>
                  <span class="block text-[10px] font-medium opacity-75">Hoja {{ A4_COLS }} × {{ A4_ROWS }}</span>
                </button>
              </div>

              <div class="mt-3">
                <p class="mb-2 text-[10px] font-black uppercase tracking-wider text-muted">{{ $tv("Tamaño de etiqueta") }}</p>
                <div class="grid grid-cols-3 gap-1.5">
                  <button
                    v-for="preset in LABEL_PRESETS"
                    :key="preset.id"
                    type="button"
                    class="rounded-lg border px-2 py-2 text-center transition-colors"
                    :class="labelPreset === preset.id ? 'border-accent bg-accent/5 text-accent' : 'border-line bg-surface text-secondary hover:border-accent/50'"
                    @click="labelPreset = preset.id"
                  >
                    <span class="block text-[10px] font-black">{{ preset.label }}</span>
                    <span class="block text-[9px] font-medium opacity-70">mm</span>
                  </button>
                </div>
              </div>
            </div>

            <div>
              <p class="mb-2 text-[10px] font-black uppercase tracking-wider text-muted">{{ $tv("Tipo de precio") }}</p>
              <div class="grid grid-cols-3 gap-1 rounded-lg border border-line bg-surface p-0.5">
                <button v-for="item in priceTypes" :key="item.value" type="button" class="h-8 rounded-md text-[10px] font-black transition-colors" :class="priceType === item.value ? 'bg-accent text-white' : 'text-muted hover:text-primary'" @click="priceType = item.value">{{ item.label }}</button>
              </div>
            </div>

            <div>
              <p class="mb-2 text-[10px] font-black uppercase tracking-wider text-muted">{{ $tv("Moneda") }}</p>
              <div class="grid grid-cols-3 gap-1 rounded-lg border border-line bg-surface p-0.5">
                <button v-for="item in currencies" :key="item.value" type="button" class="h-8 rounded-md text-[10px] font-black transition-colors" :class="currency === item.value ? 'bg-accent text-white' : 'text-muted hover:text-primary'" @click="currency = item.value">{{ item.label }}</button>
              </div>
              <p class="mt-1.5 text-[10px] font-medium text-muted">BCV: <span class="font-mono font-bold text-primary">{{ rateLabel }}</span> Bs/USD</p>
            </div>

            <div>
              <p class="mb-2 text-[10px] font-black uppercase tracking-wider text-muted">{{ $tv("Copias por producto") }}</p>
              <div class="flex h-10 items-center overflow-hidden rounded-lg border border-line bg-surface">
                <button type="button" class="flex h-full w-10 items-center justify-center text-muted hover:bg-surface-muted hover:text-primary" @click="copies = Math.max(1, Number(copies) - 1)"><Minus :size="14" /></button>
                <input v-model.number="copies" type="number" min="1" max="99" class="h-full min-w-0 flex-1 border-0 bg-transparent text-center font-mono text-sm font-black text-primary outline-none [appearance:textfield] [&::-webkit-inner-spin-button]:appearance-none [&::-webkit-outer-spin-button]:appearance-none" />
                <button type="button" class="flex h-full w-10 items-center justify-center text-muted hover:bg-surface-muted hover:text-primary" @click="copies = Math.min(99, Number(copies) + 1)"><Plus :size="14" /></button>
              </div>
            </div>

            <div v-if="mode === 'a4'">
              <p class="mb-2 text-[10px] font-black uppercase tracking-wider text-muted">{{ $tv("Empezar en la celda") }}</p>
              <input v-model.number="startCell" type="number" min="1" :max="A4_PER_SHEET" class="h-10 w-full rounded-lg border border-line bg-surface px-3 font-mono text-sm font-bold text-primary outline-none focus:border-accent" />
              <p class="mt-1 text-[10px] font-medium text-muted">{{ $tv("Las celdas anteriores se dejan en blanco.") }}</p>
            </div>

            <div>
              <p class="mb-2 text-[10px] font-black uppercase tracking-wider text-muted">{{ $tv("Contenido") }}</p>
              <div class="grid grid-cols-2 gap-2 text-[11px] font-bold text-secondary">
                <label class="flex cursor-pointer items-center gap-2 rounded-lg border border-line px-2.5 py-2"><input v-model="showName" type="checkbox" class="accent-accent" />{{ $tv("Nombre") }}</label>
                <label class="flex cursor-pointer items-center gap-2 rounded-lg border border-line px-2.5 py-2"><input v-model="showBarcode" type="checkbox" class="accent-accent" />{{ $tv("Código en barras (OEM)") }}</label>
                <label class="flex cursor-pointer items-center gap-2 rounded-lg border border-line px-2.5 py-2"><input v-model="showOem" type="checkbox" class="accent-accent" />{{ $tv("Código") }}</label>
                <label class="flex cursor-pointer items-center gap-2 rounded-lg border border-line px-2.5 py-2"><input v-model="showPriceType" type="checkbox" class="accent-accent" />{{ $tv("Tipo") }}</label>
              </div>
            </div>

            <div class="rounded-lg border border-line bg-surface-raised px-3 py-2 text-[11px] font-medium text-muted">
              <p>{{ parts.length }} {{ $tv("productos") }} · {{ totalLabels }} {{ $tv("etiquetas") }} · {{ totalPages }} {{ $tv("páginas") }}</p>
              <p v-if="mode === 'thermal'" class="mt-1 text-[10px]">{{ $tv("En el diálogo elija la impresora de 80 mm.") }}</p>
              <p v-else class="mt-1 text-[10px]">{{ $tv("Imprima en A4 al 100 %, sin ajustar a la página.") }}</p>
            </div>
          </aside>

          <main class="min-h-[320px] overflow-auto bg-surface-raised p-4 sm:p-6">
            <div v-if="mode === 'thermal'" class="flex flex-col items-center justify-center gap-4">
              <div
                class="rounded-xl bg-surface shadow-md"
                :style="{
                  width: `${LABEL_W_MM}mm`,
                  height: `${LABEL_H_MM}mm`,
                  padding: `${activeLabelPreset.padding}mm`,
                  display: 'flex',
                  flexDirection: 'column',
                  justifyContent: 'space-between',
                }"
              >
                <div
                  class="overflow-hidden text-center font-extrabold leading-tight text-primary"
                  :style="{
                    fontSize: `${activeLabelPreset.nameSize}pt`,
                    height: showBarcode && parts[0]?.oem ? `${activeLabelPreset.nameHeight}mm` : 'auto',
                    display: showBarcode && parts[0]?.oem ? '-webkit-box' : 'flex',
                    alignItems: showBarcode && parts[0]?.oem ? 'initial' : 'center',
                    justifyContent: showBarcode && parts[0]?.oem ? 'initial' : 'center',
                    flex: showBarcode && parts[0]?.oem ? '0 0 auto' : '1 1 auto',
                    WebkitBoxOrient: 'vertical',
                    WebkitLineClamp: showBarcode && parts[0]?.oem ? activeLabelPreset.nameLines : 'unset',
                  }"
                >{{ parts[0]?.name || "—" }}</div>
                <div v-if="showBarcode && parts[0]?.oem" class="flex min-h-0 flex-1 items-center justify-center overflow-hidden">
                  <BarcodeSvg v-if="showBarcode && parts[0]?.oem" :value="parts[0].oem" :height="activeLabelPreset.previewBarcodeH" :width="activeLabelPreset.previewBarcodeW" :font-size="7" fallback-format="CODE128" />
                </div>
                <div class="flex flex-col gap-0.5 leading-none">
                  <span v-if="showOem" class="truncate font-mono text-muted" :style="{ fontSize: `${activeLabelPreset.oemSize}pt` }">{{ parts[0]?.oem || parts[0]?.oem }}</span>
                  <div class="text-right">
                    <span v-if="showPriceType" class="block font-black tracking-wide text-muted" :style="{ fontSize: `${activeLabelPreset.typeSize}pt` }">{{ typeLabel }}</span>
                    <span class="block font-black text-primary" :style="{ fontSize: `${activeLabelPreset.priceSize}pt` }">{{ displayPrice(parts[0] || {}).primary }}</span>
                    <span v-if="displayPrice(parts[0] || {}).secondary" class="mt-0.5 block font-bold text-secondary" :style="{ fontSize: `${Math.max(6, activeLabelPreset.oemSize)}pt` }">{{ displayPrice(parts[0] || {}).secondary }}</span>
                  </div>
                </div>
              </div>
              <p class="text-[11px] font-medium text-muted">{{ $tv("Vista previa de la primera etiqueta") }} · {{ LABEL_W_MM }} × {{ LABEL_H_MM }} mm</p>
            </div>

            <div v-else class="mx-auto max-w-[720px]">
              <div class="rounded-lg bg-white/95 p-[3.8%] shadow-lg" style="aspect-ratio: 210 / 297">
                <div
                  class="grid h-full w-full"
                  :style="{
                    gridTemplateColumns: `repeat(${A4_COLS}, minmax(0, 1fr))`,
                    gridTemplateRows: `repeat(${A4_ROWS}, minmax(0, 1fr))`,
                    columnGap: `${activeLabelPreset.gapX}mm`,
                    rowGap: `${activeLabelPreset.gapY}mm`,
                  }"
                >
                  <div v-for="(part, index) in a4Slots" :key="index" class="flex min-h-0 flex-col justify-between overflow-hidden border border-dashed border-line/80 bg-white/95 p-1.5 text-primary">
                    <template v-if="part">
                      <div v-if="showName" class="overflow-hidden text-center font-extrabold leading-tight" :style="{ fontSize: `${Math.max(6, activeLabelPreset.nameSize - 1.4)}pt`, WebkitLineClamp: showBarcode && part.oem ? activeLabelPreset.nameLines : 'unset', flex: showBarcode && part.oem ? '0 0 auto' : '1 1 auto', display: showBarcode && part.oem ? '-webkit-box' : 'flex', alignItems: showBarcode && part.oem ? 'initial' : 'center', justifyContent: showBarcode && part.oem ? 'initial' : 'center' }">{{ part.name }}</div>
                      <div v-if="showBarcode && part.oem" class="flex min-h-0 flex-1 items-center justify-center overflow-hidden">
                        <BarcodeSvg v-if="showBarcode && part.oem" :value="part.oem" :height="Math.round(activeLabelPreset.previewBarcodeH * 0.55)" :width="activeLabelPreset.previewBarcodeW * 0.8" :font-size="5" fallback-format="CODE128" />
                      </div>
                      <div class="flex flex-col gap-0.5 leading-none">
                        <span v-if="showOem" class="truncate font-mono text-muted" :style="{ fontSize: `${Math.max(5.6, activeLabelPreset.oemSize - 0.6)}pt` }">{{ part.oem }}</span>
                        <div class="text-right">
                          <span v-if="showPriceType" class="block font-black text-muted" :style="{ fontSize: `${Math.max(5.6, activeLabelPreset.typeSize)}pt` }">{{ typeLabel }}</span>
                          <span class="block font-black" :style="{ fontSize: `${Math.max(7, activeLabelPreset.priceSize - 3.2)}pt` }">{{ displayPrice(part).primary }}</span>
                        </div>
                      </div>
                    </template>
                    <span v-else class="m-auto text-[9px] font-bold text-line">{{ index + 1 }}</span>
                  </div>
                </div>
              </div>
              <p class="mt-2 text-center text-[11px] font-medium text-muted">{{ $tv("Vista previa de la primera hoja") }} · A4 {{ A4_COLS }} × {{ A4_ROWS }} · {{ LABEL_W_MM }} × {{ LABEL_H_MM }} mm</p>
            </div>
          </main>
        </div>

        <div class="flex shrink-0 items-center justify-between gap-3 border-t border-line bg-surface-raised/50 px-5 py-3">
          <p v-if="labelError" class="text-[11px] font-bold text-danger">{{ labelError }}</p>
          <p v-else class="hidden text-[11px] font-medium text-muted sm:block">{{ mode === "a4" ? $tv("Revise la hoja antes de imprimir.") : $tv("Revise la etiqueta antes de imprimir.") }}</p>
          <div class="ml-auto flex gap-2">
            <AppButton variant="ghost" size="md" @click="close">{{ $tv("Cancelar") }}</AppButton>
            <AppButton variant="primary" size="md" :icon="Printer" :disabled="!parts.length || labelBusy" :loading="labelBusy" @click="printLabels">{{ $tv("Imprimir") }} {{ totalPages > 1 ? `(${totalPages})` : "" }}</AppButton>
          </div>
        </div>
      </div>
    </div>
  </Teleport>
</template>
