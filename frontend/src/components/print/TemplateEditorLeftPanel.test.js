import { describe, expect, it, vi } from "vitest";
import { mount } from "@vue/test-utils";
import TemplateEditorLeftPanel from "./TemplateEditorLeftPanel.vue";

function mountPanel(overrides = {}) {
  const draft = {
    orientation: "portrait",
    blocks: [],
    paper_size: { width_mm: 50, height_mm: 30 },
    layout: {},
    settings: { copies: 1 },
  };
  const blockApi = {
    toggleBlock: vi.fn(),
    toggleAllBlocks: vi.fn(),
    blockLabel: (type) => type,
    blockOptions: () => [],
    genericBlockOptions: () => [],
    layoutChoiceName: (choice) => choice,
    columnDefFor: (key) => ({ label: key }),
    blockColumnEntries: () => [],
    columnVisible: () => true,
    setColumnVisible: vi.fn(),
    setColumnLabel: vi.fn(),
    onDragStart: vi.fn(),
    onDragOver: vi.fn(),
    resetDrag: vi.fn(),
    onDrop: vi.fn(),
    onColumnDragStart: vi.fn(),
    onColumnDragOver: vi.fn(),
    onColumnDrop: vi.fn(),
    resetColumnDrag: vi.fn(),
    resetBlock: vi.fn(),
    moveBlock: vi.fn(),
  };
  const wrapper = mount(TemplateEditorLeftPanel, {
    props: {
      loadingDetail: false,
      draft,
      presets: [{ id: "classic", label: "Clásico", description: "Demo" }],
      activePreset: null,
      activePresetId: "",
      openPresets: false,
      presetPreviewLines: () => [80, 60],
      nameInput: "Plantilla",
      noteInput: "",
      openBasic: true,
      orientationSupported: true,
      family: "pdf",
      orientationChoices: [
        { key: "portrait", label: "Vertical" },
        { key: "landscape", label: "Horizontal" },
      ],
      labelOrientation: "portrait",
      labelLimits: { width_mm: { min: 1, max: 100 }, height_mm: { min: 1, max: 100 } },
      labelLayoutOptions: [],
      templateSettingsOptions: [],
      layoutChoiceName: (choice) => choice,
      anyBlockOpen: false,
      openBlocks: {},
      blockMenuType: "",
      dragOverIndex: -1,
      flashBlock: "",
      columnDragKey: "",
      columnDropKey: "",
      tableColumnDefs: [],
      blockApi,
      ...overrides,
    },
    slots: {
      elements: '<div data-testid="slot-elements">elementos</div>',
      versions: '<div data-testid="slot-versions">versiones</div>',
    },
    global: { mocks: { $tv: (text) => text } },
  });
  return { wrapper, draft, blockApi };
}

describe("TemplateEditorLeftPanel", () => {
  it("renders slots and emits basic setting changes", async () => {
    const { wrapper } = mountPanel();
    expect(wrapper.find('[data-testid="slot-elements"]').exists()).toBe(true);
    expect(wrapper.find('[data-testid="slot-versions"]').exists()).toBe(true);

    await wrapper.get('[data-testid="print-template-name"]').setValue("Nueva");
    expect(wrapper.emitted("update-name").at(-1)).toEqual(["Nueva"]);

    await wrapper.get('[data-testid="print-orientation-landscape"]').trigger("click");
    expect(wrapper.emitted("set-orientation").at(-1)).toEqual(["landscape"]);

    await wrapper.get('[data-testid="print-basic-toggle"]').trigger("click");
    expect(wrapper.emitted("toggle-basic")).toHaveLength(1);
  });

  it("forwards preset and block menu events and respects focus canvas", async () => {
    const { wrapper, draft } = mountPanel();
    await wrapper.get('[data-testid="print-presets-toggle"]').trigger("click");
    expect(wrapper.emitted("toggle-presets")).toHaveLength(1);

    await wrapper.setProps({ openPresets: true });
    await wrapper.get('[data-testid="print-preset-classic"]').trigger("click");
    expect(wrapper.emitted("apply-preset")[0][0]).toMatchObject({ id: "classic" });

    await wrapper.setProps({ draft: { ...draft, blocks: [{ type: "header", enabled: true, options: {} }] } });
    await wrapper.get('[data-testid="print-block-menu-header"]').trigger("click");
    expect(wrapper.emitted("block-menu-change").at(-1)).toEqual(["header"]);

    await wrapper.setProps({ focusCanvas: true });
    expect(wrapper.element.style.display).toBe("none");
  });

  it("emits patch-draft instead of mutating the draft prop", async () => {
    const { wrapper, draft } = mountPanel({
      family: "label",
      labelLayoutOptions: [{ key: "columns", label: "Columnas", type: "number", min: 0, max: 10 }],
      templateSettingsOptions: [
        { key: "copies", label: "Copias", type: "number", min: 0, max: 9 },
        { key: "show_logo", label: "Logo", type: "bool" },
      ],
    });

    await wrapper.get('[data-testid="print-setting-copies"]').setValue("3");
    expect(wrapper.emitted("patch-draft").at(-1)).toEqual([["settings", "copies"], 3]);

    await wrapper.get('[data-testid="print-setting-show_logo"]').setValue(true);
    expect(wrapper.emitted("patch-draft").at(-1)).toEqual([["settings", "show_logo"], true]);

    await wrapper.get('[data-testid="print-layout-columns"]').setValue("2");
    expect(wrapper.emitted("patch-draft").at(-1)).toEqual([["layout", "columns"], 2]);

    expect(draft.settings.copies).toBe(1);
    expect(draft.layout.columns).toBeUndefined();
  });
});