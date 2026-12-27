import { afterEach, describe, expect, it, vi } from "vitest";
import { nextTick } from "vue";

vi.mock("./useI18n", () => ({ localize: (text) => text }));

import { usePrintTemplatePanelState } from "./usePrintTemplatePanelState";

afterEach(() => {
  vi.useRealTimers();
  document.body.innerHTML = "";
});

describe("usePrintTemplatePanelState", () => {
  it("tracks dirty state for normal edits and layout auto-capture", () => {
    const state = usePrintTemplatePanelState();
    expect(state.dirty.value).toBe(false);

    const saved = {
      blocks: [{ type: "header" }],
      positions: { header: { x: 0, y: 0, w: 100, h: 10 } },
    };
    state.draft.value = JSON.parse(JSON.stringify(saved));
    state.savedSnapshot.value = JSON.stringify(saved);
    expect(state.dirty.value).toBe(false);

    state.draft.value.blocks.push({ type: "items" });
    expect(state.dirty.value).toBe(true);

    state.draft.value = JSON.parse(JSON.stringify(saved));
    state.layoutMode.value = true;
    state.layoutAutoCaptured.value = true;
    state.layoutEntryPositions.value = JSON.parse(JSON.stringify(saved.positions));
    state.layoutEntryDraft.value = JSON.stringify(saved);
    state.layoutCapturedPositions.value = JSON.stringify(state.draft.value.positions);
    expect(state.dirty.value).toBe(false);

    state.draft.value.positions.header.y = 5;
    expect(state.dirty.value).toBe(true);
  });

  it("treats null entry positions as absent when auto-capture is unchanged", () => {
    const state = usePrintTemplatePanelState();
    const saved = { blocks: [] };
    state.draft.value = { blocks: [], positions: {} };
    state.savedSnapshot.value = JSON.stringify(saved);
    state.layoutMode.value = true;
    state.layoutAutoCaptured.value = true;
    state.layoutEntryPositions.value = null;
    state.layoutEntryDraft.value = JSON.stringify(saved);
    state.layoutCapturedPositions.value = JSON.stringify(state.draft.value.positions);
    expect(state.dirty.value).toBe(false);
  });

  it("formats status labels and classes", () => {
    const state = usePrintTemplatePanelState();
    expect(state.statusLabel("active")).toBe("Activa");
    expect(state.statusLabel("draft")).toBe("Borrador");
    expect(state.statusLabel("archived")).toBe("Archivada");
    expect(state.statusClass("active")).toBe("bg-success/15 text-success");
    expect(state.statusClass("draft")).toBe("bg-warning/15 text-warning");
    expect(state.statusClass("archived")).toBe("bg-surface text-muted");
  });

  it("forwards preview load handlers and flashes a block briefly", async () => {
    vi.useFakeTimers();
    const element = document.createElement("div");
    element.dataset.testid = "print-block-header";
    element.scrollIntoView = vi.fn();
    document.body.appendChild(element);

    const state = usePrintTemplatePanelState();
    const handler = vi.fn();
    state.setPreviewLoadHandler(handler);
    state.onPreviewLoad();
    expect(handler).toHaveBeenCalledTimes(1);

    state.focusBlock("header");
    expect(state.openBlocks.value.header).toBe(true);
    expect(state.flashBlock.value).toBe("header");
    await nextTick();
    expect(element.scrollIntoView).toHaveBeenCalledWith({ behavior: "smooth", block: "center" });

    vi.advanceTimersByTime(1200);
    expect(state.flashBlock.value).toBe("");
    state.cleanupFocusTimer();
  });
});