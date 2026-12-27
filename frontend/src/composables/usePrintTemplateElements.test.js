import { describe, expect, it, vi } from "vitest";
import { computed, nextTick, ref } from "vue";

vi.mock("./useI18n", () => ({ localize: (text) => text }));

import { usePrintTemplateElements } from "./usePrintTemplateElements";

function makeHarness(elements = []) {
  const draft = ref({ blocks: [{ type: "header", enabled: true }], elements });
  const current = ref({ doc_type: "sales_order", paper: "a4", renderer: "pdf" });
  const meta = ref({ elements: { limit: 10, defaults: {} } });
  const selectedLayoutBlock = ref("");
  const selectedElementId = ref("");
  const selectedElementIds = ref([]);
  const previewEditPage = ref(1);
  const previewPageCount = ref(1);
  const previewOverflowBlockTypes = ref([]);
  const domNudge = vi.fn();
  const selectionSync = vi.fn();
  const ctx = {
    A4_LAYOUT_BLOCKS: ["header", "parties", "items", "totals", "payments", "notes", "signatures"],
    A4_POSITION_DOCS: ["sales_order", "quotation", "purchase_order"],
    PDF_FREE_LAYOUT_PAPERS: ["a4", "a5", "letter"],
    a4ContentSize: computed(() => ({ w: 178, h: 247 })),
    activateElementLayout: vi.fn(),
    blockLabel: vi.fn((type) => type),
    current,
    draft,
    editPageForElement: vi.fn(() => 1),
    editorOpen: ref(true),
    ensurePreviewPageForElement: vi.fn(),
    family: computed(() => "pdf"),
    focusBlock: vi.fn(),
    frozenPreviewHtml: ref(null),
    importReview: ref(null),
    invalidatePreview: vi.fn(),
    isA4LayoutTarget: computed(() => true),
    isLabelLayoutTarget: computed(() => false),
    isLayoutActive: computed(() => true),
    meta,
    preflightOpen: ref(false),
    previewEditPage,
    previewHtml: computed(() => "<html></html>"),
    previewOverflowBlockTypes,
    previewPageCount,
    roundLayoutHalf: vi.fn((value) => Math.round(value * 2) / 2),
    selectedElementId,
    selectedElementIds,
    selectedLayoutBlock,
    setPreviewEditPage: vi.fn(),
    shortcutsOpen: ref(false),
    showToast: vi.fn(),
  };
  const elementsApi = usePrintTemplateElements(ctx);
  elementsApi.setApplyElementNudgeDom(domNudge);
  elementsApi.setSyncLayoutSelection(selectionSync);
  return {
    ctx,
    api: elementsApi,
    draft,
    selectedLayoutBlock,
    selectedElementId,
    selectedElementIds,
    domNudge,
    selectionSync,
  };
}

describe("usePrintTemplateElements", () => {
  it("adds elements, selects them, and keeps selection in sync with the preview", async () => {
    const { api, draft, ctx, selectedElementId, selectedElementIds, selectionSync } = makeHarness([]);
    api.addElement("text");
    expect(draft.value.elements).toHaveLength(1);
    const id = draft.value.elements[0].id;
    expect(selectedElementId.value).toBe(id);
    expect(selectedElementIds.value).toEqual([id]);
    expect(ctx.activateElementLayout).toHaveBeenCalled();
    expect(ctx.invalidatePreview).toHaveBeenCalled();
    await nextTick();
    expect(selectionSync).toHaveBeenCalledWith([id]);

    expect(api.duplicateElement(id)).toBeUndefined();
    expect(draft.value.elements).toHaveLength(2);
    expect(selectedElementId.value).not.toBe(id);

    api.selectLayoutBlock("header");
    expect(api.selectedElements.value).toEqual([]);
    await nextTick();
    expect(selectionSync).toHaveBeenLastCalledWith([]);
  });

  it("clamps geometry edits and reports out-of-page preflight issues", () => {
    const element = { id: "el1", type: "text", enabled: true, x_mm: 10, y_mm: 10, w_mm: 20, h_mm: 5 };
    const { api, ctx } = makeHarness([element]);
    api.updateElementGeometry("el1", "x_mm", 500);
    expect(element.x_mm).toBe(177);
    expect(element.w_mm).toBe(1);
    element.x_mm = 10;
    api.updateElementGeometry("el1", "w_mm", 500);
    expect(element.w_mm).toBe(168);
    expect(ctx.invalidatePreview).toHaveBeenCalled();

    element.x_mm = 175;
    element.w_mm = 20;
    expect(api.preflightIssues.value.some((issue) => issue.id === "element-page:el1")).toBe(true);

    element.w_mm = 10;
    api.toggleElementLock("el1");
    expect(element.locked).toBe(true);
    api.removeElement("el1");
    expect(ctx.showToast).toHaveBeenCalled();
  });

  it("nudges selected elements with DOM updates and schedules a preview refresh", () => {
    vi.useFakeTimers();
    try {
      const element = { id: "el1", type: "text", enabled: true, x_mm: 10, y_mm: 10, w_mm: 20, h_mm: 5 };
      const { api, ctx, domNudge } = makeHarness([element]);
      api.setElementSelection(["el1"], "el1");
      expect(api.nudgeSelectedElements(5, -3)).toBe(true);
      expect(element.x_mm).toBe(15);
      expect(element.y_mm).toBe(7);
      expect(domNudge).toHaveBeenCalledWith([{ el: element, x: 15, y: 7, w: 20, h: 5 }]);
      expect(ctx.invalidatePreview).not.toHaveBeenCalled();
      vi.advanceTimersByTime(260);
      expect(ctx.invalidatePreview).toHaveBeenCalled();
      api.flushElementNudgeTimer();
    } finally {
      vi.useRealTimers();
    }
  });
});
