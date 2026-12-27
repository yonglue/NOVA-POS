import { describe, expect, it, vi } from "vitest";
import { ref } from "vue";
import { usePrintTemplatePanelFlow } from "./usePrintTemplatePanelFlow";

function setup(overrides = {}) {
  const deps = {
    blockMenuType: ref("header"),
    calibrationMode: ref(true),
    clearLayoutEntryState: vi.fn(),
    comboMenuOpen: ref(true),
    current: ref({ doc_type: "sales_order", paper: "a4", renderer: "pdf" }),
    editorOpen: ref(false),
    focusCanvas: ref(false),
    importReview: ref({ id: 1 }),
    invalidatePreview: vi.fn(),
    layoutBaseline: ref({ header: { x: 0 } }),
    layoutMode: ref(true),
    moreMenuOpen: ref(true),
    panMode: ref(true),
    preflightOpen: ref(true),
    redoDraft: vi.fn(),
    refitIfFollowing: vi.fn(),
    resetZoom: vi.fn(),
    revertUnchangedLayoutOnExit: vi.fn(),
    selectCombo: vi.fn(),
    shortcutsOpen: ref(false),
    spaceHeld: ref(true),
    stepZoom: vi.fn(),
    switchCombo: vi.fn(),
    undoDraft: vi.fn(),
    zoomMenuOpen: ref(true),
    ...overrides,
  };
  return { deps, flow: usePrintTemplatePanelFlow(deps) };
}

describe("usePrintTemplatePanelFlow", () => {
  it("closes combo menu and switches template when picking a combo", () => {
    const { deps, flow } = setup();
    const combo = { doc_type: "quotation", paper: "a4", renderer: "pdf" };
    flow.pickCombo(combo);
    expect(deps.comboMenuOpen.value).toBe(false);
    expect(deps.switchCombo).toHaveBeenCalledWith(combo);
  });

  it("toggles canvas focus and refits after nextTick", async () => {
    const { deps, flow } = setup();
    await flow.toggleFocusCanvas();
    expect(deps.focusCanvas.value).toBe(true);
    expect(deps.refitIfFollowing).toHaveBeenCalledTimes(1);
  });

  it("selects a document while keeping the current paper when possible", () => {
    const { deps, flow } = setup();
    flow.selectDoc({ doc_type: "sales_order", items: [{ doc_type: "sales_order", paper: "a5" }] });
    expect(deps.editorOpen.value).toBe(true);
    expect(deps.selectCombo).not.toHaveBeenCalled();
    expect(deps.current.value.paper).toBe("a4");

    flow.selectDoc({
      doc_type: "quotation",
      items: [
        { doc_type: "quotation", paper: "a5", renderer: "pdf" },
        { doc_type: "quotation", paper: "a4", renderer: "pdf" },
      ],
    });
    expect(deps.selectCombo).toHaveBeenCalledWith({ doc_type: "quotation", paper: "a4", renderer: "pdf" });

    deps.selectCombo.mockClear();
    deps.current.value = null;
    flow.selectDoc({ doc_type: "label", items: [{ doc_type: "label", paper: "label" }] });
    expect(deps.selectCombo).toHaveBeenCalledWith({ doc_type: "label", paper: "label" });
  });

  it("closes the editor and resets layout, menus and dialogs", () => {
    const { deps, flow } = setup();
    flow.closeEditor();
    expect(deps.invalidatePreview).toHaveBeenCalled();
    expect(deps.revertUnchangedLayoutOnExit).toHaveBeenCalled();
    expect(deps.layoutMode.value).toBe(false);
    expect(deps.layoutBaseline.value).toEqual({});
    expect(deps.blockMenuType.value).toBe("");
    expect(deps.moreMenuOpen.value).toBe(false);
    expect(deps.editorOpen.value).toBe(false);
    expect(deps.importReview.value).toBeNull();
  });

  it("handles editor visibility changes", () => {
    const { deps, flow } = setup();
    flow.onEditorVisible(true);
    expect(deps.editorOpen.value).toBe(true);
    expect(deps.invalidatePreview).not.toHaveBeenCalled();

    flow.onEditorVisible(false);
    expect(deps.invalidatePreview).toHaveBeenCalled();
    expect(deps.layoutMode.value).toBe(false);
    expect(deps.importReview.value).toBeNull();
    expect(deps.editorOpen.value).toBe(false);
  });

  it("handles zoom and undo/redo shortcuts outside editable fields", () => {
    const { deps, flow } = setup();
    deps.editorOpen.value = true;
    deps.shortcutsOpen.value = false;
    deps.importReview.value = null;
    const event = (key, extra = {}) => ({ key, ctrlKey: true, target: {}, preventDefault: vi.fn(), ...extra });

    const plus = event("+");
    flow.onHistoryKeydown(plus);
    expect(deps.stepZoom).toHaveBeenCalledWith(10);
    expect(plus.preventDefault).toHaveBeenCalled();

    flow.onHistoryKeydown(event("-"));
    expect(deps.stepZoom).toHaveBeenCalledWith(-10);
    flow.onHistoryKeydown(event("0"));
    expect(deps.resetZoom).toHaveBeenCalled();

    flow.onHistoryKeydown(event("z"));
    expect(deps.undoDraft).toHaveBeenCalledTimes(1);
    flow.onHistoryKeydown(event("z", { shiftKey: true }));
    expect(deps.redoDraft).toHaveBeenCalledTimes(1);
    flow.onHistoryKeydown(event("y"));
    expect(deps.redoDraft).toHaveBeenCalledTimes(2);

    const editable = event("z", { target: { tagName: "INPUT" } });
    flow.onHistoryKeydown(editable);
    expect(editable.preventDefault).not.toHaveBeenCalled();
    expect(deps.undoDraft).toHaveBeenCalledTimes(1);
  });

  it("ignores shortcuts while another modal is open", () => {
    const { deps, flow } = setup();
    deps.editorOpen.value = true;
    deps.shortcutsOpen.value = true;
    const event = { key: "z", ctrlKey: true, target: {}, preventDefault: vi.fn() };
    flow.onHistoryKeydown(event);
    expect(deps.undoDraft).not.toHaveBeenCalled();
    expect(event.preventDefault).not.toHaveBeenCalled();
  });
});