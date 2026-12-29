import { describe, expect, it, vi } from "vitest";
import { flushPromises, shallowMount } from "@vue/test-utils";

const api = vi.hoisted(() => ({
  meta: vi.fn(),
  list: vi.fn(),
  get: vi.fn(),
  presets: vi.fn(),
  versions: vi.fn(),
  sample: vi.fn(),
}));
const bridgeMock = vi.hoisted(() => ({
  onPreviewLoad: vi.fn(),
  cleanupPreview: vi.fn(),
}));
const createPreviewIframeBridge = vi.hoisted(() => vi.fn(() => bridgeMock));
vi.mock("../api/printTemplates", () => ({ printTemplatesApi: api }));
vi.mock("../composables/useI18n", () => ({
  localize: (text) => text,
  localizeTemplate: (text) => text,
}));
vi.mock("../composables/useNotifications", () => ({ useNotifications: () => ({ showToast: vi.fn() }) }));
vi.mock("../composables/usePrintAgent", () => ({ usePrintAgent: () => ({ printReceipt: vi.fn() }) }));
vi.mock("../composables/usePreviewIframeBridge", () => ({
  createPreviewIframeBridge,
}));

import PrintTemplatesPanel from "./PrintTemplatesPanel.vue";
import TemplateEditorModal from "./print/TemplateEditorModal.vue";

describe("PrintTemplatesPanel smoke", () => {
  it("mounts with the split composables and loads the first template", async () => {
    const combo = { doc_type: "sales_order", paper: "a4", renderer: "pdf", source: "default" };
    api.meta.mockResolvedValue({
      doc_types: { sales_order: { label: "Pedido", papers: ["a4"], renderers: ["pdf"] } },
      doc_families: { sales_order: "pdf" },
      block_defs: { pdf: { header: { label: "Encabezado" }, items: { label: "Detalle" } } },
      papers: { a4: { label: "A4", family: "pdf" } },
      label_layout: { options: [], defaults: {} },
      template_settings: { defaults: { copies: 1, hide_empty_blocks: false }, options: [] },
      table_columns: {},
      elements: { limit: 10, defaults: {} },
    });
    api.list.mockResolvedValue({ items: [combo] });
    api.presets.mockResolvedValue({ items: [] });
    api.versions.mockResolvedValue({ items: [{ version: 1, status: "active" }] });
    api.get.mockResolvedValue({ name: "Pedido", note: "", body: { blocks: [{ type: "header", enabled: true }] }, version: 1, source: "default" });

    const wrapper = shallowMount(PrintTemplatesPanel, {
      global: {
        mocks: { $t: (key) => key, $tv: (key) => key },
        stubs: {
          TemplateListSidebar: true,
          TemplateQuickGuide: true,
          TemplateEditorModal: {
            props: ["editor"],
            template: '<div data-testid="editor-modal-stub" />',
          },
        },
      },
    });
    await flushPromises();
    await flushPromises();
    expect(wrapper.exists()).toBe(true);
    expect(api.meta).toHaveBeenCalled();
    expect(api.list).toHaveBeenCalled();
    expect(api.get).toHaveBeenCalledWith("sales_order", "a4", "pdf");
    const bridgeCtx = createPreviewIframeBridge.mock.calls[0][0];
    for (const key of [
      "LABEL_LAYOUT_BLOCKS",
      "A4_LAYOUT_BLOCKS",
      "a4BoxesComplete",
      "activateElementLayout",
      "applyPreviewZoom",
      "autoFitAttempted",
      "bindPreviewScroll",
      "captureA4LayoutPositions",
      "captureLabelLayoutPositions",
      "clampPreviewEditPage",
      "cleanupPreviewScroll",
      "clearElementSelection",
      "current",
      "currentCalibration",
      "draft",
      "elementBoundsFor",
      "elementLabel",
      "elementList",
      "ensureCalibrationMetaBlock",
      "fitPreviewToWidth",
      "focusBlock",
      "formatCalibration",
      "frozenPreviewHtml",
      "invalidatePreview",
      "isA4LayoutTarget",
      "isCalibrationActive",
      "isElementLocked",
      "isLabelLayoutTarget",
      "isLayoutActive",
      "layoutBox",
      "layoutOverlap",
      "layoutPositions",
      "onElementKeydown",
      "onHistoryKeydown",
      "onPanKeyDown",
      "onPanKeyUp",
      "onShortcutsKeydown",
      "paginateA4Preview",
      "panMode",
      "previewEditPage",
      "previewFrame",
      "previewHtml",
      "previewOverflow",
      "previewOverflowBlockTypes",
      "previewPageCount",
      "refreshPreviewOverflow",
      "reorderByType",
      "restoreLayoutBlock",
      "roundLayoutHalf",
      "saveA4LayoutBox",
      "saveLabelLayoutBox",
      "selectElement",
      "selectedElementId",
      "selectedElementIds",
      "selectedLayoutBlock",
      "setApplyElementNudgeDom",
      "setCalibrationOffsets",
      "setElementSelection",
      "setSyncLayoutSelection",
      "snapCalibration",
      "spaceHeld",
      "stepZoom",
      "syncPanCursor",
      "toggleElementSelection",
    ]) {
      expect(bridgeCtx[key], key).toBeDefined();
    }
    expect(bridgeMock.onPreviewLoad).toBeDefined();
    // TemplateEditorModal 现在是 defineAsyncComponent；按 stub 的 DOM 标记查找，
    // 不能再用 findComponent(原始 SFC 对象)（异步包装器不按 === 匹配）。
    const modal = wrapper.findComponent('[data-testid="editor-modal-stub"]');
    expect(modal.exists()).toBe(true);
    expect(modal.props("editor")).toBeDefined();
    expect(modal.props("editor").editorOpen).toBeDefined();
    expect(modal.props("editor").setPreviewFrameElement).toBeTypeOf("function");
    wrapper.unmount();
    expect(bridgeMock.cleanupPreview).toHaveBeenCalled();
  });
});
