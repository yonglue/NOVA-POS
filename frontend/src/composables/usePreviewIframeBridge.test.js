import { afterEach, describe, expect, it, vi } from "vitest";
import { ref } from "vue";

vi.mock("./useI18n", () => ({
  localize: (text) => text,
}));

import { createPreviewIframeBridge } from "./usePreviewIframeBridge";

function rect(width, height, left = 0, top = 0) {
  return {
    width,
    height,
    left,
    top,
    right: left + width,
    bottom: top + height,
    x: left,
    y: top,
    toJSON() {},
  };
}

function makeElement(id, x_mm, y_mm, w_mm = 20, h_mm = 5) {
  return { id, type: "text", x_mm, y_mm, w_mm, h_mm, enabled: true };
}

function makeDefaultHtml(elements) {
  const customElements = elements
    .map((el) => `<div class="custom-el" data-element-id="${el.id}"></div>`)
    .join("");
  return `
    <div class="pdf-canvas positioned" data-content-w-mm="178" data-content-h-mm="247">
      <div class="pdf-block" data-block-type="header"></div>
      <div class="custom-el-layer">${customElements}</div>
    </div>
  `;
}

function createBridgeHarness(options = {}) {
  const {
    layoutActive = true,
    calibrationActive = false,
    elements = [makeElement("el1", 10, 10)],
    blocks = [{ type: "header" }],
    selectedElementIds: initialSelectedIds = elements.map((el) => el.id),
    selectedElementId: initialSelectedId = initialSelectedIds[0] || "",
    html = makeDefaultHtml(elements),
  } = options;

  document.body.innerHTML = "";
  const iframe = document.createElement("iframe");
  document.body.appendChild(iframe);
  const doc = iframe.contentDocument;
  doc.open();
  doc.write(`<!doctype html><html><head></head><body>${html}</body></html>`);
  doc.close();

  const canvas = doc.querySelector(".pdf-canvas");
  if (canvas) canvas.getBoundingClientRect = () => rect(178, 247);

  const draft = ref({
    paper_size: {},
    blocks,
    elements,
  });
  const selectedElementId = ref(initialSelectedId);
  const selectedElementIds = ref([...initialSelectedIds]);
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
    clearElementSelection: vi.fn(() => {
      selectedElementIds.value = [];
      selectedElementId.value = "";
    }),
    current: ref({ renderer: "html" }),
    currentCalibration: vi.fn(() => 0),
    draft,
    elementBoundsFor: vi.fn(() => ({ w: 178, h: 247 })),
    elementLabel: vi.fn((el) => el.id),
    elementList: ref([...elements]),
    ensureCalibrationMetaBlock: vi.fn(() => ({})),
    fitPreviewToWidth: vi.fn(),
    focusBlock: vi.fn(),
    formatCalibration: vi.fn((value) => String(value)),
    frozenPreviewHtml: ref(""),
    invalidatePreview: vi.fn(),
    isA4LayoutTarget: ref(layoutActive),
    isCalibrationActive: ref(calibrationActive),
    isElementLocked: vi.fn(() => false),
    isLabelLayoutTarget: ref(false),
    isLayoutActive: ref(layoutActive),
    layoutBox: vi.fn((type) => ({
      x_mm: 0,
      y_mm: type === "items" ? 30 : 0,
      w_mm: 178,
      h_mm: type === "items" ? 50 : 20,
    })),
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
    setSyncLayoutSelection: vi.fn(),
    syncPanCursor: vi.fn(),
    toggleElementSelection: vi.fn(),
  };

  const bridge = createPreviewIframeBridge(ctx);
  bridge.onPreviewLoad();

  return {
    bridge,
    doc,
    win: doc.defaultView,
    ctx,
    draft,
    elements,
    elementNodes: Object.fromEntries(
      elements.map((el) => [el.id, doc.querySelector(`.custom-el[data-element-id="${el.id}"]`)]),
    ),
  };
}

afterEach(() => {
  document.body.innerHTML = "";
});

