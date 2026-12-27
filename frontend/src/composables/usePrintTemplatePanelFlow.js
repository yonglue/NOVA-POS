import { nextTick } from "vue";
import { isEditableTarget } from "./useDraftHistory";
import { ZOOM_STEP } from "./usePreviewViewport";

/**
 * 打印格式主面板的编辑流程控制：文档/模板选择、编辑器打开关闭、
 * 仅画布切换以及历史与缩放快捷键。
 */
export function usePrintTemplatePanelFlow({
  blockMenuType,
  calibrationMode,
  clearLayoutEntryState,
  comboMenuOpen,
  current,
  editorOpen,
  focusCanvas,
  importReview,
  invalidatePreview,
  layoutBaseline,
  layoutMode,
  moreMenuOpen,
  panMode,
  preflightOpen,
  redoDraft,
  refitIfFollowing,
  resetZoom,
  revertUnchangedLayoutOnExit,
  selectCombo,
  shortcutsOpen,
  spaceHeld,
  stepZoom,
  switchCombo,
  undoDraft,
  zoomMenuOpen,
}) {
  function pickCombo(combo) {
    comboMenuOpen.value = false;
    switchCombo(combo);
  }

  async function toggleFocusCanvas() {
    focusCanvas.value = !focusCanvas.value;
    await nextTick();
    refitIfFollowing();
  }

  function selectDoc(group) {
    editorOpen.value = true;
    if (current.value && current.value.doc_type === group.doc_type) return;
    const keepPaper = current.value
      ? group.items.find((combo) => combo.paper === current.value.paper)
      : null;
    const target = keepPaper || group.items[0];
    if (target) selectCombo(target);
  }

  function closeEditor() {
    invalidatePreview();
    calibrationMode.value = false;
    revertUnchangedLayoutOnExit();
    layoutMode.value = false;
    layoutBaseline.value = {};
    clearLayoutEntryState();
    focusCanvas.value = false;
    panMode.value = false;
    spaceHeld.value = false;
    blockMenuType.value = "";
    comboMenuOpen.value = false;
    zoomMenuOpen.value = false;
    moreMenuOpen.value = false;
    shortcutsOpen.value = false;
    preflightOpen.value = false;
    importReview.value = null;
    editorOpen.value = false;
  }

  function onEditorVisible(visible) {
    if (!visible) {
      invalidatePreview();
      revertUnchangedLayoutOnExit();
      layoutMode.value = false;
      layoutBaseline.value = {};
      clearLayoutEntryState();
      focusCanvas.value = false;
      panMode.value = false;
      spaceHeld.value = false;
      comboMenuOpen.value = false;
      zoomMenuOpen.value = false;
      shortcutsOpen.value = false;
      preflightOpen.value = false;
      importReview.value = null;
    }
    editorOpen.value = visible;
  }

  function onHistoryKeydown(e) {
    if (!editorOpen.value || shortcutsOpen.value || importReview.value || !(e.ctrlKey || e.metaKey)) return;
    if (isEditableTarget(e.target)) return;
    const key = String(e.key || "").toLowerCase();
    if (key === "=" || key === "+") {
      e.preventDefault();
      stepZoom(ZOOM_STEP);
      return;
    }
    if (key === "-") {
      e.preventDefault();
      stepZoom(-ZOOM_STEP);
      return;
    }
    if (key === "0") {
      e.preventDefault();
      resetZoom();
      return;
    }
    if (key !== "z" && key !== "y") return;
    e.preventDefault();
    if (key === "y" || (key === "z" && e.shiftKey)) redoDraft();
    else undoDraft();
  }

  return {
    pickCombo,
    toggleFocusCanvas,
    selectDoc,
    closeEditor,
    onEditorVisible,
    onHistoryKeydown,
  };
}