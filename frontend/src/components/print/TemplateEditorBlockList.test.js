import { describe, expect, it, vi } from "vitest";
import { mount } from "@vue/test-utils";
import TemplateEditorBlockList from "./TemplateEditorBlockList.vue";

function createBlockApi() {
  return {
    onDragStart: vi.fn(),
    onDragOver: vi.fn(),
    resetDrag: vi.fn(),
    onDrop: vi.fn(),
    toggleBlock: vi.fn(),
    toggleAllBlocks: vi.fn(),
    blockLabel: (type) => `Bloque ${type}`,
    blockOptions: () => [{}],
    genericBlockOptions: () => [],
    layoutChoiceName: (choice) => choice,
    columnDefFor: (key) => ({ label: key }),
    blockColumnEntries: () => [],
    columnVisible: () => true,
    setColumnVisible: vi.fn(),
    setColumnLabel: vi.fn(),
    onColumnDragStart: vi.fn(),
    onColumnDragOver: vi.fn(),
    onColumnDrop: vi.fn(),
    resetColumnDrag: vi.fn(),
    resetBlock: vi.fn(),
    moveBlock: vi.fn(),
  };
}

function mountList(overrides = {}) {
  const draft = {
    blocks: [
      { type: "header", enabled: true, options: { title: "Demo" } },
      { type: "notes", enabled: true, options: {} },
    ],
  };
  const blockApi = createBlockApi();
  const wrapper = mount(TemplateEditorBlockList, {
    props: {
      draft,
      blockApi,
      anyBlockOpen: false,
      openBlocks: {},
      blockMenuType: "",
      dragOverIndex: -1,
      flashBlock: "",
      columnDragKey: "",
      columnDropKey: "",
      tableColumnDefs: [],
      ...overrides,
    },
    global: { mocks: { $tv: (text) => text } },
  });
  return { wrapper, draft, blockApi };
}

describe("TemplateEditorBlockList", () => {
  it("toggles block options and edits enabled state", async () => {
    const { wrapper, draft, blockApi } = mountList();
    await wrapper.get('[data-testid="print-blocks-toggle-all"]').trigger("click");
    expect(blockApi.toggleAllBlocks).toHaveBeenCalledTimes(1);

    await wrapper.get('[data-testid="print-block-label-header"]').trigger("click");
    expect(blockApi.toggleBlock).toHaveBeenCalledWith("header");
    expect(wrapper.emitted("block-menu-change").at(-1)).toEqual([""]);

    await wrapper.get('#print-block-on-header').setValue(false);
    expect(draft.blocks[0].enabled).toBe(false);
  });

  it("opens the block menu and resets a block", async () => {
    const { wrapper, draft, blockApi } = mountList();
    await wrapper.get('[data-testid="print-block-menu-header"]').trigger("click");
    expect(wrapper.emitted("block-menu-change").at(-1)).toEqual(["header"]);

    await wrapper.setProps({ blockMenuType: "header" });
    expect(wrapper.find('[data-testid="print-block-reset-header"]').exists()).toBe(true);
    await wrapper.get('[data-testid="print-block-reset-header"]').trigger("click");
    expect(blockApi.resetBlock).toHaveBeenCalledWith(draft.blocks[0]);
    expect(wrapper.emitted("block-menu-change").at(-1)).toEqual([""]);
  });
});