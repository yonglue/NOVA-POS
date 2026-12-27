import { describe, expect, it } from "vitest";
import { mount } from "@vue/test-utils";
import TemplateEditorWindowBar from "./TemplateEditorWindowBar.vue";

function mountBar(props = {}) {
  return mount(TemplateEditorWindowBar, {
    props: {
      canUndo: true,
      canRedo: false,
      preflightIssues: [],
      ...props,
    },
    global: { mocks: { $tv: (text) => text } },
  });
}

describe("TemplateEditorWindowBar", () => {
  it("emits window actions from the toolbar", async () => {
    const wrapper = mountBar({ canRedo: true, dirty: true, shortcutsOpen: true });
    await wrapper.get('[data-testid="print-focus-toggle"]').trigger("click");
    await wrapper.get('[data-testid="print-template-undo"]').trigger("click");
    await wrapper.get('[data-testid="print-template-redo"]').trigger("click");
    await wrapper.get('[data-testid="print-preflight-toggle"]').trigger("click");
    await wrapper.get('[data-testid="print-shortcuts-toggle"]').trigger("click");
    await wrapper.get('[data-testid="print-editor-close"]').trigger("click");

    expect(wrapper.emitted("toggle-focus")).toHaveLength(1);
    expect(wrapper.emitted("undo")).toHaveLength(1);
    expect(wrapper.emitted("redo")).toHaveLength(1);
    expect(wrapper.emitted("toggle-preflight")).toHaveLength(1);
    expect(wrapper.emitted("toggle-shortcuts")).toHaveLength(1);
    expect(wrapper.emitted("close")).toHaveLength(1);
    expect(wrapper.text()).toContain("Cambios sin guardar");
  });

  it("disables history and shows preflight issue state", () => {
    const wrapper = mountBar({
      canUndo: false,
      canRedo: false,
      saving: true,
      preflightOpen: true,
      preflightIssues: [{ level: "error" }, { level: "error" }],
      preflightErrorCount: 2,
    });
    expect(wrapper.get('[data-testid="print-template-undo"]').attributes("disabled")).toBeDefined();
    expect(wrapper.get('[data-testid="print-template-redo"]').attributes("disabled")).toBeDefined();
    const preflight = wrapper.get('[data-testid="print-preflight-toggle"]');
    expect(preflight.attributes("aria-expanded")).toBe("true");
    expect(preflight.text()).toContain("2");
  });
});