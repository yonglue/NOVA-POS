import { describe, expect, it, vi } from "vitest";
import { mount } from "@vue/test-utils";
import TemplateEditorFooter from "./TemplateEditorFooter.vue";

function mountFooter(overrides = {}) {
  const setImportInputElement = vi.fn();
  const wrapper = mount(TemplateEditorFooter, {
    props: {
      draft: { blocks: [] },
      moreMenuOpen: false,
      draftVersions: [{ version: 1 }],
      current: { source: "custom" },
      saving: false,
      resetting: false,
      deletingDraft: false,
      setImportInputElement,
      ...overrides,
    },
    global: { mocks: { $tv: (text) => text } },
  });
  return { wrapper, setImportInputElement };
}

describe("TemplateEditorFooter", () => {
  it("registers the import input and emits save actions", async () => {
    const { wrapper, setImportInputElement } = mountFooter();
    expect(setImportInputElement).toHaveBeenCalled();
    expect(setImportInputElement.mock.calls[0][0]).toBeInstanceOf(HTMLInputElement);

    await wrapper.get('[data-testid="print-template-import-input"]').trigger("change");
    expect(wrapper.emitted("import-file")).toHaveLength(1);

    await wrapper.get('[data-testid="print-template-save-draft"]').trigger("click");
    await wrapper.get('[data-testid="print-template-publish"]').trigger("click");
    expect(wrapper.emitted("save")).toEqual([[false], [true]]);
  });

  it("opens the more menu and runs menu actions", async () => {
    const { wrapper } = mountFooter();
    await wrapper.get('[data-testid="print-template-more"]').trigger("click");
    expect(wrapper.emitted("more-menu-change").at(-1)).toEqual([true]);

    await wrapper.setProps({ moreMenuOpen: true });
    await wrapper.get('[data-testid="print-template-export"]').trigger("click");
    expect(wrapper.emitted("more-menu-change").at(-1)).toEqual([false]);
    expect(wrapper.emitted("export-json")).toHaveLength(1);

    await wrapper.get('[data-testid="print-template-import"]').trigger("click");
    expect(wrapper.emitted("import-json")).toHaveLength(1);

    await wrapper.get('[data-testid="print-template-delete-draft"]').trigger("click");
    expect(wrapper.emitted("delete-draft")).toHaveLength(1);

    await wrapper.get('[data-testid="print-template-reset"]').trigger("click");
    expect(wrapper.emitted("reset-default")).toHaveLength(1);
  });
});