describe("usePreviewIframeBridge layout selection", () => {
  it("syncs selected free-layout elements on repeated pointerdown and keeps drag working", () => {
    const { bridge, doc, win, ctx, elements, elementNodes } = createBridgeHarness();
    const element = elements[0];
    const frame = doc.querySelector('.layout-frame[data-layout-frame="el:el1"]');
    expect(frame).toBeTruthy();
    const registered = ctx.setSyncLayoutSelection.mock.calls[0]?.[0];
    expect(typeof registered).toBe("function");

    // Simulate the DOM frame having lost the selected class before clicking
    // an element that is already selected in state.
    frame.classList.remove("is-selected");

    elementNodes.el1.dispatchEvent(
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
      new win.MouseEvent("pointermove", { bubbles: true, clientX: 114, clientY: 63 }),
    );
    win.dispatchEvent(
      new win.MouseEvent("pointerup", { bubbles: true, clientX: 114, clientY: 63 }),
    );

    expect(element.x_mm).not.toBe(10);
    expect(element.y_mm).not.toBe(10);

    bridge.cleanupPreview();
  });

  it("resizes a free element through a resize handle", () => {
    const { bridge, doc, win, ctx, elements } = createBridgeHarness();
    const element = elements[0];
    const handle = doc.querySelector('.layout-frame[data-layout-frame="el:el1"] .layout-resize-handle.se');
    expect(handle).toBeTruthy();

    handle.dispatchEvent(
      new win.MouseEvent("pointerdown", {
        bubbles: true,
        cancelable: true,
        button: 0,
        clientX: 100,
        clientY: 50,
      }),
    );
    win.dispatchEvent(
      new win.MouseEvent("pointermove", { bubbles: true, clientX: 110, clientY: 58 }),
    );
    win.dispatchEvent(
      new win.MouseEvent("pointerup", { bubbles: true, clientX: 110, clientY: 58 }),
    );

    expect(element.w_mm).toBe(30);
    expect(element.h_mm).toBe(13);
    expect(ctx.invalidatePreview).toHaveBeenCalled();

    bridge.cleanupPreview();
  });

  it("toggles multi-selection on shift-click without starting a layout drag", () => {
    const { bridge, win, ctx, elementNodes } = createBridgeHarness({
      elements: [makeElement("el1", 10, 10), makeElement("el2", 40, 20)],
      selectedElementIds: ["el1"],
      selectedElementId: "el1",
    });

    elementNodes.el2.dispatchEvent(
      new win.MouseEvent("pointerdown", {
        bubbles: true,
        cancelable: true,
        button: 0,
        shiftKey: true,
        clientX: 50,
        clientY: 22,
      }),
    );

    expect(ctx.toggleElementSelection).toHaveBeenCalledWith("el2");
    expect(ctx.setElementSelection).not.toHaveBeenCalled();

    bridge.cleanupPreview();
  });

  it("selects free elements intersecting a shift-drag marquee", () => {
    const { bridge, doc, win, ctx, elements } = createBridgeHarness({
      elements: [makeElement("el1", 10, 10), makeElement("el2", 40, 20)],
      selectedElementIds: [],
      selectedElementId: "",
    });
    const canvas = doc.querySelector(".pdf-canvas");

    canvas.dispatchEvent(
      new win.MouseEvent("pointerdown", {
        bubbles: true,
        cancelable: true,
        button: 0,
        shiftKey: true,
        clientX: 5,
        clientY: 5,
      }),
    );
    win.dispatchEvent(
      new win.MouseEvent("pointermove", { bubbles: true, clientX: 80, clientY: 50 }),
    );
    win.dispatchEvent(
      new win.MouseEvent("pointerup", { bubbles: true, clientX: 80, clientY: 50 }),
    );

    expect(ctx.setElementSelection).toHaveBeenCalledWith(["el1", "el2"], "el2");
    expect(ctx.activateElementLayout).toHaveBeenCalled();
    expect(elements[0].x_mm).toBe(10);

    bridge.cleanupPreview();
  });

  it("cleans layout frames, body state, and sync callbacks on cleanup", () => {
    const { bridge, doc, win, ctx, elementNodes } = createBridgeHarness();
    expect(doc.body.classList.contains("is-layout-editing")).toBe(true);
    expect(doc.querySelectorAll(".layout-frame").length).toBeGreaterThan(0);

    bridge.cleanupPreview();

    expect(doc.body.classList.contains("is-layout-editing")).toBe(false);
    expect(doc.querySelectorAll(".layout-frame").length).toBe(0);
    expect(ctx.setSyncLayoutSelection).toHaveBeenLastCalledWith(null);
    expect(ctx.setApplyElementNudgeDom).toHaveBeenLastCalledWith(null);

    ctx.selectedElementId.value = "keep-me";
    elementNodes.el1.dispatchEvent(
      new win.MouseEvent("pointerdown", {
        bubbles: true,
        cancelable: true,
        button: 0,
        clientX: 100,
        clientY: 50,
      }),
    );
    expect(ctx.selectedElementId.value).toBe("keep-me");
    expect(ctx.selectElement).not.toHaveBeenCalled();
  });
});

