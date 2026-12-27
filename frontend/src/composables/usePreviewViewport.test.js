import { afterEach, describe, expect, it, vi } from "vitest";
import { ref } from "vue";
import { usePreviewViewport } from "./usePreviewViewport";

function makeViewportHarness() {
  document.body.innerHTML = "";
  const iframe = document.createElement("iframe");
  document.body.appendChild(iframe);
  const doc = iframe.contentDocument;
  doc.open();
  doc.write('<!doctype html><html><body><div class="sheet" style="width:794px;height:1123px"></div></body></html>');
  doc.close();
  const previewScrollMemory = { context: "", left: 0, top: 0 };
  const ctx = {
    previewFrame: ref(iframe),
    current: ref({ renderer: "pdf" }),
    editorOpen: ref(true),
    shortcutsOpen: ref(false),
    importReview: ref(false),
    previewScroller: vi.fn((targetDoc) => targetDoc?.scrollingElement || targetDoc?.documentElement || null),
    previewScrollMemory,
    currentPreviewContext: vi.fn(() => "sales_order"),
  };
  const viewport = usePreviewViewport(ctx);
  return { iframe, doc, viewport, previewScrollMemory };
}

afterEach(() => {
  localStorage.removeItem("novapos_print_preview_zoom");
  document.body.innerHTML = "";
});

describe("usePreviewViewport", () => {
  it("zooms, fits, and resets the preview iframe", () => {
    const { doc, viewport } = makeViewportHarness();
    expect(viewport.previewZoom.value).toBe(100);

    viewport.stepZoom(10);
    expect(viewport.previewZoom.value).toBe(110);
    expect(doc.documentElement.style.zoom).toBe("1.1");

    viewport.resetZoom();
    expect(viewport.previewZoom.value).toBe(100);

    viewport.fitPreviewToWidth(true, true);
    expect(viewport.fitMode.value).toBe("width");
    expect(viewport.previewZoom.value).toBe(95);
    expect(doc.documentElement.style.zoom).toBe("0.95");
  });

  it("tracks Space-pan state and toggles pan cursor classes", () => {
    const { doc, viewport } = makeViewportHarness();
    const down = new KeyboardEvent("keydown", { code: "Space", key: " ", cancelable: true });
    viewport.onPanKeyDown(down);
    expect(down.defaultPrevented).toBe(true);
    expect(viewport.spaceHeld.value).toBe(true);
    expect(doc.body.classList.contains("is-pan-ready")).toBe(true);

    viewport.onPanKeyUp(new KeyboardEvent("keyup", { code: "Space", key: " " }));
    expect(viewport.spaceHeld.value).toBe(false);
    expect(doc.body.classList.contains("is-pan-ready")).toBe(false);

    viewport.togglePanMode();
    expect(viewport.panMode.value).toBe(true);
    expect(doc.body.classList.contains("is-pan-ready")).toBe(true);
  });
});