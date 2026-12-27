import { computed, getCurrentInstance, nextTick, onBeforeUnmount, ref, watch } from "vue";
import { printTemplatesApi } from "../api/printTemplates";
import { localize } from "./useI18n";
import { renderThermalHtml } from "../utils/print/receipt";
import { renderPdfPreviewHtml } from "../utils/print/pdfPreview";
import { LABEL_PRESETS, buildLabelPrintDocument } from "../mobile/labelPrint";

export const PREVIEW_SAMPLE_RECEIPT = {
  order_no: "D-EJEMPLO-1",
  company_name: "Comercial Ejemplo, C.A.",
  rif: "J-12345678-9",
  address: "Av. Principal, Valencia",
  phone: "0414-1234567",
  client_name: "Juan Pérez",
  cashier: "María",
  date: "23/12/2026",
  print_time: "10:45",
  copy_label: "COPIA CLIENTE",
  exchange_rate: 36.5,
  items: [
    { name: "Producto de ejemplo A", code: "SKU-1001", quantity: 2, unit_label: "Unidad", price: 10 },
    { name: "Producto de ejemplo B", code: "SKU-1002", quantity: 1, unit_label: "Paquete", price: 30 },
  ],
  // 小计 38,79 + IVA 6,21 = 45（商品合计 50 − 10% 折扣 5）+ IGTF 0,60（现金美元 20 × 3%）= 45,60
  gross_amount_usd: 50,
  discount_amount_usd: 5,
  client_discount_percent: 10,
  base_usd: 38.79,
  tax_usd: 6.21,
  igtf_amount_usd: 0.6,
  total_usd: 45.6,
  total_bs: 1664.4,
  payment: { cashUsd: 20, cardPos: 934.4 },
  reference: "REF-001",
};

export const PREVIEW_SAMPLE_PART = {
  id: 1,
  code: "SKU-1001",
  internal_code: "INT-001",
  name: "Producto de ejemplo",
  brand: "GENÉRICA",
  price: 10,
  discount_percent: 10,
};

/**
 * 打印模板编辑器预览核心：预览 HTML、滚动记忆、分页编辑、校准状态与样张打印。
 * iframe 内交互（bridge）不在此处，保持渲染/状态与 DOM 交互分层。
 */
