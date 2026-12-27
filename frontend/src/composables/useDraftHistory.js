import { ref, watch } from "vue";
import { createEditHistory } from "../utils/print/editHistory";

export function isEditableTarget(target) {
  return Boolean(
    target &&
      (target.isContentEditable ||
        ["INPUT", "TEXTAREA", "SELECT"].includes(String(target.tagName || "").toUpperCase())),
  );
}

/**
 * Manages debounced undo/redo snapshot history for a reactive template draft ref.
 */
export function useDraftHistory({
  draft,
  saving,
  onBeforeApply = () => {},
  limit = 60,
  debounceMs = 220,
}) {
  const history = createEditHistory(limit);
  const canUndo = ref(false);
  const canRedo = ref(false);
  let historyTimer = null;

  function stopHistoryTimer() {
    if (historyTimer !== null) {
      clearTimeout(historyTimer);
      historyTimer = null;
    }
  }

  function syncHistoryFlags() {
    canUndo.value = history.canUndo();
    canRedo.value = history.canRedo();
  }

  function resetHistory(body) {
    stopHistoryTimer();
    history.reset(JSON.stringify(body ?? null));
    syncHistoryFlags();
  }

  function commitPendingHistory() {
    stopHistoryTimer();
    if (!draft.value) return false;
    const changed = history.record(JSON.stringify(draft.value));
    if (changed) syncHistoryFlags();
    return changed;
  }

  function applyHistorySnapshot(snapshot) {
    if (snapshot == null) return;
    onBeforeApply();
    draft.value = JSON.parse(snapshot);
    syncHistoryFlags();
  }

  function undoDraft() {
    if (!draft.value || saving?.value) return;
    commitPendingHistory();
    const snapshot = history.undo();
    if (snapshot == null) {
      syncHistoryFlags();
      return;
    }
    applyHistorySnapshot(snapshot);
  }

  function redoDraft() {
    if (!draft.value || saving?.value) return;
    commitPendingHistory();
    const snapshot = history.redo();
    if (snapshot == null) {
      syncHistoryFlags();
      return;
    }
    applyHistorySnapshot(snapshot);
  }

  function syncHistoryButtonsForDraft(snapshotText) {
    if (snapshotText !== history.current()) {
      canUndo.value = true;
      canRedo.value = false;
    } else {
      canUndo.value = history.canUndo();
      canRedo.value = history.canRedo();
    }
  }

  watch(
    draft,
    (value) => {
      if (!value) {
        stopHistoryTimer();
        return;
      }
      syncHistoryButtonsForDraft(JSON.stringify(value));
      stopHistoryTimer();
      historyTimer = setTimeout(() => {
        historyTimer = null;
        if (!draft.value) return;
        if (history.record(JSON.stringify(draft.value))) syncHistoryFlags();
      }, debounceMs);
    },
    { deep: true },
  );

  return {
    canUndo,
    canRedo,
    stopHistoryTimer,
    syncHistoryFlags,
    resetHistory,
    commitPendingHistory,
    undoDraft,
    redoDraft,
    syncHistoryButtonsForDraft,
  };
}
