<script setup>
import { ref, computed, watch, onMounted, onBeforeUnmount } from "vue";
import { Printer, Tag, FileText, Rows3, Minus, Plus } from "lucide-vue-next";
import JsBarcode from "jsbarcode";
import { DialogTitle } from "reka-ui";
import AppButton from "../ui/AppButton.vue";
import BaseModal from "../ui/BaseModal.vue";
import BarcodeSvg from "../ui/BarcodeSvg.vue";
import { formatMoney, formatBs, formatNumber } from "../../utils/money";
import { isValidEan13 } from "../../utils/barcode";
import { useInventory } from "../../composables/useInventory";
import { usePrintAgent } from "../../composables/usePrintAgent";
import { canvasToRasterPayload } from "../../utils/print/thermalBitmap";
import { qrMatrix } from "../../utils/print/qr";
import {
  buildLabelPrintDocument,
  displayPrice as sharedDisplayPrice,
  flattenLabels,
  getLabelPreset,
  labelPresetForTemplate,
  labelTemplateBlocks,
  priceFor as sharedPriceFor,
} from "../../mobile/labelPrint";
import { refreshPrintTemplate } from "../../composables/usePrintTemplate";

const labelPreset = ref("standard");
// 生效标签模板（仅自定义模板时非空）：覆盖尺寸、区块与选项，与移动端共用 labelPrint.js。
const labelTemplate = ref(null);
const activeLabelPreset = computed(() =>
  labelPresetForTemplate(getLabelPreset(labelPreset.value), labelTemplate.value),
);
const templateBlocks = computed(() => labelTemplateBlocks(labelTemplate.value));
const templateBlockOpt = (type, key, fallback) => {
  const block = (templateBlocks.value || []).find((item) => item.type === type);
  if (!block || !block.options || block.options[key] === undefined) return fallback;
  return block.options[key];
};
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
const productCount = ref(0);
const mode = ref("thermal");
const priceType = ref("retail");
const currency = ref("USD");
const copies = ref(1);
const startCell = ref(1);
const showName = ref(true);
const showBarcode = ref(true);
const showProductCode = ref(true);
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
  productCount.value = Math.max(1, Number(options.productCount) || parts.value.length || 1);
  mode.value = options.mode || "thermal";
  copies.value = Math.max(1, Math.min(99, Number(options.copies) || 1));
  startCell.value = 1;
  visible.value = true;
  refreshPrintTemplate("label", "label", "html", { maxAgeMs: 30000 })
    .then((template) => {
      labelTemplate.value = template;
      const start = Number(template?.layout?.start_cell) || 1;
      startCell.value = Math.max(1, Math.min(A4_PER_SHEET.value, start));
    })
    .catch(() => {});
};

const close = () => {
  visible.value = false;
};

// 标签弹窗和商品详情是两个并列的 Reka DialogRoot，默认都会响应 ESC。
// 在捕获阶段只关标签并阻断事件，避免把下面的商品详情一起关掉。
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

const priceFor = (part) => sharedPriceFor(part, priceType.value);
const displayPrice = (part) =>
  sharedDisplayPrice(part, {
    mode: mode.value,
    priceType: priceType.value,
    currency: currency.value,
    bcvRate: bcvRate.value,
  });

const typeLabel = computed(
  () => priceTypes.find((item) => item.value === priceType.value)?.label || "DETAL",
);

