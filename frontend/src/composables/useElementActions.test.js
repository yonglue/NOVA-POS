import { describe, expect, it, vi } from "vitest";
import { computed, ref } from "vue";
import { useElementActions } from "./useElementActions";

function makeActionsHarness(elements = null, limit = 10, initialSelectedIds = ["a", "b"]) {
  const list =
    elements || [
      { id: "a", type: "text", x_mm: 10, y_mm: 10, w_mm: 20, h_mm: 5, enabled: true },
      { id: "b", type: "text", x_mm: 50, y_mm: 30, w_mm: 10, h_mm: 5, enabled: true },
      { id: "c", type: "text", x_mm: 70, y_mm: 20, w_mm: 10, h_mm: 5, enabled: true },
    ];
  const draft = ref({ elements: list });
  const selectedIds = ref([...initialSelectedIds]);
  const selectedElement = ref(list.find((el) => el.id === initialSelectedIds[0]) || null);
  const selectedElements = computed(() =>
    list.filter((el) => selectedIds.value.includes(el.id)),
  );
  const setElementSelection = vi.fn((ids, primary) => {
    selectedIds.value = ids;
    selectedElement.value = list.find((el) => el.id === primary) || list.find((el) => el.id === ids[0]) || null;
  });
  let seq = 0;
  const ctx = {
    a4ContentSize: computed(() => ({ w: 100, h: 100 })),
    clearElementSelection: vi.fn(() => {
      selectedIds.value = [];
      selectedElement.value = null;
    }),
    draft,
    elementBoundsFor: vi.fn(() => ({ w: 100, h: 100 })),
    elementLimit: ref(limit),
    elementList: ref(list),
    flushElementNudgeTimer: vi.fn(),
    invalidatePreview: vi.fn(),
    isElementLocked: vi.fn((el) => Boolean(el?.locked)),
    nextElementId: vi.fn((type) => `${type}_copy_${++seq}`),
    roundLayoutHalf: vi.fn((value) => Math.round(value * 2) / 2),
    selectedElement,
    selectedElementIsRootOrFree: computed(() => Boolean(selectedElement.value)),
    selectedElements,
    selectedLayoutBlock: ref(""),
    setElementSelection,
    showToast: vi.fn(),
  };
  const actions = useElementActions(ctx);
  return { ctx, actions, draft, selectedIds, selectedElement, setElementSelection, list };
}

describe("useElementActions", () => {
  it("aligns and distributes selected elements within page bounds", () => {
    const { actions, list, selectedIds, ctx } = makeActionsHarness();
    actions.alignSelectedElements("left");
    expect(list[0].x_mm).toBe(10);
    expect(list[1].x_mm).toBe(10);
    expect(ctx.invalidatePreview).toHaveBeenCalled();

    selectedIds.value = ["a", "b", "c"];
    list[0].x_mm = 10;
    list[1].x_mm = 40;
    list[2].x_mm = 70;
    actions.distributeSelectedElements("h");
    expect(list[0].x_mm).toBe(10);
    expect(list[1].x_mm).toBe(45);
    expect(list[2].x_mm).toBe(70);
  });

  it("duplicates selected elements with new ids and enforces the element limit", () => {
    const { actions, list, setElementSelection } = makeActionsHarness(null, 10);
    expect(actions.duplicateSelectedElements()).toBe(true);
    expect(list.length).toBe(5);
    const copies = list.filter((el) => el.id.startsWith("text_copy_"));
    expect(copies.map((el) => el.id)).toEqual(["text_copy_1", "text_copy_2"]);
    expect(setElementSelection).toHaveBeenCalledWith(
      ["text_copy_1", "text_copy_2"],
      "text_copy_2",
    );
    expect(copies[0].x_mm).toBe(14);
    expect(copies[0].y_mm).toBe(14);

    const limited = makeActionsHarness(null, 4);
    expect(limited.actions.duplicateSelectedElements()).toBe(false);
    expect(limited.list.length).toBe(3);
    expect(limited.ctx.showToast).toHaveBeenCalled();
  });

  it("removes selected group descendants together", () => {
    const elements = [
      { id: "group1", type: "group", x_mm: 0, y_mm: 0, w_mm: 50, h_mm: 30, enabled: true },
      { id: "child1", type: "text", parent_id: "group1", x_mm: 2, y_mm: 2, w_mm: 10, h_mm: 5, enabled: true },
      { id: "other", type: "text", x_mm: 60, y_mm: 20, w_mm: 10, h_mm: 5, enabled: true },
    ];
    const { actions, draft, ctx } = makeActionsHarness(elements, 10, ["group1"]);
    actions.removeSelectedElements();
    expect(draft.value.elements.map((el) => el.id)).toEqual(["other"]);
    expect(ctx.clearElementSelection).toHaveBeenCalled();
  });
});