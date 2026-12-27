import { beforeEach, describe, expect, it, vi } from "vitest";
import { ref } from "vue";

const deps = vi.hoisted(() => ({
  applyPresetToDraft: vi.fn(),
  buildPreviewSwitcher: vi.fn(() => ({ items: [] })),
  getPdfPaper: vi.fn(() => "a4"),
  getThermalPaper: vi.fn(() => "thermal80"),
  presetMatchesDraft: vi.fn(() => false),
  previewPaperShort: vi.fn((paper) => ({ a4: "A4", thermal80: "80 mm", letter: "Carta" })[paper] || paper),
  printComboKey: vi.fn((c) => `${c?.doc_type}|${c?.paper}|${c?.renderer}`),
  setPdfPaper: vi.fn((v) => v),
  setThermalPaper: vi.fn((v) => v),
}));
vi.mock("./useI18n", () => ({ localize: (text) => text }));
vi.mock("../utils/print/previewSwitcher", () => ({
  buildPreviewSwitcher: deps.buildPreviewSwitcher,
  previewPaperShort: deps.previewPaperShort,
  printComboKey: deps.printComboKey,
}));
vi.mock("../utils/print/templatePresets", () => ({
  applyPresetToDraft: deps.applyPresetToDraft,
  presetMatchesDraft: deps.presetMatchesDraft,
}));
vi.mock("../utils/print/thermalPaper", () => ({
  getThermalPaper: deps.getThermalPaper,
  setThermalPaper: deps.setThermalPaper,
}));
vi.mock("../utils/print/pdfPaper", () => ({
  getPdfPaper: deps.getPdfPaper,
  setPdfPaper: deps.setPdfPaper,
}));

import { usePrintTemplateOptions } from "./usePrintTemplateOptions";

function makeHarness(overrides = {}) {
  const meta = ref({
    doc_types: { sales_order: { label: "Pedido" } },
    doc_families: { sales_order: "pdf", sales_receipt: "thermal" },
    papers: { a4: { family: "pdf" }, thermal80: { family: "thermal" } },
    block_defs: { pdf: { header: { label: "Encabezado" } } },
    label_layout: { options: [{ id: "compact" }] },
    orientation: {
      choices: [{ key: "portrait", label: "Vertical" }],
      supported_families: ["pdf"],
      defaults: { sales_order: "portrait" },
    },
    template_settings: { options: [{ key: "copies" }] },
    table_columns: { sales_order: [{ key: "name" }] },
  });
  const combos = ref([
    { doc_type: "sales_order", doc_label: "Pedido", paper: "a4", renderer: "pdf", source: "default" },
    { doc_type: "sales_order", doc_label: "Pedido", paper: "letter", renderer: "pdf", source: "custom", has_draft: true },
    { doc_type: "sales_order", doc_label: "Pedido", paper: "letter", renderer: "pdf", source: "default" },
  ]);
  const current = ref({ doc_type: "sales_order", paper: "a4", renderer: "pdf" });
  const draft = ref({
    orientation: "portrait",
    blocks: [{ type: "header", options: { page_margin_mm: 10 } }],
    paper_size: { width_mm: 40, height_mm: 60 },
  });
  const versions = ref([{ version: 1, status: "active" }, { version: 2, status: "draft" }]);
  const saving = ref(false);
  const cb = {
    commitPendingHistory: vi.fn(),
    invalidatePreview: vi.fn(),
    resetLayoutAfterStructureChange: vi.fn(),
    resetLayoutBeforePreset: vi.fn(),
    resetOpenBlocks: vi.fn(),
    showToast: vi.fn(),
    syncHistoryFlags: vi.fn(),
  };
  const options = usePrintTemplateOptions({
    combos,
    commitPendingHistory: cb.commitPendingHistory,
    current,
    draft,
    getSaving: () => saving.value,
    invalidatePreview: cb.invalidatePreview,
    meta,
    resetLayoutAfterStructureChange: cb.resetLayoutAfterStructureChange,
    resetLayoutBeforePreset: cb.resetLayoutBeforePreset,
    resetOpenBlocks: cb.resetOpenBlocks,
    showToast: cb.showToast,
    syncHistoryFlags: cb.syncHistoryFlags,
    versions,
    ...overrides,
  });
  return { options, meta, combos, current, draft, versions, saving, cb };
}

beforeEach(() => {
  vi.clearAllMocks();
  deps.getThermalPaper.mockReturnValue("thermal80");
  deps.getPdfPaper.mockReturnValue("a4");
  deps.setThermalPaper.mockImplementation((v) => v);
  deps.setPdfPaper.mockImplementation((v) => v);
  deps.applyPresetToDraft.mockImplementation((draft, body) => ({ ...draft, ...body }));
  deps.presetMatchesDraft.mockReturnValue(false);
});

