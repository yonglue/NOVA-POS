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
vi.mock("../api/printTemplates", () => ({ printTemplatesApi: api }));
vi.mock("../composables/useI18n", () => ({
  localize: (text) => text,
  localizeTemplate: (text) => text,
}));
vi.mock("../composables/useNotifications", () => ({ useNotifications: () => ({ showToast: vi.fn() }) }));
vi.mock("../composables/usePrintAgent", () => ({ usePrintAgent: () => ({ printReceipt: vi.fn() }) }));

import PrintTemplatesPanel from "./PrintTemplatesPanel.vue";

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
          TemplateCalibrationBar: true,
          TemplateImportReviewModal: true,
          TemplateVersionHistory: true,
          TemplateShortcutsModal: true,
          TemplatePreflightPanel: true,
          TemplateElementsSection: true,
          TemplateInspectorPanel: true,
          AppButton: true,
          BaseModal: true,
          ConfirmDialog: true,
        },
      },
    });
    await flushPromises();
    await flushPromises();
    expect(wrapper.exists()).toBe(true);
    expect(api.meta).toHaveBeenCalled();
    expect(api.list).toHaveBeenCalled();
    expect(api.get).toHaveBeenCalledWith("sales_order", "a4", "pdf");
    wrapper.unmount();
  });
});