describe("usePreviewIframeBridge block/column/calibration interactions", () => {
  it("reorders blocks when dragging one block over another", () => {
    const html = `
      <div class="pdf-canvas positioned" data-content-w-mm="178" data-content-h-mm="247">
        <div class="pdf-block" data-block-type="header"></div>
        <div class="pdf-block" data-block-type="items"></div>
      </div>
    `;
    const { bridge, doc, win, ctx } = createBridgeHarness({
      layoutActive: false,
      elements: [],
      blocks: [{ type: "header" }, { type: "items" }],
      selectedElementIds: [],
      selectedElementId: "",
      html,
    });
    const header = doc.querySelector('[data-block-type="header"]');
    const items = doc.querySelector('[data-block-type="items"]');
    header.getBoundingClientRect = () => rect(178, 20, 0, 0);
    items.getBoundingClientRect = () => rect(178, 50, 0, 30);

    header.dispatchEvent(
      new win.MouseEvent("pointerdown", {
        bubbles: true,
        cancelable: true,
        button: 0,
        clientX: 20,
        clientY: 10,
      }),
    );
    doc.dispatchEvent(
      new win.MouseEvent("pointermove", { bubbles: true, clientX: 20, clientY: 70 }),
    );
    expect(items.classList.contains("drop-below")).toBe(true);
    doc.dispatchEvent(
      new win.MouseEvent("pointerup", { bubbles: true, clientX: 20, clientY: 70 }),
    );

    expect(ctx.reorderByType).toHaveBeenCalledWith("header", "items", true);
    expect(header.classList.contains("is-dragging")).toBe(false);
    expect(items.classList.contains("drop-below")).toBe(false);

    bridge.cleanupPreview();
  });

  it("drags table column widths and persists the column shares", () => {
    const html = `
      <div class="pdf-canvas positioned" data-content-w-mm="178" data-content-h-mm="247">
        <div class="pdf-block" data-block-type="items">
          <table class="data">
            <colgroup>
              <col style="width:50%">
              <col style="width:50%">
            </colgroup>
            <thead>
              <tr>
                <th data-col-key="name">Nombre</th>
                <th data-col-key="qty">Cant.</th>
              </tr>
            </thead>
            <tbody></tbody>
          </table>
        </div>
      </div>
    `;
    const blocks = [
      {
        type: "items",
        options: {
          columns: [
            { key: "name", width: 0 },
            { key: "qty", width: 0 },
          ],
        },
      },
    ];
    const { bridge, doc, win, ctx } = createBridgeHarness({
      layoutActive: false,
      elements: [],
      blocks,
      selectedElementIds: [],
      selectedElementId: "",
      html,
    });
    const table = doc.querySelector('table.data');
    table.getBoundingClientRect = () => rect(200, 60, 0, 0);
    const handle = doc.querySelector(".col-resize-handle");
    expect(handle).toBeTruthy();

    handle.dispatchEvent(
      new win.MouseEvent("pointerdown", {
        bubbles: true,
        cancelable: true,
        button: 0,
        clientX: 100,
        clientY: 5,
      }),
    );
    win.dispatchEvent(
      new win.MouseEvent("pointermove", { bubbles: true, clientX: 120, clientY: 5 }),
    );
    win.dispatchEvent(
      new win.MouseEvent("pointerup", { bubbles: true, clientX: 120, clientY: 5 }),
    );

    expect(blocks[0].options.columns.map((col) => col.width)).toEqual([60, 40]);
    expect(doc.querySelectorAll("colgroup col")[0].style.width).toBe("60%");
    expect(doc.querySelectorAll("colgroup col")[1].style.width).toBe("40%");
    expect(ctx.invalidatePreview).toHaveBeenCalled();

    bridge.cleanupPreview();
  });

  it("updates calibration offsets while dragging the print layer", () => {
    const html = `
      <div class="pdf-canvas positioned" data-content-w-mm="178" data-content-h-mm="247">
        <div class="pdf-block" data-block-type="header"></div>
      </div>
      <div class="sheet"><div class="print-layer"></div></div>
    `;
    const { bridge, doc, win, ctx } = createBridgeHarness({
      layoutActive: false,
      calibrationActive: true,
      elements: [],
      selectedElementIds: [],
      selectedElementId: "",
      html,
    });
    const sheet = doc.querySelector(".sheet");
    const printLayer = doc.querySelector(".print-layer");
    sheet.getBoundingClientRect = () => rect(210, 297, 0, 0);

    printLayer.dispatchEvent(
      new win.MouseEvent("pointerdown", {
        bubbles: true,
        cancelable: true,
        button: 0,
        clientX: 50,
        clientY: 50,
      }),
    );
    win.dispatchEvent(
      new win.MouseEvent("pointermove", { bubbles: true, clientX: 62, clientY: 58 }),
    );
    win.dispatchEvent(
      new win.MouseEvent("pointerup", { bubbles: true, clientX: 62, clientY: 58 }),
    );

    expect(ctx.setCalibrationOffsets).toHaveBeenCalledWith(12, 8);
    expect(printLayer.style.transform).toBe("translate(12mm, 8mm)");
    expect(ctx.invalidatePreview).toHaveBeenCalled();

    bridge.cleanupPreview();
  });
});