import { afterAll, beforeAll, describe, expect, it, vi } from "vitest";
import { shallowMount } from "@vue/test-utils";
import { ref } from "vue";

import TemplateEditorModal from "./TemplateEditorModal.vue";
import TemplateEditorWindowBar from "./TemplateEditorWindowBar.vue";
import TemplateEditorLeftPanel from "./TemplateEditorLeftPanel.vue";
import TemplatePreviewWorkspace from "./TemplatePreviewWorkspace.vue";
import TemplateEditorFooter from "./TemplateEditorFooter.vue";
import TemplateInspectorPanel from "./TemplateInspectorPanel.vue";
import TemplateElementsSection from "./TemplateElementsSection.vue";
import TemplateImportReviewModal from "./TemplateImportReviewModal.vue";
import ConfirmDialog from "../ConfirmDialog.vue";

function makeEditor(overrides = {}) {
  return {
    current: ref({ doc_type: "sales_order", paper: "a4", renderer: "pdf" }),
    editorOpen: ref(true),
    focusCanvas: ref(false),
    canUndo: ref(true),
    canRedo: ref(false),
    elementsAvailable: ref(true),
    closeEditor: vi.fn(),
    onEditorVisible: vi.fn(),
    ...overrides,
  };
}

let warnSpy;
beforeAll(() => {
  warnSpy = vi.spyOn(console, "warn").mockImplementation(() => {});
});
afterAll(() => {
  warnSpy?.mockRestore();
});

function mountModal(editor) {
  return shallowMount(TemplateEditorModal, {
    props: { editor },
    global: {
      mocks: { $tv: (text) => text, $t: (key) => key },
      stubs: {
        BaseModal: {
          props: ["visible"],
          template: '<div v-if="visible" data-testid="editor-modal"><slot /></div>',
        },
        ConfirmDialog: true,
        TemplateImportReviewModal: true,
        TemplateEditorWindowBar: true,
        TemplateEditorLeftPanel: { template: '<div><slot name="elements" /><slot name="versions" /></div>' },
        TemplatePreviewWorkspace: true,
        TemplateEditorFooter: true,
        TemplateVersionHistory: true,
        TemplateShortcutsModal: true,
        TemplatePreflightPanel: true,
        TemplateElementsSection: true,
        TemplateInspectorPanel: true,
      },
    },
  });
}

describe("TemplateEditorModal", () => {
  it("renders the editor shell and forwards its close action", () => {
    const editor = makeEditor();
    const wrapper = mountModal(editor);

    expect(wrapper.find('[data-testid="editor-modal"]').exists()).toBe(true);
    const windowBar = wrapper.findComponent(TemplateEditorWindowBar);
    expect(windowBar.exists()).toBe(true);
    expect(windowBar.props("canUndo")).toBe(true);
    expect(windowBar.props("focusCanvas")).toBe(false);
    expect(wrapper.findComponent(TemplateEditorLeftPanel).exists()).toBe(true);
    expect(wrapper.findComponent(TemplatePreviewWorkspace).exists()).toBe(true);
    expect(wrapper.findComponent(TemplateInspectorPanel).exists()).toBe(true);
    expect(wrapper.findComponent(TemplateEditorFooter).exists()).toBe(true);
    expect(wrapper.findComponent(TemplateElementsSection).exists()).toBe(true);
    expect(wrapper.findComponent(TemplateImportReviewModal).exists()).toBe(true);
    expect(wrapper.findAllComponents(ConfirmDialog)).toHaveLength(2);

    windowBar.vm.$emit("close");
    expect(editor.closeEditor).toHaveBeenCalledTimes(1);
  });

  it("keeps the editor body empty when no template is selected", () => {
    const wrapper = mountModal(makeEditor({ current: ref(null) }));

    expect(wrapper.find('[data-testid="editor-modal"]').exists()).toBe(true);
    expect(wrapper.findComponent(TemplateEditorWindowBar).exists()).toBe(false);
    expect(wrapper.findComponent(TemplatePreviewWorkspace).exists()).toBe(false);
    expect(wrapper.findComponent(TemplateImportReviewModal).exists()).toBe(true);
  });
});
