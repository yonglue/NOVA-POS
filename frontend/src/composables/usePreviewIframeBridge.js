import { ZOOM_STEP } from "./usePreviewViewport";
import { fitPositionedBlocks } from "../utils/print/previewDom";
import { setupPreviewBlockInteractions } from "./previewIframeBlockInteractions";
import { setupPreviewFreeLayout } from "./previewIframeFreeLayout";

/**
 * Preview iframe bridge lifecycle: injects preview styles, forwards keyboard,
 * zoom and pan gestures, wires block/free-layout interaction modules, and owns
 * listener/overlay cleanup across preview reloads.
 */
export function createPreviewIframeBridge(ctx) {
  const {
    LABEL_LAYOUT_BLOCKS,
    a4BoxesComplete,
    applyPreviewZoom,
    autoFitAttempted,
    bindPreviewScroll,
    captureA4LayoutPositions,
    captureLabelLayoutPositions,
    clampPreviewEditPage,
    cleanupPreviewScroll,
    current,
    fitPreviewToWidth,
    isA4LayoutTarget,
    isLabelLayoutTarget,
    isLayoutActive,
    layoutPositions,
    onElementKeydown,
    onHistoryKeydown,
    onPanKeyDown,
    onPanKeyUp,
    onShortcutsKeydown,
    paginateA4Preview,
    panMode,
    previewEditPage,
    previewFrame,
    previewOverflow,
    previewOverflowBlockTypes,
    previewPageCount,
    refreshPreviewOverflow,
    spaceHeld,
    stepZoom,
    syncPanCursor,
  } = ctx;

  let previewCleanup = null;

  function cleanupPreview() {
    if (previewCleanup) {
      previewCleanup();
      previewCleanup = null;
    }
  }

  function onPreviewLoad() {
  if (previewCleanup) {
    previewCleanup();
    previewCleanup = null;
  }
  const doc = previewFrame.value?.contentDocument;
  if (!doc) return;
  previewOverflow.value = 0;
  previewOverflowBlockTypes.value = [];
  syncPanCursor();
  const blocks = Array.from(doc.querySelectorAll("[data-block-type]"));
  if (!blocks.length) {
    bindPreviewScroll(doc);
    return;
  }

  // 标签进入自由排版前：把当前流式区块坐标采集为初始盒模型，随后预览切换为绝对定位。
  if (isLayoutActive.value && isLabelLayoutTarget.value) {
    const labelEl = doc.querySelector(".label");
    const map = layoutPositions(false) || {};
    const complete = blocks.every((el) => {
      const type = el.getAttribute("data-block-type") || "";
      if (!LABEL_LAYOUT_BLOCKS.includes(type)) return true;
      const box = map[type];
      return Boolean(
        box &&
          Number.isFinite(Number(box.x_mm)) &&
          Number.isFinite(Number(box.y_mm)) &&
          Number(box.w_mm) > 0 &&
          Number(box.h_mm) > 0,
      );
    });
    if (labelEl && !labelEl.classList.contains("positioned") && !complete) {
      if (captureLabelLayoutPositions(doc, blocks)) return;
    }
  }

  // A4 进入自由排版前：把流式区块采集为 {x,y,w,h}，随后预览切换为二维绝对定位；
  // 已启用二维但个别后启用区块缺少坐标时，按当前渲染结果补齐并回到保存值。
  if (isLayoutActive.value && isA4LayoutTarget.value) {
    const canvas = doc.querySelector(".pdf-canvas");
    if (canvas) {
      const positioned = canvas.classList.contains("positioned");
      if (!positioned || !a4BoxesComplete(blocks)) {
        if (captureA4LayoutPositions(doc, blocks, positioned)) return;
      }
    }
  }

  const style = doc.createElement("style");
  style.textContent = `
    [data-block-type] { cursor: grab; outline: 1px dashed transparent; outline-offset: 1px; transition: outline-color .12s; touch-action: none; }
    [data-block-type]:hover { outline-color: rgba(79,140,255,.8); }
    [data-block-type].is-dragging { opacity: .4; }
    [data-block-type].drop-above { box-shadow: 0 -3px 0 0 #4f8cff; }
    [data-block-type].drop-below { box-shadow: 0 3px 0 0 #4f8cff; }
    [data-block-type="items"] table.data th { position: relative; }
    .col-resize-handle {
      position: absolute; top: 0; right: 0; width: 10px; height: 100%;
      cursor: col-resize; z-index: 6; touch-action: none;
    }
    .col-resize-handle::after {
      content: ""; position: absolute; right: 0; top: 14%; bottom: 14%; width: 2px;
      border-radius: 2px; background: transparent; transition: background .12s;
    }
    .col-resize-handle:hover::after, body.is-col-resizing .col-resize-handle::after { background: #4f8cff; }
    .col-resize-tip {
      position: fixed; z-index: 9999; display: none; pointer-events: none;
      padding: 2px 6px; border-radius: 4px; background: #111827; color: #fff;
      font-size: 11px; font-weight: 700; line-height: 1.35; box-shadow: 0 2px 6px rgba(15,23,42,.25);
    }
    body.is-col-resizing, body.is-col-resizing * { cursor: col-resize !important; user-select: none !important; }
    body.is-calibrating, body.is-calibrating * { cursor: move !important; user-select: none !important; }
    body.is-calibrating [data-block-type] { cursor: move !important; }
    body.is-calibrating [data-block-type]:hover { outline-color: transparent; }
    body.is-calibrating .col-resize-handle { display: none; }
    body.is-calibrating .print-layer { outline: 1px dashed rgba(79,140,255,.55); outline-offset: 4px; }
    body.is-layout-editing, body.is-layout-editing * { user-select: none !important; }
    body.is-layout-editing .custom-el-layer { z-index: 20; }
    body.is-layout-editing .col-resize-handle { display: none; }
    body.is-layout-editing [data-block-type] { cursor: move !important; }
    body.is-layout-editing [data-block-type]:hover { outline-color: transparent; }
    .layout-frame {
      position: absolute; pointer-events: none; box-sizing: border-box;
      border: 1px dashed rgba(79,140,255,.55); border-radius: 2px; z-index: 5;
    }
    .layout-frame.is-active, .layout-frame.is-selected { border-color: #4f8cff; background: rgba(79,140,255,.05); }
    .layout-frame-element {
      border: 1.5px solid rgba(5,150,105,.85); border-radius: 3px; z-index: 6;
      background: rgba(16,185,129,.035); box-shadow: 0 0 0 1px rgba(16,185,129,.10);
    }
    .layout-frame-element::before {
      content: attr(data-layout-label);
      position: absolute; left: -1.5px; bottom: 100%; max-width: 190px; overflow: hidden;
      text-overflow: ellipsis; white-space: nowrap; pointer-events: none;
      padding: 1px 5px 2px; border-radius: 3px 3px 0 0;
      background: rgba(5,150,105,.88); color: #fff; font-size: 9px; font-weight: 700; line-height: 1.25;
    }
    .layout-frame-element.is-active, .layout-frame-element.is-selected {
      border-color: #047857; background: rgba(16,185,129,.08);
      box-shadow: 0 0 0 1px rgba(4,120,87,.28), 0 2px 10px rgba(5,150,105,.16);
    }
    .layout-frame-element.is-active::before, .layout-frame-element.is-selected::before { background: #047857; }
    .layout-frame-element.is-locked { border-style: dashed; }
    .layout-frame-element.is-locked::before { background: rgba(100,116,139,.9); }
    .layout-frame-element.is-locked .layout-resize-handle { display: none; }
    body.is-layout-editing .custom-el[data-element-locked="1"] { cursor: default !important; }
    .layout-frame-element .layout-resize-handle.corner { border-color: #059669; }
    .layout-frame-element .layout-resize-handle.corner:hover, .layout-frame-element.is-active .layout-resize-handle.corner { background: #059669; }
    .layout-frame-element .layout-resize-handle.edge::after { background: #059669; }
    .layout-frame.is-overlapping { border-color: #dc2626; background: rgba(220,38,38,.06); }
    body:not(.is-layout-editing) .custom-el-layer .custom-el { pointer-events: none !important; }
    .layout-guide { position: absolute; pointer-events: none; z-index: 40; background: #e11d48; opacity: .9; display: none; }
    .layout-guide.v { top: 0; width: 1px; height: 100%; }
    .layout-guide.h { left: 0; height: 1px; width: 100%; }
    .layout-resize-handle {
      position: absolute; pointer-events: auto; touch-action: none; box-sizing: border-box; z-index: 9;
    }
    .layout-resize-handle.corner {
      width: 10px; height: 10px; border-radius: 2px; background: #fff;
      border: 1.5px solid #4f8cff; box-shadow: 0 1px 4px rgba(15,23,42,.28);
    }
    .layout-resize-handle.corner:hover, .layout-frame.is-active .layout-resize-handle.corner { background: #4f8cff; }
    .layout-resize-handle.corner.nw { left: -5px; top: -5px; cursor: nwse-resize; }
    .layout-resize-handle.corner.ne { right: -5px; top: -5px; cursor: nesw-resize; }
    .layout-resize-handle.corner.se { right: -5px; bottom: -5px; cursor: nwse-resize; }
    .layout-resize-handle.corner.sw { left: -5px; bottom: -5px; cursor: nesw-resize; }
    .layout-resize-handle.edge::after {
      content: ""; position: absolute; border-radius: 2px; background: #4f8cff; opacity: .55;
    }
    .layout-resize-handle.edge:hover::after, .layout-frame.is-active .layout-resize-handle.edge::after { opacity: 1; }
    .layout-resize-handle.edge.n { left: 12px; right: 12px; top: -4px; height: 8px; cursor: ns-resize; }
    .layout-resize-handle.edge.n::after { left: 35%; right: 35%; top: 3px; height: 2px; }
    .layout-resize-handle.edge.s { left: 12px; right: 12px; bottom: -4px; height: 8px; cursor: ns-resize; }
    .layout-resize-handle.edge.s::after { left: 35%; right: 35%; bottom: 3px; height: 2px; }
    .layout-resize-handle.edge.w { top: 12px; bottom: 12px; left: -4px; width: 8px; cursor: ew-resize; }
    .layout-resize-handle.edge.w::after { top: 35%; bottom: 35%; left: 3px; width: 2px; }
    .layout-resize-handle.edge.e { top: 12px; bottom: 12px; right: -4px; width: 8px; cursor: ew-resize; }
    .layout-resize-handle.edge.e::after { top: 35%; bottom: 35%; right: 3px; width: 2px; }
    .viewport {
      padding: 10px 10px 76px !important;
      gap: 5px !important;
      align-items: flex-start !important;
    }
    .viewport > * { margin-left: auto !important; margin-right: auto !important; }
    body.is-pan-ready, body.is-pan-ready *, body.is-layout-editing body.is-pan-ready *, body.is-calibrating body.is-pan-ready * { cursor: grab !important; user-select: none !important; }
    body.is-panning, body.is-panning *, body.is-layout-editing body.is-panning *, body.is-calibrating body.is-panning * { cursor: grabbing !important; user-select: none !important; }
  `;
  doc.head.appendChild(style);

  // A4 二维排版：明细行超出当前区块框高时，把剩余行拆到后续整页预览，并在超框区块上给出提示。
  // 切换编辑页码时会在同一 iframe 文档上重跑本函数，分页结构只构建一次，避免重复克隆续页。
  if (!doc.documentElement.dataset.novaPaginated) {
    paginateA4Preview(doc);
    doc.documentElement.dataset.novaPaginated = "1";
  }
  previewPageCount.value = Math.max(1, doc.querySelectorAll(".page-wrap[data-page-wrap]").length);
  previewEditPage.value = clampPreviewEditPage(previewEditPage.value);
  fitPositionedBlocks(doc);
  refreshPreviewOverflow(doc);

  const onWheel = (e) => {
    if (!e.ctrlKey && !e.metaKey) return;
    e.preventDefault();
    stepZoom(e.deltaY < 0 ? ZOOM_STEP : -ZOOM_STEP);
  };

  // ── 画布平移：手形工具 / 空格临时平移 / 中键拖动 ──────────────────────
  let panState = null;
  const panRoot = doc.scrollingElement || doc.documentElement;
  const isPanGesture = (e) =>
    Boolean(e) && (panMode.value || spaceHeld.value || e.button === 1);
  const onPanPointerMove = (e) => {
    if (!panState) return;
    if (e.pointerId !== undefined && panState.pointerId !== undefined && e.pointerId !== panState.pointerId) return;
    e.preventDefault();
    const dx = e.clientX - panState.x;
    const dy = e.clientY - panState.y;
    panRoot.scrollLeft = Math.max(0, panState.left - dx);
    panRoot.scrollTop = Math.max(0, panState.top - dy);
  };
  const onPanPointerUp = (e) => {
    if (!panState) return;
    e?.preventDefault?.();
    panState = null;
    doc.body.classList.remove("is-panning");
    syncPanCursor();
    doc.removeEventListener("pointermove", onPanPointerMove, true);
    doc.removeEventListener("pointerup", onPanPointerUp, true);
    doc.removeEventListener("pointercancel", onPanPointerUp, true);
  };
  const onPanPointerDown = (e) => {
    if (!isPanGesture(e)) return;
    if (e.pointerType === "mouse" && e.button !== 0 && e.button !== 1) return;
    e.preventDefault();
    e.stopPropagation();
    panState = {
      x: e.clientX,
      y: e.clientY,
      left: panRoot.scrollLeft || 0,
      top: panRoot.scrollTop || 0,
      pointerId: e.pointerId,
    };
    doc.body.classList.remove("is-pan-ready");
    doc.body.classList.add("is-panning");
    doc.addEventListener("pointermove", onPanPointerMove, true);
    doc.addEventListener("pointerup", onPanPointerUp, true);
    doc.addEventListener("pointercancel", onPanPointerUp, true);
  };

  doc.addEventListener("pointerdown", onPanPointerDown, true);
  doc.addEventListener("keydown", onHistoryKeydown);
  doc.addEventListener("keydown", onElementKeydown);
  doc.addEventListener("keydown", onPanKeyDown);
  doc.addEventListener("keydown", onShortcutsKeydown);
  doc.addEventListener("keyup", onPanKeyUp);
  doc.addEventListener("wheel", onWheel, { passive: false });
  applyPreviewZoom();
  if (!autoFitAttempted.value && current.value?.renderer === "pdf") {
    autoFitAttempted.value = true;
    fitPreviewToWidth(false);
  }

  const previewEnv = { ...ctx, doc, blocks };
  const blockInteractions = setupPreviewBlockInteractions(previewEnv);
  const freeLayoutCleanup = setupPreviewFreeLayout(previewEnv);

  bindPreviewScroll(doc);
  previewCleanup = () => {
    try {
      freeLayoutCleanup?.();
      blockInteractions.cleanup();
      doc.removeEventListener("pointerdown", onPanPointerDown, true);
      doc.removeEventListener("pointermove", onPanPointerMove, true);
      doc.removeEventListener("pointerup", onPanPointerUp, true);
      doc.removeEventListener("pointercancel", onPanPointerUp, true);
      doc.removeEventListener("keydown", onHistoryKeydown);
      doc.removeEventListener("keydown", onElementKeydown);
      doc.removeEventListener("keydown", onPanKeyDown);
      doc.removeEventListener("keydown", onShortcutsKeydown);
      doc.removeEventListener("keyup", onPanKeyUp);
      doc.removeEventListener("wheel", onWheel);
      cleanupPreviewScroll?.();
      doc.body.classList.remove("is-panning", "is-pan-ready");
      style.remove();
    } catch {
      /* iframe 已销毁 */
    }
  };
  }

  return {
    onPreviewLoad,
    cleanupPreview,
  };
}