/** 模板模式下标签的生效开关与选项（无模板时退回旧开关）。 */
const labelFlags = computed(() => {
  const blocks = templateBlocks.value;
  if (!blocks) {
    return {
      name: showName.value,
      barcode: showBarcode.value,
      price: true,
      code: showProductCode.value,
      type: showPriceType.value,
      nameLines: activeLabelPreset.value.nameLines,
      showBrand: false,
      barcodeFormat: "auto",
      barcodeShowText: true,
      barcodeHeightMm: activeLabelPreset.value.barcodeMaxH,
      showUsd: true,
      showBs: currency.value !== "USD",
      showProductCode: showProductCode.value,
      showCode: false,
      nameFontSize: 0,
      nameAlign: "center",
      nameUppercase: false,
      priceFontSize: 0,
      priceAlign: "right",
      codeFontSize: 0,
      codeAlign: "left",
      typeFontSize: 0,
      typeAlign: "left",
      showType: showPriceType.value,
    };
  }
  const types = new Set(blocks.map((block) => block.type));
  return {
    name: types.has("name"),
    barcode: types.has("barcode") && showBarcode.value,
    price: types.has("price"),
    code: types.has("product_code"),
    type: types.has("type"),
    nameLines: Math.max(
      1,
      Math.min(4, Number(templateBlockOpt("name", "lines", activeLabelPreset.value.nameLines)) || 2),
    ),
    showBrand: Boolean(templateBlockOpt("name", "show_brand", true)),
    barcodeFormat: templateBlockOpt("barcode", "format", "auto"),
    barcodeShowText: Boolean(templateBlockOpt("barcode", "show_text", true)),
    barcodeHeightMm: Math.max(
      5,
      Math.min(25, Number(templateBlockOpt("barcode", "height_mm", activeLabelPreset.value.barcodeMaxH)) || 12),
    ),
    showUsd: Boolean(templateBlockOpt("price", "show_usd", true)),
    showBs: Boolean(templateBlockOpt("price", "show_bs", true)),
    showProductCode: Boolean(templateBlockOpt("product_code", "show_product_code", true)),
    showCode: Boolean(templateBlockOpt("product_code", "show_code", true)),
    showType: Boolean(templateBlockOpt("type", "show_type", true)),
    nameFontSize: Number(templateBlockOpt("name", "font_size", 0)) || 0,
    nameAlign: String(templateBlockOpt("name", "align", "center")),
    nameUppercase: Boolean(templateBlockOpt("name", "uppercase", false)),
    priceFontSize: Number(templateBlockOpt("price", "font_size", 0)) || 0,
    priceAlign: String(templateBlockOpt("price", "align", "right")),
    codeFontSize: Number(templateBlockOpt("product_code", "font_size", 0)) || 0,
    codeAlign: String(templateBlockOpt("product_code", "align", "left")),
    typeFontSize: Number(templateBlockOpt("type", "font_size", 0)) || 0,
    typeAlign: String(templateBlockOpt("type", "align", "left")),
  };
});

/** 模板模式下价格区块的显示组合（show_usd / show_bs）。 */
const templateDisplayPrice = (part) => {
  const flags = labelFlags.value;
  const usd = priceFor(part);
  const usdText = formatMoney(usd, { withSymbol: mode.value !== "a4" });
  const bsText = bcvRate.value > 0 ? formatBs(usd, bcvRate.value) : "";
  if (flags.showUsd && flags.showBs) return { primary: usdText, secondary: bsText };
  if (flags.showBs) return { primary: bsText, secondary: "" };
  return { primary: usdText, secondary: "" };
};


const flatLabels = computed(() => flattenLabels(parts.value, copies.value));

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

