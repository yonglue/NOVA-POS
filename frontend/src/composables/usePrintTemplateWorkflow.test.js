import { beforeEach, describe, expect, it, vi } from "vitest";
import { computed, ref } from "vue";

const api = vi.hoisted(() => ({
  list: vi.fn(),
  get: vi.fn(),
  presets: vi.fn(),
  versions: vi.fn(),
  save: vi.fn(),
  deleteDraft: vi.fn(),
  reset: vi.fn(),
  activate: vi.fn(),
}));
vi.mock("../api/printTemplates", () => ({ printTemplatesApi: api }));
vi.mock("./useI18n", () => ({ localize: (text) => text }));
vi.mock("./usePrintTemplate", () => ({ refreshPrintTemplate: vi.fn(() => Promise.resolve()) }));

import { usePrintTemplateWorkflow } from "./usePrintTemplateWorkflow";

function makeHarness() {
  const draft = ref(null);
  const current = ref(null);
  const combos = ref([]);
  const versions = ref([]);
  const presets = ref([]);
  const dirtyFlag = ref(false);
  const discardTargetCombo = ref(null);
  const discardDialogVisible = ref(false);
  const savedSnapshot = ref("");
  const nameInput = ref("");
  const noteInput = ref("");
  const ctx = {
    activating: ref(0),
    autoFitAttempted: ref(false),
    blockMenuType: ref(""),
    calibrationMode: ref(false),
    clearElementSelection: vi.fn(),
    clearLayoutEntryState: vi.fn(),
    combos,
    comboKey: (c) => `${c.doc_type}|${c.paper}|${c.renderer}`,
    comboMenuOpen: ref(false),
    copyLayoutMenuOpen: ref(false),
    copyLayoutTargets: computed(() => ["quotation"]),
    copyingLayout: ref(false),
    current,
    deleteDraftDialogVisible: ref(false),
    deleteDraftTargetVersion: ref(null),
    deletingDraft: ref(false),
    deletingDraftVersion: ref(0),
    diffOpen: ref(false),
    diffRows: ref([]),
    discardDialogVisible,
    discardTargetCombo,
    docTypeLabel: (type) => type,
    draft,
    draftVersions: computed(() => versions.value.filter((ver) => ver?.status === "draft")),
    dirty: computed(() => dirtyFlag.value),
    ensureBodyColumns: vi.fn(),
    fitMode: ref(null),
    invalidatePreview: vi.fn(),
    isSelected: (c) => Boolean(current.value) && ctx.comboKey(current.value) === ctx.comboKey(c),
    layoutBaseline: ref({}),
    layoutMode: ref(false),
    loadingDetail: ref(false),
    loadingList: ref(false),
    meta: ref({ template_settings: { defaults: { copies: 1 } }, label_layout: { defaults: {} } }),
    moreMenuOpen: ref(false),
    nameInput,
    noteInput,
    openBasic: ref(false),
    openBlocks: ref({}),
    openPresets: ref(false),
    openVersions: ref(false),
    orientationDefault: computed(() => "portrait"),
    orientationSupported: computed(() => true),
    presets,
    previewEditPage: ref(1),
    previewPageCount: ref(1),
    resetHistory: vi.fn(),
    resetting: ref(false),
    revertUnchangedLayoutOnExit: vi.fn(),
    savedSnapshot,
    saving: ref(false),
    selectedLayoutBlock: ref(""),
    showToast: vi.fn(),
    spaceHeld: ref(false),
    versions,
    zoomMenuOpen: ref(false),
  };
  const workflow = usePrintTemplateWorkflow(ctx);
  return { ctx, workflow, draft, current, combos, versions, presets, discardTargetCombo, discardDialogVisible, dirtyFlag };
}

const combo = { doc_type: "sales_order", paper: "a4", renderer: "pdf", source: "default" };
const detail = {
  name: "Pedido",
  note: "nota",
  body: { blocks: [{ type: "header", enabled: true }], orientation: "portrait" },
  source: "custom",
  version: 3,
};

beforeEach(() => {
  vi.clearAllMocks();
  api.list.mockResolvedValue({ items: [combo] });
  api.presets.mockResolvedValue({ items: [{ id: "classic", label: "Clásico", body: {} }] });
  api.versions.mockResolvedValue({ items: [{ version: 3, status: "draft" }] });
  api.get.mockResolvedValue(detail);
  api.save.mockResolvedValue({ version: 7 });
  api.deleteDraft.mockResolvedValue({ deleted_versions: [3] });
  api.reset.mockResolvedValue({});
  api.activate.mockResolvedValue({});
});

describe("usePrintTemplateWorkflow", () => {
  it("loads the list and selects a combo with detail, presets, and versions", async () => {
    const { workflow, draft, current, versions, presets } = makeHarness();
    await workflow.loadList();
    expect(api.list).toHaveBeenCalledOnce();

    await workflow.selectCombo(combo);
    expect(api.get).toHaveBeenCalledWith("sales_order", "a4", "pdf");
    expect(presets.value).toHaveLength(1);
    expect(draft.value.blocks).toEqual([{ type: "header", enabled: true }]);
    expect(draft.value.orientation).toBe("portrait");
    expect(current.value.version).toBe(3);
    expect(current.value.source).toBe("custom");
    expect(versions.value).toHaveLength(1);
  });

  it("saves a draft and reloads the preferred version without losing the draft content", async () => {
    const { workflow, current, draft, ctx } = makeHarness();
    await workflow.loadList();
    await workflow.selectCombo(combo);
    draft.value.blocks.push({ type: "totals", enabled: true });

    await workflow.save(false);
    expect(api.save).toHaveBeenCalledWith(
      "sales_order",
      "a4",
      "pdf",
      expect.objectContaining({
        activate: false,
        name: "Pedido",
        note: "nota",
        body: expect.objectContaining({
          blocks: [
            { type: "header", enabled: true },
            { type: "totals", enabled: true },
          ],
        }),
      }),
    );
    expect(api.get).toHaveBeenLastCalledWith("sales_order", "a4", "pdf", 7);
    expect(current.value.version).toBe(7);
    expect(ctx.showToast).toHaveBeenCalled();
  });

  it("guards switching combos when there are unsaved changes and confirms discard", async () => {
    const { workflow, dirtyFlag, discardTargetCombo, discardDialogVisible, current } = makeHarness();
    await workflow.loadList();
    await workflow.selectCombo(combo);
    current.value = { ...current.value, doc_type: "sales_order" };
    const nextCombo = { ...combo, doc_type: "quotation" };
    dirtyFlag.value = true;
    workflow.switchCombo(nextCombo);
    expect(discardDialogVisible.value).toBe(true);
    expect(discardTargetCombo.value).toEqual(nextCombo);
    expect(api.get).toHaveBeenCalledTimes(1);

    workflow.confirmDiscardCombo();
    await vi.waitFor(() => expect(api.get).toHaveBeenCalledWith("quotation", "a4", "pdf"));
    expect(discardDialogVisible.value).toBe(false);
  });

  it("deletes draft versions and resets to the default template", async () => {
    const { workflow, versions, current } = makeHarness();
    await workflow.loadList();
    await workflow.selectCombo(combo);
    versions.value = [{ version: 3, status: "draft" }, { version: 2, status: "active" }];
    workflow.requestDeleteDraft(3);
    await workflow.confirmDeleteDraft();
    expect(api.deleteDraft).toHaveBeenCalledWith("sales_order", "a4", "pdf", 3);

    await workflow.resetToDefault();
    expect(api.reset).toHaveBeenCalledWith("sales_order", "a4", "pdf");
    expect(current.value).toBeTruthy();
  });
});
