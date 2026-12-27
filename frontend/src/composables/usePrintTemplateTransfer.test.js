import { describe, expect, it, vi } from "vitest";
import { computed, ref } from "vue";

const api = vi.hoisted(() => ({
  previewPackage: vi.fn(),
  importPackage: vi.fn(),
}));
vi.mock("../api/printTemplates", () => ({ printTemplatesApi: api }));
vi.mock("./useI18n", () => ({
  localize: (text) => text,
  localizeTemplate: (text) => text,
}));
vi.mock("./usePrintTemplate", () => ({ clearPrintTemplateCache: vi.fn() }));

import { usePrintTemplateTransfer } from "./usePrintTemplateTransfer";

function makeHarness(overrides = {}) {
  const draft = ref({ blocks: [{ type: "header", enabled: true }] });
  const importReview = ref(null);
  const pendingPackage = ref(null);
  const nameInput = ref("");
  const noteInput = ref("");
  const previewEditPage = ref(2);
  const selectedLayoutBlock = ref("header");
  const current = ref({ doc_type: "sales_order", paper: "a4", renderer: "pdf", name: "Pedido" });
  const ctx = {
    ELEMENT_SNIPPET_LIMIT: 20,
    blockDefs: computed(() => ({ header: { label: "Encabezado" }, items: { label: "Detalle" } })),
    clearElementSelection: vi.fn(),
    comboKey: (c) => `${c?.doc_type}|${c?.paper}|${c?.renderer}`,
    combos: ref([]),
    commitPendingHistory: vi.fn(),
    current,
    diffOpen: ref(false),
    diffRows: ref([]),
    diffVersion: ref(0),
    docTypeLabel: (type) => `DOC:${type}`,
    draft,
    elementLimit: computed(() => 10),
    elementSnippets: ref([]),
    elementsAvailable: computed(() => false),
    ensureBodyColumns: vi.fn(),
    exportingPackage: ref(false),
    family: computed(() => "pdf"),
    importInput: ref(null),
    importElementContext: vi.fn(() => ({})),
    importReview,
    importReviewBusy: ref(false),
    invalidatePreview: vi.fn(),
    labelLayoutOptions: computed(() => []),
    loadList: vi.fn(async () => {}),
    meta: ref({
      papers: { a4: { label: "Papel A4" } },
      template_settings: { defaults: { copies: 1, hide_empty_blocks: false } },
      label_layout: { defaults: {} },
    }),
    nameInput,
    noteInput,
    orientationDefault: computed(() => "portrait"),
    orientationSupported: computed(() => true),
    pendingPackage,
    persistElementSnippets: vi.fn(),
    previewEditPage,
    previewingPackage: ref(false),
    selectedLayoutBlock,
    selectCombo: vi.fn(async () => {}),
    showToast: vi.fn(),
    templateSettingsOptions: computed(() => []),
    ...overrides,
  };
  const transfer = usePrintTemplateTransfer(ctx);
  return { ctx, transfer, draft, importReview, pendingPackage, nameInput, noteInput, previewEditPage, selectedLayoutBlock };
}

describe("usePrintTemplateTransfer", () => {
  it("imports a template JSON through review and applies it to the draft", async () => {
    const harness = makeHarness();
    const payload = {
      format: "nova-pos-print-template",
      name: "Nuevo",
      note: "Nota",
      blocks: [{ type: "header", enabled: true }, { type: "items", enabled: true }],
    };
    const event = {
      target: {
        files: [{ name: "plantilla.json", text: async () => JSON.stringify(payload) }],
        value: "plantilla.json",
      },
    };
    await harness.transfer.onImportFile(event);
    expect(harness.importReview.value.kind).toBe("template");
    expect(harness.importReview.value.title).toBe("Nuevo");
    expect(event.target.value).toBe("");

    harness.transfer.confirmImportReview();
    expect(harness.draft.value.blocks.map((b) => b.type)).toEqual(["header", "items"]);
    expect(harness.nameInput.value).toBe("Nuevo");
    expect(harness.noteInput.value).toBe("Nota");
    expect(harness.previewEditPage.value).toBe(1);
    expect(harness.selectedLayoutBlock.value).toBe("");
    expect(harness.ctx.invalidatePreview).toHaveBeenCalled();
    expect(harness.importReview.value).toBeNull();
  });

  it("labels package items with doc type and paper, and confirms package import", async () => {
    const harness = makeHarness();
    expect(harness.transfer.packageItemLabel({ doc_type: "sales_order", paper: "a4", status: "active" }))
      .toBe("DOC:sales_order · Papel A4 · Publicado");
    api.previewPackage.mockResolvedValue({
      total: 1,
      create: 1,
      update: 0,
      skip: 0,
      items: [{ doc_type: "sales_order", paper: "a4", status: "active" }],
    });
    api.importPackage.mockResolvedValue({ imported: 1 });
    const event = {
      target: {
        files: [{
          name: "pack.json",
          text: async () => JSON.stringify({
            format: "nova-pos-print-template-pack",
            format_version: 1,
            items: [{ doc_type: "sales_order", paper: "a4", body: { blocks: [] } }],
          }),
        }],
        value: "pack.json",
      },
    };
    await harness.transfer.onPackageImportFile(event);
    expect(harness.importReview.value.kind).toBe("package");
    expect(harness.pendingPackage.value).toBeTruthy();
    await harness.transfer.confirmImportReview();
    expect(api.importPackage).toHaveBeenCalled();
    expect(harness.ctx.loadList).toHaveBeenCalled();
    expect(harness.ctx.selectCombo).toHaveBeenCalled();
    expect(harness.importReview.value).toBeNull();
  });
});
