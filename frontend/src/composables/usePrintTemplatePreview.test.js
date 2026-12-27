import { afterEach, describe, expect, it, vi } from "vitest";
import { nextTick, ref } from "vue";

const deps = vi.hoisted(() => ({
  sample: vi.fn(),
  thermal: vi.fn(() => "<html>thermal</html>"),
  pdf: vi.fn(() => "<html>pdf</html>"),
  label: vi.fn(() => "<html>label</html>"),
}));
vi.mock("../api/printTemplates", () => ({ printTemplatesApi: { sample: deps.sample } }));
vi.mock("./useI18n", () => ({ localize: (text) => text }));
vi.mock("../utils/print/receipt", () => ({ renderThermalHtml: deps.thermal }));
vi.mock("../utils/print/pdfPreview", () => ({ renderPdfPreviewHtml: deps.pdf }));
vi.mock("../mobile/labelPrint", () => ({
  LABEL_PRESETS: [{ id: "classic" }, { id: "compact" }],
  buildLabelPrintDocument: deps.label,
}));

import { usePrintTemplatePreview } from "./usePrintTemplatePreview";

function makeHarness(overrides = {}) {
  const current = ref({ doc_type: "sales_order", paper: "a4", renderer: "pdf", version: 2, source: "user" });
  const draft = ref({ blocks: [{ type: "header", enabled: true }] });
  const editorOpen = ref(true);
  const family = ref("pdf");
  const calibrationMode = ref(false);
  const previewEditPage = ref(1);
  const previewPageCount = ref(3);
  const selectedLayoutBlock = ref("header");
  const clearElementSelection = vi.fn();
  const ctx = {
    calibrationMode,
    clearElementSelection,
    current,
    draft,
    editorOpen,
    family,
    getA4LayoutTarget: () => true,
    getElementList: () => [
      { id: "child", parent_id: "parent", page_scope: "last" },
      { id: "parent", page_scope: "last" },
    ],
    getLayoutActive: () => false,
    onPreviewLoad: vi.fn(),
    previewEditPage,
    previewPageCount,
    selectedLayoutBlock,
    showToast: vi.fn(),
    printReceipt: vi.fn(async () => {}),
    ...overrides,
  };
  const preview = usePrintTemplatePreview(ctx);
  return {
    ctx,
    preview,
    current,
    draft,
    editorOpen,
    family,
    calibrationMode,
    previewEditPage,
    previewPageCount,
    selectedLayoutBlock,
    clearElementSelection,
  };
}

afterEach(() => {
  vi.clearAllMocks();
  vi.unstubAllGlobals();
});

describe("usePrintTemplatePreview", () => {
  it("switches preview renderers and freezes/invalidate the html", () => {
    const h = makeHarness();
    expect(h.preview.previewHtml.value).toBe("<html>pdf</html>");
    expect(deps.pdf).toHaveBeenCalledWith("sales_order", "a4", h.draft.value);

    h.current.value.renderer = "html";
    h.family.value = "thermal";
    expect(h.preview.previewHtml.value).toBe("<html>thermal</html>");
    expect(deps.thermal).toHaveBeenCalled();

    h.family.value = "label";
    expect(h.preview.previewHtml.value).toBe("<html>label</html>");
    expect(deps.label).toHaveBeenCalled();

    h.preview.frozenPreviewHtml.value = "<html>frozen</html>";
    expect(h.preview.previewHtml.value).toBe("<html>frozen</html>");
    h.preview.invalidatePreview();
    expect(h.preview.previewHtml.value).toBe("<html>label</html>");
  });

  it("clamps edit pages, resolves element target page, and clears selection", () => {
    const h = makeHarness();
    expect(h.preview.clampPreviewEditPage(99)).toBe(3);
    expect(h.preview.clampPreviewEditPage(0)).toBe(1);
    expect(h.preview.editPageForElement({ id: "child", parent_id: "parent" })).toBe(3);
    expect(h.preview.editPageForElement({ id: "root", page_scope: "first" })).toBe(1);

    h.preview.stepPreviewEditPage(1);
    expect(h.previewEditPage.value).toBe(2);
    expect(h.clearElementSelection).toHaveBeenCalled();
    expect(h.selectedLayoutBlock.value).toBe("");
    expect(h.ctx.onPreviewLoad).not.toHaveBeenCalled();

    h.preview.ensurePreviewPageForElement({ id: "root", page_scope: "first" });
    expect(h.previewEditPage.value).toBe(1);
  });

  it("remembers scroll per preview context and binds a scroll listener", () => {
    const h = makeHarness();
    document.body.innerHTML = "";
    const iframe = document.createElement("iframe");
    document.body.appendChild(iframe);
    const doc = iframe.contentDocument;
    doc.open();
    doc.write("<!doctype html><html><body><div>preview</div></body></html>");
    doc.close();
    doc.documentElement.scrollLeft = 12;
    doc.documentElement.scrollTop = 34;
    const raf = vi.fn((cb) => cb());
    vi.stubGlobal("requestAnimationFrame", raf);

    h.preview.previewFrame.value = iframe;
    h.preview.capturePreviewScroll(doc);
    expect(h.preview.previewScrollMemory.left).toBe(12);
    expect(h.preview.previewScrollMemory.top).toBe(34);

    const addEventListener = vi.spyOn(doc.defaultView, "addEventListener");
    h.preview.bindPreviewScroll(doc);
    expect(h.preview.previewScrollMemory.context).toBe("sales_order|a4|pdf|2|user");
    expect(addEventListener).toHaveBeenCalledWith("scroll", expect.any(Function), { passive: true });
    expect(raf).toHaveBeenCalled();
    h.preview.cleanupPreviewScroll();
  });

  it("generates a PDF sample and opens it in a new window", async () => {
    const h = makeHarness();
    const blob = new Blob(["pdf"], { type: "application/pdf" });
    deps.sample.mockResolvedValue(blob);
    vi.stubGlobal("URL", Object.assign(URL, {
      createObjectURL: vi.fn(() => "blob:sample"),
      revokeObjectURL: vi.fn(),
    }));
    const open = vi.fn();
    vi.stubGlobal("window", Object.assign(window, { open }));

    await h.preview.printPdfSample();
    expect(deps.sample).toHaveBeenCalledWith("sales_order", "a4", "pdf", h.draft.value);
    expect(h.preview.samplePdfUrl.value).toBe("blob:sample");
    expect(open).toHaveBeenCalledWith("blob:sample", "_blank");
    expect(h.preview.samplePdfBusy.value).toBe(false);
  });

  it("prints thermal samples through the print agent", async () => {
    const h = makeHarness();
    h.family.value = "thermal";
    await h.preview.printSample();
    expect(h.ctx.printReceipt).toHaveBeenCalledWith(expect.objectContaining({
      order_no: "D-EJEMPLO-1",
      lang: "es",
      paper: "a4",
      template: h.draft.value,
    }));
    expect(h.ctx.showToast).toHaveBeenCalledWith("Ticket de prueba enviado", "success");
  });

  it("refreshes the preview bridge when calibration mode toggles", async () => {
    const h = makeHarness();
    h.current.value = { doc_type: "control_interno", paper: "a4", renderer: "pdf", version: 1, source: "default" };
    h.family.value = "preprint";
    h.calibrationMode.value = true;
    await nextTick();
    await nextTick();
    expect(h.ctx.onPreviewLoad).toHaveBeenCalledTimes(1);
  });
});
