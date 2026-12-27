import { afterEach, describe, expect, it, vi } from "vitest";
import { ref } from "vue";

vi.mock("./useI18n", () => ({
  localize: (text) => text,
}));

import { createPreviewIframeBridge } from "./usePreviewIframeBridge";

function createBridgeHarness() {
  document.body.innerHTML = "";
  const iframe = document.createElement("iframe");
  document.body.appendChild(iframe);
  const doc = iframe.contentDocument;
  doc.open();
  doc.write(`
    <!doctype html>
    <html>
      <head></head>
      <body>
        <div class="pdf-canvas positioned" data-content-w-mm="178" data-content-h-mm="247">
          <div class="pdf-block" data-block-type="header"></div>
          <div class="custom-el-layer">
            <div class="custom-el" data-element-id="el1"></div>
          </div>
        </div>
      </body>
    </html>
  `);
  doc.close();

  const canvas = doc.querySelector(".pdf-canvas");
  canvas.getBoundingClientRect = () => ({
    width: 178,
    height: 247,
    left: 0,
    top: 0,
    right: 178,
    bottom: 247,
    x: 0,
    y: 0,
    toJSON() {},
  });
  const elementNode = doc.querySelector('.custom-el[data-element-id="el1"]');
  const element = {
    id: "el1",
    type: "text",
    x_mm: 10,
    y_mm: 10,
    w_mm: 20,
    h_mm: 5,
    enabled: true,
  };
  const selectedElementId = ref("el1");
  const selectedElementIds = ref(["el1"]);
  const draft = ref({
    paper_size: {},
    blocks: [{ type: "header" }],
    elements: [element],
  });

  let applySyncLayoutSelection = null;
  const ctx = {
    A4_LAYOUT_BLOCKS: ["header"],
    LABEL_LAYOUT_BLOCKS: [],
    a4BoxesComplete: vi.fn(() => true),
    activateElementLayout: vi.fn(),
    setApplyElementNudgeDom: vi.fn(),
    applyPreviewZoom: vi.fn(),
    autoFitAttempted: ref(true),
    bindPreviewScroll: vi.fn(),
    captureA4LayoutPositions: vi.fn(),
    captureLabelLayoutPositions: vi.fn(),
    clampPreviewEditPage: vi.fn((page) => page),
    cleanupPreviewScroll: vi.fn(),
    clearElementSelection: vi.fn(),
    current: ref({ renderer: "html" }),
    currentCalibration: vi.fn(),
    draft,
    elementBoundsFor: vi.fn(() => ({ w: 178, h: 247 })),
    elementLabel: vi.fn((el) => el.id),
    elementList: ref([element]),
    ensureCalibrationMetaBlock: vi.fn(),
    fitPreviewToWidth: vi.fn(),
    focusBlock: vi.fn(),
    formatCalibration: vi.fn((value) => String(value)),
    frozenPreviewHtml: ref(""),
    invalidatePreview: vi.fn(),
    isA4LayoutTarget: ref(true),
    isCalibrationActive: ref(false),
    isElementLocked: vi.fn(() => false),
    isLabelLayoutTarget: ref(false),
    isLayoutActive: ref(true),
    layoutBox: vi.fn(() => ({ x_mm: 0, y_mm: 0, w_mm: 178, h_mm: 20 })),
    layoutOverlap: ref(0),
    layoutPositions: vi.fn(() => ({})),
    meta: ref({}),
    onElementKeydown: vi.fn(),
    onHistoryKeydown: vi.fn(),
    onPanKeyDown: vi.fn(),
    onPanKeyUp: vi.fn(),
    onShortcutsKeydown: vi.fn(),
    paginateA4Preview: vi.fn(),
    panMode: ref(false),
    previewEditPage: ref(1),
    previewFrame: ref(iframe),
    previewHtml: ref(""),
    previewOverflow: ref(0),
    previewOverflowBlockTypes: ref([]),
    previewPageCount: ref(1),
    refreshPreviewOverflow: vi.fn(),
    reorderByType: vi.fn(),
    restoreLayoutBlock: vi.fn(),
    roundLayoutHalf: vi.fn((value) => Math.round(value * 2) / 2),
    saveA4LayoutBox: vi.fn(),
    saveLabelLayoutBox: vi.fn(),
    selectElement: vi.fn(),
    selectedElementId,
    selectedElementIds,
    selectedLayoutBlock: ref(""),
    setCalibrationOffsets: vi.fn(),
    setElementSelection: vi.fn((ids, primary) => {
      selectedElementIds.value = ids;
      selectedElementId.value = primary;
    }),
    snapCalibration: vi.fn((value) => value),
    spaceHeld: ref(false),
    stepZoom: vi.fn(),
    setSyncLayoutSelection: vi.fn((fn) => {
      applySyncLayoutSelection = fn;
    }),
    syncPanCursor: vi.fn(),
    toggleElementSelection: vi.fn(),
  };

  const bridge = createPreviewIframeBridge(ctx);
  bridge.onPreviewLoad();

  return {
    bridge,
    doc,
    win: doc.defaultView,
    element,
    elementNode,
    applySyncLayoutSelection: () => applySyncLayoutSelection,
  };
}

afterEach(() => {
  document.body.innerHTML = "";
});

describe("usePreviewIframeBridge layout selection", () => {
  it("syncs selected free-layout elements on repeated pointerdown and keeps drag working", () => {
    const { bridge, doc, win, element, elementNode, applySyncLayoutSelection } = createBridgeHarness();
    const frame = doc.querySelector('.layout-frame[data-layout-frame="el:el1"]');
    expect(frame).toBeTruthy();
    expect(typeof applySyncLayoutSelection()).toBe("function");

    // Simulate the DOM frame having lost the selected class before clicking
    // an element that is already selected in state.
    frame.classList.remove("is-selected");

    elementNode.dispatchEvent(
      new win.MouseEvent("pointerdown", {
        bubbles: true,
        cancelable: true,
        button: 0,
        clientX: 100,
        clientY: 50,
      }),
    );

    expect(frame.classList.contains("is-selected")).toBe(true);

    win.dispatchEvent(
      new win.MouseEvent("pointermove", {
        bubbles: true,
        clientX: 114,
        clientY: 63,
      }),
    );
    win.dispatchEvent(
      new win.MouseEvent("pointerup", {
        bubbles: true,
        clientX: 114,
        clientY: 63,
      }),
    );

    expect(element.x_mm).not.toBe(10);
    expect(element.y_mm).not.toBe(10);

    bridge.cleanupPreview();
  });
});