export function usePrintTemplatePreview({
  calibrationMode,
  clearElementSelection,
  current,
  draft,
  editorOpen,
  family,
  getA4LayoutTarget = () => false,
  getElementList = () => [],
  getLayoutActive = () => false,
  onPreviewLoad = () => {},
  previewEditPage,
  previewPageCount,
  selectedLayoutBlock,
  showToast,
  printReceipt,
}) {
  const comboMenuOpen = ref(false);
  const previewFrame = ref(null);
  const previewScrollMemory = { context: "", left: 0, top: 0 };
  const frozenPreviewHtml = ref(null);
  let previewScrollCleanup = null;

  function currentPreviewContext() {
    const c = current.value;
    if (!c) return "";
    return `${c.doc_type}|${c.paper}|${c.renderer}|${c.version || ""}|${c.source || ""}`;
  }

  function previewScroller(doc) {
    return doc?.scrollingElement || doc?.documentElement || null;
  }

  function invalidatePreview() {
    frozenPreviewHtml.value = null;
  }

  function capturePreviewScroll(doc) {
    const scroller = previewScroller(doc);
    if (!scroller) return;
    previewScrollMemory.left = scroller.scrollLeft || 0;
    previewScrollMemory.top = scroller.scrollTop || 0;
  }

  function bindPreviewScroll(doc) {
    previewScrollCleanup?.();
    previewScrollCleanup = null;
    const scroller = previewScroller(doc);
    if (!scroller) return;
    const context = currentPreviewContext();
    if (previewScrollMemory.context !== context) {
      previewScrollMemory.context = context;
      previewScrollMemory.left = 0;
      previewScrollMemory.top = 0;
    }
    const targetLeft = previewScrollMemory.left;
    const targetTop = previewScrollMemory.top;
    let restoring = true;
    const apply = () => {
      if (previewFrame.value?.contentDocument !== doc) return;
      scroller.scrollLeft = targetLeft;
      scroller.scrollTop = targetTop;
    };
    apply();
    requestAnimationFrame(() => {
      apply();
      restoring = false;
    });
    const win = doc.defaultView;
    const handler = () => {
      if (restoring || previewFrame.value?.contentDocument !== doc) return;
      capturePreviewScroll(doc);
    };
    win?.addEventListener("scroll", handler, { passive: true });
    previewScrollCleanup = () => {
      try {
        win?.removeEventListener("scroll", handler);
      } catch {
        /* iframe 已销毁 */
      }
      previewScrollCleanup = null;
    };
  }

  function cleanupPreviewScroll() {
    previewScrollCleanup?.();
  }

  const previewHtml = computed(() => {
    if (frozenPreviewHtml.value !== null) return frozenPreviewHtml.value;
    if (!draft.value || !current.value) return "";
    const combo = current.value;
    if (combo.renderer === "pdf") {
      // A4/A5/Carta/预印单：用样例数据生成与模板区块同步的纸面预览，支持纸面直拖。
      return renderPdfPreviewHtml(combo.doc_type, combo.paper, draft.value);
    }
    if (family.value === "thermal") {
      // HTML 浏览器打印与 ESC/POS 共用同一份热敏模板结构，统一用热敏 HTML 做近似预览。
      return renderThermalHtml(PREVIEW_SAMPLE_RECEIPT, { template: draft.value, paper: combo.paper });
    }
    if (family.value === "label") {
      return buildLabelPrintDocument({
        parts: [PREVIEW_SAMPLE_PART],
        preset: LABEL_PRESETS[1],
        mode: "thermal",
        currency: "BOTH",
        bcvRate: 36.5,
        template: draft.value,
      });
    }
    return "";
  });

  const isCalibrationTarget = computed(
    () =>
      Boolean(
        draft.value &&
          current.value &&
          current.value.doc_type === "control_interno" &&
          family.value === "preprint" &&
          previewHtml.value,
      ),
  );
  const isCalibrationActive = computed(() => calibrationMode.value && isCalibrationTarget.value);

  watch(isCalibrationActive, () => {
    nextTick(() => {
      if (!editorOpen.value) return;
      onPreviewLoad();
    });
  });

  function clampPreviewEditPage(page) {
    return Math.max(1, Math.min(Math.max(1, previewPageCount.value || 1), Math.round(Number(page) || 1)));
  }

  function editPageForElement(el) {
    if (!el) return 0;
    let root = el;
    let guard = 0;
    const elements = getElementList() || [];
    while (root.parent_id && guard < 8) {
      const parent = elements.find((item) => item && item.id === root.parent_id);
      if (!parent) break;
      root = parent;
      guard += 1;
    }
    const scope = ["first", "all", "last"].includes(root.page_scope) ? root.page_scope : "first";
    if (scope === "first") return 1;
    if (scope === "last") return Math.max(1, previewPageCount.value || 1);
    return 0;
  }

  function setPreviewEditPage(page, { force = false, keepSelection = false } = {}) {
    const next = clampPreviewEditPage(page);
    if (!force && next === previewEditPage.value) return;
    previewEditPage.value = next;
    if (!keepSelection) {
      selectedLayoutBlock.value = "";
      clearElementSelection();
    }
    if (!editorOpen.value) return;
    const doc = previewFrame.value?.contentDocument;
    if (!doc || !doc.querySelector(".page-wrap[data-page-wrap]")) return;
    onPreviewLoad();
    requestAnimationFrame(() => {
      const targetDoc = previewFrame.value?.contentDocument;
      const wrap = targetDoc?.querySelector(`.page-wrap[data-page-wrap="${next}"]`);
      if (!wrap || !targetDoc) return;
      wrap.style.scrollMarginTop = "18px";
      wrap.scrollIntoView({ block: "start", inline: "nearest" });
      capturePreviewScroll(targetDoc);
    });
  }

  function stepPreviewEditPage(delta) {
    setPreviewEditPage(clampPreviewEditPage(previewEditPage.value + delta));
  }

  function ensurePreviewPageForElement(el) {
    if (!el || !getA4LayoutTarget()) return;
    const total = previewPageCount.value || 1;
    if (total <= 1) return;
    const target = editPageForElement(el);
    if (!target || target === previewEditPage.value) return;
    if (getLayoutActive() && previewFrame.value?.contentDocument) setPreviewEditPage(target, { keepSelection: true });
    else previewEditPage.value = target;
  }

  const samplePdfBusy = ref(false);
  const samplePdfUrl = ref("");
  const isPdfSample = computed(() => Boolean(draft.value && current.value?.renderer === "pdf"));

  async function printPdfSample() {
    if (!draft.value || !current.value || samplePdfBusy.value) return;
    samplePdfBusy.value = true;
    try {
      const combo = current.value;
      const blob = await printTemplatesApi.sample(combo.doc_type, combo.paper, combo.renderer, draft.value);
      if (samplePdfUrl.value) URL.revokeObjectURL(samplePdfUrl.value);
      samplePdfUrl.value = URL.createObjectURL(blob);
      window.open(samplePdfUrl.value, "_blank");
    } catch (err) {
      showToast(err?.message || localize("No se pudo generar la muestra"), "error");
    } finally {
      samplePdfBusy.value = false;
    }
  }

  async function printSample() {
    // 试打样张：只用预览里的样例数据走真实输出通道，不落账、不占单据号。
    // 热敏纸必须走本地代理的 ESC/POS 实打：浏览器打印交给 RAW 队列后会被
    // Generic / Text Only 一类驱动重排，出现「一字符一行 + CJK 乱码」。
    if (!previewHtml.value) return;
    if (current.value && family.value === "thermal" && draft.value) {
      try {
        await printReceipt({
          ...PREVIEW_SAMPLE_RECEIPT,
          lang: "es",
          paper: current.value.paper,
          template: draft.value,
        });
        showToast(localize("Ticket de prueba enviado"), "success");
      } catch (err) {
        showToast(
          err?.message ||
            localize("No se pudo imprimir en la impresora térmica. Revise el agente de impresión."),
          "error",
        );
      }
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
    doc.write(previewHtml.value);
    doc.close();
    const previousFocus = document.activeElement;
    setTimeout(() => {
      try {
        frame.contentWindow.focus();
        frame.contentWindow.print();
      } finally {
        if (previousFocus && typeof previousFocus.focus === "function" && document.contains(previousFocus)) {
          previousFocus.focus({ preventScroll: true });
        } else if (typeof window.focus === "function") {
          window.focus();
        }
        setTimeout(() => frame.remove(), 1500);
      }
    }, 250);
  }

  if (getCurrentInstance()) {
    onBeforeUnmount(() => {
      cleanupPreviewScroll();
      if (samplePdfUrl.value) {
        URL.revokeObjectURL(samplePdfUrl.value);
        samplePdfUrl.value = "";
      }
    });
  }

  return {
    bindPreviewScroll,
    capturePreviewScroll,
    clampPreviewEditPage,
    cleanupPreviewScroll,
    comboMenuOpen,
    currentPreviewContext,
    editPageForElement,
    ensurePreviewPageForElement,
    frozenPreviewHtml,
    invalidatePreview,
    isCalibrationActive,
    isCalibrationTarget,
    isPdfSample,
    previewFrame,
    previewHtml,
    previewScrollMemory,
    previewScroller,
    printPdfSample,
    printSample,
    samplePdfBusy,
    samplePdfUrl,
    setPreviewEditPage,
    stepPreviewEditPage,
  };
}
