import { afterEach, describe, expect, it, vi } from "vitest";
import { computed, ref } from "vue";

vi.mock("./useI18n", () => ({
  localize: (text) => text,
}));

import { useElementSnippets } from "./useElementSnippets";

const STORAGE_KEY = "test-print-element-snippets";

function makeSnippetHarness(options = {}) {
  const elements = options.elements || [];
  const snippetName = ref("");
  const selectedElementIds = ref(options.selectedElementIds || []);
  const selectedElementId = ref(options.selectedElementId || "");
  const selectedLayoutBlock = ref("");
  const snippetList = ref(options.snippets || []);
  const importReview = ref(null);
  const draft = ref({ elements });
  const elementLimit = ref(options.elementLimit ?? 20);
  let seq = 0;
  const ctx = {
    ELEMENT_FALLBACK_DEFAULTS: {
      enabled: true,
      locked: false,
      page_scope: "first",
      parent_id: "",
      x_mm: 0,
      y_mm: 0,
      w_mm: 10,
      h_mm: 5,
      text: "",
      field: "",
    },
    ELEMENT_SNIPPET_LIMIT: 20,
    ELEMENT_SNIPPET_STORAGE_KEY: STORAGE_KEY,
    a4ContentSize: computed(() => ({ w: 178, h: 247 })),
    activateElementLayout: vi.fn(),
    draft,
    elementFieldDefs: ref([{ key: "doc_no", label: "N°" }]),
    elementLimit,
    elementList: ref(elements),
    elementMeta: ref({ defaults: {} }),
    elementSnippets: snippetList,
    elementTypeDefs: ref([
      { key: "text", label: "Texto" },
      { key: "field", label: "Campo" },
      { key: "group", label: "Grupo" },
    ]),
    elementsAvailable: computed(() => true),
    importReview,
    invalidatePreview: vi.fn(),
    nextElementId: vi.fn((type) => `${type}_${++seq}`),
    previewEditPage: ref(1),
    previewPageCount: ref(1),
    selectedElementId,
    selectedElementIds,
    selectedLayoutBlock,
    setElementSelection: vi.fn((ids, primary) => {
      selectedElementIds.value = ids;
      selectedElementId.value = primary;
    }),
    showToast: vi.fn(),
    snippetName,
  };
  const snippets = useElementSnippets(ctx);
  return {
    ctx,
    snippets,
    draft,
    elements,
    snippetName,
    selectedElementIds,
    selectedLayoutBlock,
    snippetList,
    importReview,
  };
}

afterEach(() => {
  localStorage.removeItem(STORAGE_KEY);
});

describe("useElementSnippets", () => {
  it("saves selected group and its descendants, persists, and clears the name", () => {
    const elements = [
      { id: "g", type: "group", group_layout: "free", x_mm: 0, y_mm: 0, w_mm: 40, h_mm: 20, enabled: true },
      { id: "c", type: "text", parent_id: "g", x_mm: 2, y_mm: 2, w_mm: 10, h_mm: 5, enabled: true },
      { id: "other", type: "text", x_mm: 60, y_mm: 60, w_mm: 10, h_mm: 5, enabled: true },
    ];
    const { snippets, snippetName, snippetList, ctx, selectedElementIds } = makeSnippetHarness({
      elements,
      selectedElementIds: ["g"],
      selectedElementId: "g",
    });
    snippetName.value = "Grupo base";

    snippets.saveSelectionAsSnippet();

    expect(snippetList.value).toHaveLength(1);
    expect(snippetList.value[0].name).toBe("Grupo base");
    expect(snippetList.value[0].elements.map((el) => el.id)).toEqual(["g", "c"]);
    expect(snippetName.value).toBe("");
    expect(JSON.parse(localStorage.getItem(STORAGE_KEY))[0].name).toBe("Grupo base");
    expect(selectedElementIds.value).toEqual(["g"]);
    expect(ctx.showToast).toHaveBeenCalledWith("Fragmento guardado");
  });

  it("inserts a snippet with remapped ids and keeps roots inside the page", () => {
    const snippetsData = [
      {
        id: "sn1",
        name: "Cabecera",
        elements: [
          { id: "oldg", type: "group", group_layout: "free", x_mm: 170, y_mm: 240, w_mm: 20, h_mm: 10, enabled: true },
          { id: "oldc", type: "text", parent_id: "oldg", x_mm: 2, y_mm: 2, w_mm: 8, h_mm: 4, enabled: true, locked: true },
        ],
      },
    ];
    const { snippets, draft, selectedLayoutBlock, selectedElementIds, ctx } = makeSnippetHarness({
      snippets: snippetsData,
    });

    snippets.insertSnippet("sn1");

    expect(draft.value.elements.map((el) => el.id)).toEqual(["group_1", "text_2"]);
    const [root, child] = draft.value.elements;
    expect(root.x_mm).toBe(158);
    expect(root.y_mm).toBe(237);
    expect(child.parent_id).toBe("group_1");
    expect(child.locked).toBe(false);
    expect(selectedLayoutBlock.value).toBe("");
    expect(selectedElementIds.value).toEqual(["group_1"]);
    expect(ctx.activateElementLayout).toHaveBeenCalled();
    expect(ctx.showToast).toHaveBeenCalledWith("Fragmento insertado");
  });

  it("refuses inserts that exceed the element limit", () => {
    const { snippets, draft, ctx } = makeSnippetHarness({
      snippets: [{ id: "sn1", name: "Uno", elements: [{ id: "a", type: "text", x_mm: 0, y_mm: 0, w_mm: 10, h_mm: 5 }] }],
      elementLimit: 0,
    });
    snippets.insertSnippet("sn1");
    expect(draft.value.elements).toHaveLength(0);
    expect(ctx.showToast).toHaveBeenCalledWith("Máximo de elementos: 0", "error");
  });
});