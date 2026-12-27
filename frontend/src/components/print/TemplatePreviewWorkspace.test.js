import { describe, expect, it, vi } from "vitest";
import { mount } from "@vue/test-utils";
import TemplatePreviewWorkspace from "./TemplatePreviewWorkspace.vue";

function mountWorkspace(overrides = {}) {
  const pickCombo = vi.fn();
  const setPreviewFrameElement = vi.fn();
  const printSample = vi.fn();
  const printPdfSample = vi.fn();
  const wrapper = mount(TemplatePreviewWorkspace, {
    props: {
      current: {
        doc_label: "Pedido",
        paper: "a4",
        renderer: "pdf",
        renderer_label: "PDF",
        source: "default",
      },
      comboMenuOpen: false,
      previewSwitcher: {
        papers: [
          {
            combo: { doc_type: "sales_order", paper: "a5", renderer: "pdf", source: "default", doc_label: "Pedido" },
            label: "A5",
          },
          {
            combo: { doc_type: "sales_order", paper: "a4", renderer: "pdf", source: "default", doc_label: "Pedido" },
            label: "A4",
          },
        ],
        renderers: [],
      },
      comboKey: (combo) => `${combo.doc_type}-${combo.paper}-${combo.renderer}`,
      isSelected: () => false,
      paperShort: () => "A4",
      pickCombo,
      rendererKindLabel: () => "PDF",
      previewHtml: "<p>Vista</p>",
      setPreviewFrameElement,
      onPreviewLoad: vi.fn(),
      formatCalibration: () => "0",
      nudgeCalibration: vi.fn(),
      resetCalibration: vi.fn(),
      togglePanMode: vi.fn(),
      stepZoom: vi.fn(),
      zoomPresets: [50, 100, 150],
      pickZoomPreset: vi.fn(),
      pickFitWidth: vi.fn(),
      pickFitPage: vi.fn(),
      stepPreviewEditPage: vi.fn(),
      toggleLayout: vi.fn(),
      toggleCalibration: vi.fn(),
      printPdfSample,
      printSample,
      ...overrides,
    },
    global: {
      mocks: { $tv: (text) => text },
      stubs: { AppButton: true, TemplateCalibrationBar: true },
    },
  });
  return { wrapper, pickCombo, setPreviewFrameElement, printSample, printPdfSample };
}

describe("TemplatePreviewWorkspace", () => {
  it("registers the iframe and handles the format switcher", async () => {
    const { wrapper, setPreviewFrameElement, pickCombo } = mountWorkspace();
    expect(wrapper.find('[data-testid="print-template-preview"]').exists()).toBe(true);
    expect(setPreviewFrameElement).toHaveBeenCalled();
    expect(setPreviewFrameElement.mock.calls[0][0]).toBeInstanceOf(HTMLIFrameElement);

    await wrapper.get('[data-testid="print-preview-switcher-toggle"]').trigger("click");
    expect(wrapper.emitted("combo-menu-change").at(-1)).toEqual([true]);
    expect(wrapper.emitted("zoom-menu-change").at(-1)).toEqual([false]);

    await wrapper.setProps({ comboMenuOpen: true });
    await wrapper.get('[data-testid="print-combo-sales_order-a5-pdf"]').trigger("click");
    expect(pickCombo).toHaveBeenCalledWith(expect.objectContaining({ paper: "a5" }));
  });

  it("opens zoom menu and forwards sample printing actions", async () => {
    const { wrapper, printSample, printPdfSample } = mountWorkspace();
    await wrapper.get('[data-testid="print-preview-zoom-value"]').trigger("click");
    expect(wrapper.emitted("zoom-menu-change").at(-1)).toEqual([true]);
    expect(wrapper.emitted("combo-menu-change").at(-1)).toEqual([false]);

    await wrapper.get('[data-testid="print-template-sample"]').trigger("click");
    expect(printSample).toHaveBeenCalledTimes(1);

    await wrapper.setProps({ isPdfSample: true });
    await wrapper.get('[data-testid="print-template-sample"]').trigger("click");
    expect(printPdfSample).toHaveBeenCalledTimes(1);
  });
});