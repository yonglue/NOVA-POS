import { beforeEach, describe, expect, it, vi } from "vitest";
import { ref } from "vue";

const deps = vi.hoisted(() => ({
  paginate: vi.fn(() => 2),
  measure: vi.fn(() => ({ count: 1, overflowBlockTypes: ["items"] })),
  onPreviewLoad: vi.fn(),
  cleanupPreview: vi.fn(),
}));
const createPreviewIframeBridge = vi.hoisted(() => vi.fn(() => ({
  onPreviewLoad: deps.onPreviewLoad,
  cleanupPreview: deps.cleanupPreview,
})));

vi.mock("../utils/print/previewDom", () => ({
  paginateA4Preview: deps.paginate,
  measurePreviewOverflow: deps.measure,
}));
vi.mock("./useI18n", () => ({ localize: (text) => text }));
vi.mock("./usePreviewIframeBridge", () => ({ createPreviewIframeBridge }));

import { usePrintTemplatePreviewBridge } from "./usePrintTemplatePreviewBridge";

function makeHarness(overrides = {}) {
  const draft = ref({
    elements: [{ id: "el_1" }],
    blocks: [
      { type: "header" },
      { type: "items" },
      { type: "totals" },
    ],
  });
  const previewOverflow = ref(0);
  const previewOverflowBlockTypes = ref([]);
  const layoutPositions = vi.fn(() => ({
    header: { x_mm: 1, y_mm: 2, w_mm: 3, h_mm: 4 },
    items: { x_mm: 1, y_mm: 2, w_mm: 0, h_mm: 4 },
  }));
  const ctx = {
    A4_LAYOUT_BLOCKS: ["header", "items", "totals"],
    draft,
    focusBlock: vi.fn(),
    layoutPositions,
    previewOverflow,
    previewOverflowBlockTypes,
    previewFrame: ref(null),
    ...overrides,
  };
  const bridge = usePrintTemplatePreviewBridge(ctx);
  return { ctx, bridge, draft, previewOverflow, previewOverflowBlockTypes, layoutPositions };
}

beforeEach(() => {
  vi.clearAllMocks();
  deps.paginate.mockReturnValue(2);
  deps.measure.mockReturnValue({ count: 1, overflowBlockTypes: ["items"] });
  createPreviewIframeBridge.mockReturnValue({
    onPreviewLoad: deps.onPreviewLoad,
    cleanupPreview: deps.cleanupPreview,
  });
});

describe("usePrintTemplatePreviewBridge", () => {
  it("reorders blocks and reports whether A4 layout boxes are complete", () => {
    const h = makeHarness();
    expect(h.bridge.a4BoxesComplete([{ getAttribute: () => "header" }])).toBe(true);
    expect(h.bridge.a4BoxesComplete([
      { getAttribute: () => "header" },
      { getAttribute: () => "items" },
    ])).toBe(false);

    h.bridge.reorderByType("header", "totals", false);
    expect(h.draft.value.blocks.map((b) => b.type)).toEqual(["items", "header", "totals"]);
    h.bridge.reorderByType("header", "items", true);
    expect(h.draft.value.blocks.map((b) => b.type)).toEqual(["items", "header", "totals"]);
  });

  it("delegates pagination, overflow measurement, and preview load to the bridge", () => {
    const h = makeHarness();
    const doc = { fake: "doc" };
    expect(h.bridge.paginateA4Preview(doc)).toBe(2);
    expect(deps.paginate).toHaveBeenCalledWith(doc, [{ id: "el_1" }]);

    h.bridge.refreshPreviewOverflow(doc);
    expect(deps.measure).toHaveBeenCalledWith(doc, "Excede el bloque");
    expect(h.previewOverflow.value).toBe(1);
    expect(h.previewOverflowBlockTypes.value).toEqual(["items"]);

    h.bridge.onPreviewLoad();
    expect(deps.onPreviewLoad).toHaveBeenCalledTimes(1);

    const passed = createPreviewIframeBridge.mock.calls[0][0];
    expect(passed.focusBlock).toBe(h.ctx.focusBlock);
    expect(passed.reorderByType).toBe(h.bridge.reorderByType);
    expect(passed.paginateA4Preview).toBe(h.bridge.paginateA4Preview);
  });
});
