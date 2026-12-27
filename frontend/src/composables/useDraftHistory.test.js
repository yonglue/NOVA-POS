import { describe, expect, it, vi } from "vitest";
import { ref } from "vue";
import { isEditableTarget, useDraftHistory } from "./useDraftHistory";

describe("isEditableTarget", () => {
  it("recognizes input/textarea/select/contentEditable", () => {
    expect(isEditableTarget({ tagName: "INPUT" })).toBe(true);
    expect(isEditableTarget({ tagName: "textarea" })).toBe(true);
    expect(isEditableTarget({ tagName: "SELECT" })).toBe(true);
    expect(isEditableTarget({ tagName: "DIV", isContentEditable: true })).toBe(true);
    expect(isEditableTarget({ tagName: "DIV", isContentEditable: false })).toBe(false);
    expect(isEditableTarget(null)).toBe(false);
  });
});

describe("useDraftHistory", () => {
  it("tracks reset, commit, undo, and redo with onBeforeApply", () => {
    const draft = ref({ count: 1 });
    const saving = ref(false);
    const onBeforeApply = vi.fn();
    const h = useDraftHistory({ draft, saving, onBeforeApply });

    h.resetHistory(draft.value);
    expect(h.canUndo.value).toBe(false);
    expect(h.canRedo.value).toBe(false);

    draft.value = { count: 2 };
    h.commitPendingHistory();
    expect(h.canUndo.value).toBe(true);
    expect(h.canRedo.value).toBe(false);

    h.undoDraft();
    expect(draft.value).toEqual({ count: 1 });
    expect(onBeforeApply).toHaveBeenCalledTimes(1);
    expect(h.canRedo.value).toBe(true);

    h.redoDraft();
    expect(draft.value).toEqual({ count: 2 });
    expect(onBeforeApply).toHaveBeenCalledTimes(2);
    h.stopHistoryTimer();
  });

  it("blocks undo/redo while saving", () => {
    const draft = ref({ count: 1 });
    const saving = ref(true);
    const h = useDraftHistory({ draft, saving });
    h.resetHistory(draft.value);
    draft.value = { count: 2 };
    h.commitPendingHistory();
    h.undoDraft();
    expect(draft.value).toEqual({ count: 2 });
    h.stopHistoryTimer();
  });
});
