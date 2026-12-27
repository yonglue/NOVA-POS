import { describe, expect, it, vi } from "vitest";
import { flushPromises, mount } from "@vue/test-utils";
import { defineComponent, h } from "vue";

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
vi.mock("./useI18n", () => ({
  localize: (text) => text,
  localizeTemplate: (text) => text,
}));
vi.mock("./useNotifications", () => ({ useNotifications: () => ({ showToast: vi.fn() }) }));
vi.mock("./usePrintAgent", () => ({ usePrintAgent: () => ({ printReceipt: vi.fn() }) }));
vi.mock("./usePreviewIframeBridge", () => ({ createPreviewIframeBridge }));

import { usePrintTemplateEditor } from "./usePrintTemplateEditor";

describe("usePrintTemplateEditor", () => {
  it("wires the panel controller and returns its public bindings", async () => {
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

    let editor;
    const Host = defineComponent({
      setup() {
        editor = usePrintTemplateEditor();
        return () => h("div");
      },
    });
    const wrapper = mount(Host);
    await flushPromises();
    await flushPromises();

    expect(api.meta).toHaveBeenCalledTimes(1);
    expect(api.list).toHaveBeenCalledTimes(1);
    expect(api.get).toHaveBeenCalledWith("sales_order", "a4", "pdf");
    expect(editor.current.value.doc_type).toBe("sales_order");
    expect(editor.editorOpen).toBeDefined();
    expect(editor.switchCombo).toBeTypeOf("function");
    expect(editor.save).toBeTypeOf("function");
    expect(editor.setPreviewFrameElement).toBeTypeOf("function");
    expect(editor.blockEditorApi).toBeDefined();
    expect(editor).not.toHaveProperty("showToast");
    expect(editor).not.toHaveProperty("printReceipt");

    wrapper.unmount();
    expect(bridgeMock.cleanupPreview).toHaveBeenCalled();
  });
});