/** 80mm 标签：画到 canvas 按位图送 print-agent，静默出纸不走浏览器打印框。 */
const drawLabelCanvas = (part) => {
  const DPM = 8;
  const W = 576;
  const preset = activeLabelPreset.value;
  const flags = labelFlags.value;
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
  const maxWidth = W - pad * 2;

  if (flags.name) {
    const size = Math.max(14, Math.round((flags.nameFontSize > 0 ? flags.nameFontSize : preset.nameSize) * 1.9));
    const align = ["left", "center", "right"].includes(flags.nameAlign) ? flags.nameAlign : "center";
    const anchorX = align === "left" ? pad : align === "right" ? W - pad : W / 2;
    ctx.fillStyle = "#000";
    ctx.textAlign = align;
    if (flags.showBrand && part?.brand) {
      const brandSize = Math.max(11, Math.round(size * 0.55));
      ctx.font = `700 ${brandSize}px Arial, sans-serif`;
      ctx.fillText(String(part.brand).toUpperCase(), anchorX, cursorY + brandSize);
      cursorY += Math.round(brandSize * 1.25);
    }
    ctx.font = `800 ${size}px Arial, sans-serif`;
    const rawText = String(part?.name || part?.code || "");
    const text = flags.nameUppercase ? rawText.toUpperCase() : rawText;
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
    for (const l of lines.slice(0, flags.nameLines)) {
      ctx.fillText(l, anchorX, cursorY + size);
      cursorY += Math.round(size * 1.15);
    }
    cursorY += 4;
  }

  const code = String(part?.code || "").trim();
  if (flags.barcode && code && flags.barcodeFormat === "qr") {
    const matrix = qrMatrix(code);
    if (matrix) {
      const qrSize = Math.max(60, Math.round(flags.barcodeHeightMm * DPM));
      const quiet = 2;
      const total = matrix.size + quiet * 2;
      const cell = Math.max(1, Math.floor(Math.min(maxWidth, qrSize) / total));
      const drawSize = cell * total;
      const left = Math.round((W - drawSize) / 2);
      ctx.fillStyle = "#fff";
      ctx.fillRect(left, cursorY, drawSize, drawSize);
      ctx.fillStyle = "#000";
      for (let r = 0; r < matrix.size; r += 1) {
        for (let c = 0; c < matrix.size; c += 1) {
          if (matrix.isDark(r, c)) {
            ctx.fillRect(left + (c + quiet) * cell, cursorY + (r + quiet) * cell, cell, cell);
          }
        }
      }
      cursorY += drawSize + 2;
    }
  } else if (flags.barcode && code) {
    const barcodeCanvas = document.createElement("canvas");
    const format =
      flags.barcodeFormat === "ean13"
        ? "EAN13"
        : flags.barcodeFormat === "code128"
          ? "CODE128"
          : isValidEan13(code)
            ? "EAN13"
            : "CODE128";
    try {
      JsBarcode(barcodeCanvas, code, {
        format,
        width: 2,
        height: Math.max(30, Math.round(flags.barcodeHeightMm * 1.6 * DPM * 0.42)),
        displayValue: flags.barcodeShowText,
        fontSize: 16,
        margin: 0,
        background: "#ffffff",
        lineColor: "#000000",
      });
      const maxH = Math.max(40, Math.round(flags.barcodeHeightMm * DPM * 0.8));
      const scale = Math.min(1, maxWidth / barcodeCanvas.width, maxH / barcodeCanvas.height);
      const dw = Math.round(barcodeCanvas.width * scale);
      const dh = Math.round(barcodeCanvas.height * scale);
      ctx.drawImage(barcodeCanvas, Math.round((W - dw) / 2), cursorY, dw, dh);
      cursorY += dh + 2;
    } catch {
      /* 条码内容不合法时只跳条码，不拦整张标签 */
    }
  }

  const footY = H - pad - 4;
  const price = flags.price
    ? templateBlocks.value
      ? templateDisplayPrice(part)
      : displayPrice(part)
    : null;
  const typeSize = Math.max(12, Math.round((flags.typeFontSize > 0 ? flags.typeFontSize : preset.typeSize) * 2));
  const typeAlign = ["left", "center", "right"].includes(flags.typeAlign) ? flags.typeAlign : "left";
  const typeX = typeAlign === "left" ? pad : typeAlign === "right" ? W - pad : W / 2;
  if (price && price.primary) {
    const priceSize = Math.max(22, Math.round((flags.priceFontSize > 0 ? flags.priceFontSize : preset.priceSize) * 2.1));
    const priceAlign = ["left", "center", "right"].includes(flags.priceAlign) ? flags.priceAlign : "right";
    const priceX = priceAlign === "left" ? pad : priceAlign === "center" ? W / 2 : W - pad;
    ctx.fillStyle = "#000";
    ctx.textAlign = priceAlign;
    ctx.font = `900 ${priceSize}px Arial, sans-serif`;
    ctx.fillText(price.primary, priceX, footY);
    if (price.secondary) {
      ctx.font = `700 ${Math.max(14, Math.round(priceSize * 0.55))}px Arial, sans-serif`;
      ctx.fillText(price.secondary, priceX, footY - priceSize);
    }
    if (flags.showType) {
      ctx.textAlign = typeAlign;
      ctx.font = `800 ${typeSize}px Arial, sans-serif`;
      ctx.fillText(typeLabel.value, typeX, footY - priceSize);
    }
  } else if (flags.showType) {
    ctx.textAlign = typeAlign;
    ctx.fillStyle = "#000";
    ctx.font = `800 ${typeSize}px Arial, sans-serif`;
    ctx.fillText(typeLabel.value, typeX, footY);
  }
  const codeTexts = [];
  if (flags.showProductCode && part?.code) codeTexts.push(part.code);
  if (flags.showCode && part?.internal_code) codeTexts.push(part.internal_code);
  if (codeTexts.length) {
    const codeAlign = ["left", "center", "right"].includes(flags.codeAlign) ? flags.codeAlign : "left";
    const codeX = codeAlign === "left" ? pad : codeAlign === "right" ? W - pad : W / 2;
    ctx.textAlign = codeAlign;
    ctx.fillStyle = "#000";
    ctx.font = `700 ${Math.max(14, Math.round((flags.codeFontSize > 0 ? flags.codeFontSize : preset.codeSize) * 2))}px "Courier New", monospace`;
    ctx.fillText(codeTexts.join(" · "), codeX, footY);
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
  doc.write(
    buildLabelPrintDocument({
      parts: parts.value,
      preset: getLabelPreset(labelPreset.value),
      mode: mode.value,
      priceType: priceType.value,
      currency: currency.value,
      bcvRate: bcvRate.value,
      copies: copies.value,
      startCell: startCell.value,
      showName: showName.value,
      showBarcode: showBarcode.value,
      showProductCode: showProductCode.value,
      showPriceType: showPriceType.value,
      template: labelTemplate.value,
    }),
  );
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
  <BaseModal
    :visible="visible"
    :title="$tv('Etiquetas de precio')"
    size="2xl"
    :escape-closes="false"
    header-class="!px-5 !py-3 bg-surface-raised/50"
    body-class="p-0 overflow-hidden"
    panel-class="max-h-[94vh]"
    @close="close"
  >
    <template #header>
      <div class="flex items-center gap-3">
        <span class="flex h-9 w-9 items-center justify-center rounded-lg bg-accent/10 text-accent"><Tag :size="18" /></span>
        <div>
          <DialogTitle as="h3" class="font-bold text-primary">{{ $tv("Etiquetas de precio") }}</DialogTitle>
          <p class="text-[11px] font-medium text-muted">{{ $tv("Elija el formato y el precio antes de imprimir.") }}</p>
        </div>
      </div>
    </template>

    <div data-testid="part-label-modal" class="flex h-full min-h-0 flex-col">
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
                <label class="flex cursor-pointer items-center gap-2 rounded-lg border border-line px-2.5 py-2"><input v-model="showBarcode" type="checkbox" class="accent-accent" />{{ $tv("Código en barras") }}</label>
                <label class="flex cursor-pointer items-center gap-2 rounded-lg border border-line px-2.5 py-2"><input v-model="showProductCode" type="checkbox" class="accent-accent" />{{ $tv("Código") }}</label>
                <label class="flex cursor-pointer items-center gap-2 rounded-lg border border-line px-2.5 py-2"><input v-model="showPriceType" type="checkbox" class="accent-accent" />{{ $tv("Tipo") }}</label>
              </div>
            </div>

            <div class="rounded-lg border border-line bg-surface-raised px-3 py-2 text-[11px] font-medium text-muted">
              <p>{{ productCount }} {{ $tv("productos") }} · {{ totalLabels }} {{ $tv("etiquetas") }} · {{ totalPages }} {{ $tv("páginas") }}</p>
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
                    height: showBarcode && parts[0]?.code ? `${activeLabelPreset.nameHeight}mm` : 'auto',
                    display: showBarcode && parts[0]?.code ? '-webkit-box' : 'flex',
                    alignItems: showBarcode && parts[0]?.code ? 'initial' : 'center',
                    justifyContent: showBarcode && parts[0]?.code ? 'initial' : 'center',
                    flex: showBarcode && parts[0]?.code ? '0 0 auto' : '1 1 auto',
                    WebkitBoxOrient: 'vertical',
                    WebkitLineClamp: showBarcode && parts[0]?.code ? activeLabelPreset.nameLines : 'unset',
                  }"
                >{{ parts[0]?.name || "—" }}</div>
                <div v-if="showBarcode && parts[0]?.code" class="flex min-h-0 flex-1 items-center justify-center overflow-hidden">
                  <BarcodeSvg v-if="showBarcode && parts[0]?.code" :value="parts[0].code" :height="activeLabelPreset.previewBarcodeH" :width="activeLabelPreset.previewBarcodeW" :font-size="7" fallback-format="CODE128" />
                </div>
                <div class="flex flex-col gap-0.5 leading-none">
                  <span v-if="showProductCode" class="truncate font-mono text-muted" :style="{ fontSize: `${activeLabelPreset.codeSize}pt` }">{{ parts[0]?.code }}</span>
                  <div class="text-right">
                    <span v-if="showPriceType" class="block font-black tracking-wide text-muted" :style="{ fontSize: `${activeLabelPreset.typeSize}pt` }">{{ typeLabel }}</span>
                    <span class="block font-black text-primary" :style="{ fontSize: `${activeLabelPreset.priceSize}pt` }">{{ displayPrice(parts[0] || {}).primary }}</span>
                    <span v-if="displayPrice(parts[0] || {}).secondary" class="mt-0.5 block font-bold text-secondary" :style="{ fontSize: `${Math.max(6, activeLabelPreset.codeSize)}pt` }">{{ displayPrice(parts[0] || {}).secondary }}</span>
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
                      <div v-if="showName" class="overflow-hidden text-center font-extrabold leading-tight" :style="{ fontSize: `${Math.max(6, activeLabelPreset.nameSize - 1.4)}pt`, WebkitLineClamp: showBarcode && part.code ? activeLabelPreset.nameLines : 'unset', flex: showBarcode && part.code ? '0 0 auto' : '1 1 auto', display: showBarcode && part.code ? '-webkit-box' : 'flex', alignItems: showBarcode && part.code ? 'initial' : 'center', justifyContent: showBarcode && part.code ? 'initial' : 'center' }">{{ part.name }}</div>
                      <div v-if="showBarcode && part.code" class="flex min-h-0 flex-1 items-center justify-center overflow-hidden">
                        <BarcodeSvg v-if="showBarcode && part.code" :value="part.code" :height="Math.round(activeLabelPreset.previewBarcodeH * 0.55)" :width="activeLabelPreset.previewBarcodeW * 0.8" :font-size="5" fallback-format="CODE128" />
                      </div>
                      <div class="flex flex-col gap-0.5 leading-none">
                        <span v-if="showProductCode" class="truncate font-mono text-muted" :style="{ fontSize: `${Math.max(5.6, activeLabelPreset.codeSize - 0.6)}pt` }">{{ part.code }}</span>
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
    </div>

    <template #footer-meta>
      <p v-if="labelError" class="text-[11px] font-bold text-danger">{{ labelError }}</p>
      <p v-else class="hidden text-[11px] font-medium text-muted sm:block">{{ mode === "a4" ? $tv("Revise la hoja antes de imprimir.") : $tv("Revise la etiqueta antes de imprimir.") }}</p>
    </template>
    <template #footer>
      <AppButton variant="ghost" size="md" @click="close">{{ $tv("Cancelar") }}</AppButton>
      <AppButton variant="primary" size="md" :icon="Printer" :disabled="!parts.length || labelBusy" :loading="labelBusy" @click="printLabels">{{ $tv("Imprimir") }} {{ totalPages > 1 ? `(${totalPages})` : "" }}</AppButton>
    </template>
  </BaseModal>
</template>
