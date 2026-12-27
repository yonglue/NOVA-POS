import { describe, expect, it, vi } from "vitest";
import { computed, ref } from "vue";
import { useFreeLayout } from "./useFreeLayout";

function makeFreeLayoutHarness(initialDraft = null) {
  const draft = ref(
    initialDraft || {
      blocks: [{ type: "header", options: { page_margin_mm: 16 } }],
      positions: { header: { x_mm: 10, y_mm: 10, w_mm: 120, h_mm: 20 } },
      orientation: "portrait",
    },
  );
  const layoutMode = ref(true);
  const layoutAutoCaptured = ref(false);
  const layoutBaseline = ref({});
  const layoutCapturedPositions = ref("");
  const layoutEntryDraft = ref("");
  const layoutEntryPositions = ref(null);
  const layoutOverlap = ref(0);
  const previewEditPage = ref(1);
  const savedSnapshot = ref("");
  const selectedLayoutBlock = ref("header");
  const ctx = {
    A4_LAYOUT_BLOCKS: ["header", "items"],
    LABEL_LAYOUT_BLOCKS: [],
    LAYOUT_STYLE_DEFAULTS: {
      font_scale: 100,
      align: "auto",
      padding_mm: 0,
      border: false,
      border_width_mm: 0.3,
      border_color: "#94a3b8",
      background_color: "",
    },
    LAYOUT_STYLE_KEYS: ["font_scale", "align", "padding_mm", "border", "border_width_mm", "border_color", "background_color"],
    a4ContentSize: computed(() => ({ w: 178, h: 246 })),
    clearElementSelection: vi.fn(),
    draft,
    editorOpen: ref(true),
    invalidatePreview: vi.fn(),
    isLabelLayoutTarget: ref(false),
    isLayoutActive: computed(() => layoutMode.value),
    layoutAutoCaptured,
    layoutBaseline,
    layoutCapturedPositions,
    layoutEntryDraft,
    layoutEntryPositions,
    layoutMode,
    layoutOverlap,
    onPreviewLoad: vi.fn(),
    previewEditPage,
    resetHistory: vi.fn(),
    savedSnapshot,
    selectedLayoutBlock,
    stopHistoryTimer: vi.fn(),
  };
  const layout = useFreeLayout(ctx);
  return {
    ctx,
    layout,
    draft,
    layoutMode,
    layoutAutoCaptured,
    layoutBaseline,
    layoutCapturedPositions,
    layoutEntryDraft,
    layoutEntryPositions,
    savedSnapshot,
    selectedLayoutBlock,
  };
}

describe("useFreeLayout", () => {
  it("clamps geometry and styles based on injected a4 content size", () => {
    const { ctx, layout, draft, selectedLayoutBlock } = makeFreeLayoutHarness();
    selectedLayoutBlock.value = "header";

    layout.setLayoutGeometry("w_mm", 999);
    expect(draft.value.positions.header.w_mm).toBe(168);

    layout.setLayoutGeometry("x_mm", -5);
    expect(draft.value.positions.header.x_mm).toBe(0);

    layout.setLayoutStyle("align", "right");
    layout.setLayoutStyle("border", true);
    expect(draft.value.positions.header.align).toBe("right");
    expect(draft.value.positions.header.border).toBe(true);
    expect(ctx.invalidatePreview).toHaveBeenCalled();
  });

  it("reverts auto-captured positions when leaving layout mode unchanged", () => {
    const initial = { blocks: [{ type: "header", options: {} }], orientation: "portrait" };
    const entryDraft = JSON.stringify(initial);
    const h = makeFreeLayoutHarness(JSON.parse(entryDraft));
    h.draft.value.positions = { header: { x_mm: 0, y_mm: 0, w_mm: 160, h_mm: 20 } };
    h.layoutBaseline.value = { header: { x_mm: 0, y_mm: 0, w_mm: 160, h_mm: 20 } };
    h.layoutAutoCaptured.value = true;
    h.layoutCapturedPositions.value = JSON.stringify(h.draft.value.positions);
    h.layoutEntryDraft.value = entryDraft;
    h.layoutEntryPositions.value = null;
    h.savedSnapshot.value = entryDraft;

    h.layout.toggleLayout();

    expect(h.draft.value).toEqual(initial);
    expect(h.draft.value.positions).toBeUndefined();
    expect(h.layoutMode.value).toBe(false);
    expect(h.ctx.clearElementSelection).toHaveBeenCalled();
    expect(h.ctx.resetHistory).toHaveBeenCalledWith(h.draft.value);
    expect(h.ctx.stopHistoryTimer).toHaveBeenCalled();
  });
});