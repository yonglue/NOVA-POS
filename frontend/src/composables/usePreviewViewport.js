import { ref, watch } from "vue";
import { isEditableTarget } from "./useDraftHistory";

export const ZOOM_KEY = "novapos_print_preview_zoom";
export const ZOOM_PRESETS = [50, 75, 100, 125, 150, 200];
export const ZOOM_MIN = 50;
export const ZOOM_MAX = 250;
export const ZOOM_STEP = 10;

export function readPreviewZoom() {
  try {
    const n = Number(localStorage.getItem(ZOOM_KEY));
    return Number.isFinite(n) && n >= ZOOM_MIN && n <= ZOOM_MAX ? Math.round(n / 5) * 5 : 100;
  } catch {
    return 100;
  }
}

function isSpaceKey(e) {
  return e?.code === "Space" || e?.key === " " || e?.key === "Spacebar";
}

/**
 * Manages preview iframe zoom, fit-to-width / fit-to-page, and Space-pan mode.
 */
export function usePreviewViewport({
  previewFrame,
  current,
  editorOpen,
  shortcutsOpen,
  importReview,
  previewScroller,
  previewScrollMemory,
  currentPreviewContext,
}) {
  const previewZoom = ref(readPreviewZoom());
  const fitMode = ref(null); // 'width' | 'page' | null；手动缩放后不随窗口/面板变化自动改动
  const zoomMenuOpen = ref(false);
  const autoFitAttempted = ref(false);
  const focusCanvas = ref(false);
  const panMode = ref(false);
  const spaceHeld = ref(false);
  let zoomResizeRaf = null;

  function applyPreviewZoom() {
    const doc = previewFrame.value?.contentDocument;
    if (doc?.documentElement) doc.documentElement.style.zoom = String(previewZoom.value / 100);
  }

  function setPreviewZoom(value, persist = true) {
    previewZoom.value = Math.max(ZOOM_MIN, Math.min(ZOOM_MAX, Math.round(value)));
    if (persist) {
      try {
        localStorage.setItem(ZOOM_KEY, String(previewZoom.value));
      } catch {
        /* 隐私模式等忽略 */
      }
    }
    applyPreviewZoom();
  }

  function stepZoom(delta) {
    fitMode.value = null;
    zoomMenuOpen.value = false;
    setPreviewZoom(previewZoom.value + delta);
  }

  function resetZoom() {
    fitMode.value = null;
    zoomMenuOpen.value = false;
    setPreviewZoom(100);
  }

  function pickZoomPreset(preset) {
    fitMode.value = null;
    setPreviewZoom(preset);
    zoomMenuOpen.value = false;
  }

  function resetPreviewScroll(doc = previewFrame.value?.contentDocument) {
    const scroller = previewScroller(doc);
    previewScrollMemory.context = currentPreviewContext();
    previewScrollMemory.left = 0;
    previewScrollMemory.top = 0;
    if (!scroller) return;
    scroller.scrollLeft = 0;
    scroller.scrollTop = 0;
  }

  function fitPreviewToWidth(persist = true, resetScroll = false) {
    const frame = previewFrame.value;
    const doc = frame?.contentDocument;
    if (!frame || !doc || current.value?.renderer !== "pdf") return;
    const sheet = doc.querySelector(".sheet");
    if (!sheet) return;
    const baseWidth = Math.max(200, Number(sheet.offsetWidth) || 794);
    const available = Math.max(200, (Number(frame.clientWidth) || 800) - 28);
    const target = Math.max(ZOOM_MIN, Math.min(ZOOM_MAX, Math.round(((available / baseWidth) * 100) / 5) * 5));
    fitMode.value = "width";
    setPreviewZoom(target, persist);
    if (resetScroll) resetPreviewScroll(doc);
  }

  function fitPreviewToPage(persist = true, resetScroll = false) {
    const frame = previewFrame.value;
    const doc = frame?.contentDocument;
    if (!frame || !doc || current.value?.renderer !== "pdf") return;
    const sheet = doc.querySelector(".sheet");
    if (!sheet) return;
    const baseWidth = Math.max(200, Number(sheet.offsetWidth) || 794);
    const baseHeight = Math.max(200, Number(sheet.offsetHeight) || 1123);
    const availableW = Math.max(200, (Number(frame.clientWidth) || 800) - 28);
    const availableH = Math.max(200, (Number(frame.clientHeight) || 800) - 28);
    const target = Math.max(
      ZOOM_MIN,
      Math.min(ZOOM_MAX, Math.floor((Math.min(availableW / baseWidth, availableH / baseHeight) * 100) / 5) * 5),
    );
    fitMode.value = "page";
    setPreviewZoom(target, persist);
    if (resetScroll) resetPreviewScroll(doc);
  }

  function pickFitWidth() {
    zoomMenuOpen.value = false;
    fitPreviewToWidth(true, true);
  }

  function pickFitPage() {
    zoomMenuOpen.value = false;
    fitPreviewToPage(true, true);
  }

  function refitIfFollowing(persist = false) {
    if (fitMode.value === "width") fitPreviewToWidth(persist);
    else if (fitMode.value === "page") fitPreviewToPage(persist);
  }

  function onEditorWindowResize() {
    if (!editorOpen.value || !fitMode.value) return;
    if (zoomResizeRaf) cancelAnimationFrame(zoomResizeRaf);
    zoomResizeRaf = requestAnimationFrame(() => {
      zoomResizeRaf = null;
      refitIfFollowing(false);
    });
  }

  function cancelZoomResizeRaf() {
    if (zoomResizeRaf) {
      cancelAnimationFrame(zoomResizeRaf);
      zoomResizeRaf = null;
    }
  }

  function syncPanCursor() {
    const doc = previewFrame.value?.contentDocument;
    if (!doc?.body) return;
    doc.body.classList.toggle("is-pan-ready", panMode.value || spaceHeld.value);
    if (!panMode.value && !spaceHeld.value) doc.body.classList.remove("is-panning");
  }

  function togglePanMode() {
    panMode.value = !panMode.value;
    syncPanCursor();
  }

  function onPanKeyDown(e) {
    if (!editorOpen.value || shortcutsOpen.value || importReview.value || isEditableTarget(e.target) || !isSpaceKey(e)) return;
    e.preventDefault();
    if (!spaceHeld.value) {
      spaceHeld.value = true;
      syncPanCursor();
    }
  }

  function onPanKeyUp(e) {
    if (!isSpaceKey(e)) return;
    if (spaceHeld.value) e.preventDefault();
    if (spaceHeld.value) {
      spaceHeld.value = false;
      syncPanCursor();
    }
  }

  function onPanWindowBlur() {
    if (!spaceHeld.value) return;
    spaceHeld.value = false;
    syncPanCursor();
  }

  watch([panMode, spaceHeld], () => syncPanCursor());

  return {
    previewZoom,
    fitMode,
    zoomMenuOpen,
    autoFitAttempted,
    focusCanvas,
    panMode,
    spaceHeld,
    applyPreviewZoom,
    setPreviewZoom,
    stepZoom,
    resetZoom,
    pickZoomPreset,
    resetPreviewScroll,
    fitPreviewToWidth,
    fitPreviewToPage,
    pickFitWidth,
    pickFitPage,
    refitIfFollowing,
    onEditorWindowResize,
    cancelZoomResizeRaf,
    syncPanCursor,
    togglePanMode,
    onPanKeyDown,
    onPanKeyUp,
    onPanWindowBlur,
  };
}