describe("usePrintTemplateOptions", () => {
  it("derives family, options, labels, groups, and A4 content size", () => {
    const h = makeHarness();
    expect(h.options.family.value).toBe("pdf");
    expect(h.options.blockDefs.value).toEqual({ header: { label: "Encabezado" } });
    expect(h.options.labelLayoutOptions.value).toEqual([{ id: "compact" }]);
    expect(h.options.orientationSupported.value).toBe(true);
    expect(h.options.a4ContentSize.value).toEqual({ w: 190, h: 253 });
    expect(h.options.orientationDefault.value).toBe("portrait");
    expect(h.options.labelOrientation.value).toBe("portrait");
    expect(h.options.docTypeLabel("sales_order")).toBe("Pedido");
    expect(h.options.docTypeLabel("unknown")).toBe("unknown");
    expect(h.options.layoutChoiceName("solid")).toBe("Línea continua");
    expect(h.options.layoutChoiceName("other")).toBe("other");
    expect(h.options.columnDragKey.value).toBe("");
    expect(h.options.thermalPaperOptions).toHaveLength(2);
    expect(h.options.pdfPaperOptions).toHaveLength(3);

    expect(h.options.comboGroups.value).toHaveLength(1);
    expect(h.options.comboGroups.value[0].summary).toBe("A4 · Carta");
    expect(h.options.previewSwitcher.value).toEqual({ items: [] });
    expect(h.options.draftVersions.value).toHaveLength(1);
    expect(h.options.comboKey(h.current.value)).toBe("sales_order|a4|pdf");
    expect(h.options.isSelected(h.combos.value[0])).toBe(true);
    expect(h.options.isSelected(h.combos.value[1])).toBe(false);
  });

  it("updates template orientation and resets layout state only when changed", () => {
    const h = makeHarness();
    h.options.setTemplateOrientation("landscape");
    expect(h.draft.value.orientation).toBe("landscape");
    expect(h.cb.invalidatePreview).toHaveBeenCalledTimes(1);
    expect(h.cb.resetLayoutAfterStructureChange).toHaveBeenCalledTimes(1);
    expect(h.options.a4ContentSize.value).toEqual({ w: 277, h: 166 });

    h.options.setTemplateOrientation("landscape");
    h.options.setTemplateOrientation("bad");
    expect(h.cb.invalidatePreview).toHaveBeenCalledTimes(1);
  });

  it("swaps label paper dimensions and clamps them within limits", () => {
    const h = makeHarness();
    h.options.setLabelOrientation("landscape");
    expect(h.draft.value.paper_size).toEqual({ width_mm: 60, height_mm: 40 });
    expect(h.options.labelOrientation.value).toBe("landscape");
    h.options.setLabelOrientation("portrait");
    expect(h.draft.value.paper_size).toEqual({ width_mm: 40, height_mm: 60 });
    expect(h.cb.resetLayoutAfterStructureChange).toHaveBeenCalledTimes(2);
  });

  it("applies a preset through history and clears layout/open blocks", () => {
    const h = makeHarness();
    h.options.presets.value = [{ id: "classic", label: "Clásico", body: { blocks: [{ type: "header" }] } }];
    const draftBefore = h.draft.value;
    h.options.applyPreset(h.options.presets.value[0]);
    expect(deps.applyPresetToDraft).toHaveBeenCalledWith(draftBefore, { blocks: [{ type: "header" }] }, "pdf");
    expect(h.cb.commitPendingHistory).toHaveBeenCalledTimes(2);
    expect(h.cb.invalidatePreview).toHaveBeenCalledTimes(1);
    expect(h.cb.resetLayoutBeforePreset).toHaveBeenCalledTimes(1);
    expect(h.cb.syncHistoryFlags).toHaveBeenCalledTimes(1);
    expect(h.cb.resetOpenBlocks).toHaveBeenCalledTimes(1);
    expect(h.cb.showToast).toHaveBeenCalledWith("Diseño aplicado: Clásico", "success");
    expect(h.draft.value.blocks).toEqual([{ type: "header" }]);

    deps.presetMatchesDraft.mockReturnValue(true);
    h.options.applyPreset(h.options.presets.value[0]);
    expect(deps.applyPresetToDraft).toHaveBeenCalledTimes(1);
  });

  it("persists paper choices and shows a toast", () => {
    const h = makeHarness();
    h.options.chooseThermalPaper("thermal58");
    expect(deps.setThermalPaper).toHaveBeenCalledWith("thermal58");
    expect(h.options.thermalPaper.value).toBe("thermal58");
    expect(h.cb.showToast).toHaveBeenCalledWith("Papel térmico actualizado", "success");

    h.options.choosePdfPaper("letter");
    expect(deps.setPdfPaper).toHaveBeenCalledWith("letter");
    expect(h.options.pdfPaper.value).toBe("letter");
    expect(h.cb.showToast).toHaveBeenCalledWith("Papel PDF actualizado", "success");
  });
});
