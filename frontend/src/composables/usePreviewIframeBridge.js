import { localize } from "./useI18n";
import { allocateColumnWidths, dragColumnWidths } from "../utils/print/columnResize";
import { ZOOM_STEP } from "./usePreviewViewport";
import { fitPositionedBlocks, readColumnPercents } from "../utils/print/previewDom";

/**
 * Attaches all same-origin preview iframe interactions (block drag/reorder,
 * column resizing, free-layout dragging/resizing/snapping, element editing,
 * calibration dragging, and keyboard forwarding) and manages listener cleanup.
 */
export function createPreviewIframeBridge(ctx) {
  const {
    A4_LAYOUT_BLOCKS,
    LABEL_LAYOUT_BLOCKS,
    a4BoxesComplete,
    activateElementLayout,
    setApplyElementNudgeDom,
    applyPreviewZoom,
    autoFitAttempted,
    bindPreviewScroll,
    captureA4LayoutPositions,
    captureLabelLayoutPositions,
    clampPreviewEditPage,
    cleanupPreviewScroll,
    clearElementSelection,
    current,
    currentCalibration,
    draft,
    elementBoundsFor,
    elementLabel,
    elementList,
    ensureCalibrationMetaBlock,
    fitPreviewToWidth,
    focusBlock,
    formatCalibration,
    frozenPreviewHtml,
    invalidatePreview,
    isA4LayoutTarget,
    isCalibrationActive,
    isElementLocked,
    isLabelLayoutTarget,
    isLayoutActive,
    layoutBox,
    layoutOverlap,
    layoutPositions,
    meta,
    onElementKeydown,
    onHistoryKeydown,
    onPanKeyDown,
    onPanKeyUp,
    onShortcutsKeydown,
    paginateA4Preview,
    panMode,
    previewEditPage,
    previewFrame,
    previewHtml,
    previewOverflow,
    previewOverflowBlockTypes,
    previewPageCount,
    refreshPreviewOverflow,
    reorderByType,
    restoreLayoutBlock,
    roundLayoutHalf,
    saveA4LayoutBox,
    saveLabelLayoutBox,
    selectElement,
    selectedElementId,
    selectedElementIds,
    selectedLayoutBlock,
    setCalibrationOffsets,
    setElementSelection,
    snapCalibration,
    spaceHeld,
    stepZoom,
    setSyncLayoutSelection,
    syncPanCursor,
    toggleElementSelection,
  } = ctx;

  let previewCleanup = null;
  let syncLayoutSelection = null;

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

  let type = "";
  let moved = false;
  let startY = 0;
  let dropEl = null;
  let dropBelow = false;

  const clearMarks = () => {
    for (const el of blocks) el.classList.remove("is-dragging", "drop-above", "drop-below");
  };
  const reset = () => {
    clearMarks();
    doc.removeEventListener("pointermove", onMove);
    doc.removeEventListener("pointerup", onUp);
    type = "";
    moved = false;
    dropEl = null;
    dropBelow = false;
  };
  const targetAt = (y) => {
    let best = null;
    let bestDist = 96;
    for (const el of blocks) {
      if (el.getAttribute("data-block-type") === type) continue;
      const rect = el.getBoundingClientRect();
      if (y >= rect.top && y <= rect.bottom) return { el, below: y > rect.top + rect.height / 2 };
      const dist = y < rect.top ? rect.top - y : y - rect.bottom;
      if (dist < bestDist) {
        bestDist = dist;
        best = { el, below: y > rect.top + rect.height / 2 };
      }
    }
    return best;
  };
  const onMove = (e) => {
    if (!type) return;
    if (Math.abs(e.clientY - startY) > 4) moved = true;
    for (const el of blocks) el.classList.remove("drop-above", "drop-below");
    const hit = targetAt(e.clientY);
    if (!hit) {
      dropEl = null;
      return;
    }
    dropBelow = hit.below;
    hit.el.classList.add(dropBelow ? "drop-below" : "drop-above");
    dropEl = hit.el;
  };
  const onUp = () => {
    const fromType = type;
    const targetType = dropEl?.getAttribute("data-block-type") || "";
    const below = dropBelow;
    const wasMoved = moved;
    reset();
    if (!fromType) return;
    if (!wasMoved) {
      focusBlock(fromType);
      return;
    }
    if (targetType && targetType !== fromType) reorderByType(fromType, targetType, below);
  };
  const onPointerDown = (e) => {
    if (e.button !== 0) return;
    if (isCalibrationActive.value) return;
    if (isLayoutActive.value) return;
    if (e.target?.closest?.(".col-resize-handle")) return;
    const el = e.target?.closest?.("[data-block-type]");
    if (!el) return;
    type = el.getAttribute("data-block-type") || "";
    startY = e.clientY;
    moved = false;
    el.classList.add("is-dragging");
    doc.addEventListener("pointermove", onMove);
    doc.addEventListener("pointerup", onUp);
    e.preventDefault();
  };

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
  doc.addEventListener("pointerdown", onPointerDown);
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

  // ── 纸面列宽拖拽（PDF 表格） ──────────────────────────────────────────
  const handles = [];
  let resizeTip = null;
  let activeColCleanup = null;
  let lastHandleTap = { key: "", at: 0 };
  const itemsBlock = draft.value?.blocks?.find((b) => b && b.type === "items");
  const table = doc.querySelector('[data-block-type="items"] table.data');
  const entries = Array.isArray(itemsBlock?.options?.columns) ? itemsBlock.options.columns : [];
  const entryByKey = new Map(
    entries.filter((entry) => entry && typeof entry.key === "string").map((entry) => [entry.key, entry]),
  );
  const ths = table ? Array.from(table.querySelectorAll("thead th")) : [];
  const colEls = table ? Array.from(table.querySelectorAll("colgroup col")) : [];
  const canResize =
    table &&
    ths.length >= 2 &&
    ths.length === colEls.length &&
    ths.every((th) => th?.dataset?.colKey && entryByKey.has(th.dataset.colKey));

  if (canResize && !isCalibrationActive.value && !isLayoutActive.value) {
    const win = doc.defaultView || doc;
    const showTip = (clientX, clientY, text) => {
      if (!resizeTip) {
        resizeTip = doc.createElement("div");
        resizeTip.className = "col-resize-tip";
        doc.body.appendChild(resizeTip);
      }
      resizeTip.textContent = text;
      resizeTip.style.display = "block";
      const maxLeft = Math.max(8, (doc.documentElement.clientWidth || 800) - 70);
      resizeTip.style.left = `${Math.min(maxLeft, Math.max(8, clientX + 12))}px`;
      resizeTip.style.top = `${Math.max(8, clientY - 30)}px`;
    };
    const hideTip = () => {
      if (resizeTip) resizeTip.style.display = "none";
    };
    const resetAdjacent = (leftIdx) => {
      const leftKey = ths[leftIdx]?.dataset?.colKey;
      const rightKey = ths[leftIdx + 1]?.dataset?.colKey;
      const leftEntry = entryByKey.get(leftKey);
      const rightEntry = entryByKey.get(rightKey);
      if (leftEntry) leftEntry.width = 0;
      if (rightEntry) rightEntry.width = 0;
    };
    ths.forEach((th, index) => {
      if (index >= ths.length - 1) return;
      const handle = doc.createElement("span");
      handle.className = "col-resize-handle";
      handle.dataset.colResize = th.dataset.colKey;
      handle.title = localize("Arrastrar para ajustar ancho · doble clic = restablecer automático");
      th.appendChild(handle);
      handles.push(handle);

      const onColPointerDown = (e) => {
        if (e.button !== 0) return;
        e.preventDefault();
        e.stopPropagation();
        const key = th.dataset.colKey;
        const now = Date.now();
        const isDouble = lastHandleTap.key === key && now - lastHandleTap.at < 350;
        if (isDouble) {
          lastHandleTap = { key: "", at: 0 };
          resetAdjacent(index);
          return;
        }
        lastHandleTap = { key, at: now };

        const basePcts = readColumnPercents(colEls);
        if (basePcts.length !== colEls.length) return;
        const startX = e.clientX;
        const tableWidth = table.getBoundingClientRect().width || 1;
        let active = false;
        let currentPcts = [...basePcts];

        const finish = () => {
          win.removeEventListener("pointermove", move);
          win.removeEventListener("pointerup", finish);
          win.removeEventListener("pointercancel", finish);
          win.removeEventListener("blur", finish);
          try {
            handle.releasePointerCapture?.(e.pointerId);
          } catch {
            /* 忽略 */
          }
          doc.body.classList.remove("is-col-resizing");
          hideTip();
          activeColCleanup = null;
          if (active) {
            active = false;
            invalidatePreview();
          }
        };
        const move = (ev) => {
          const dx = ev.clientX - startX;
          if (!active && Math.abs(dx) < 2) return;
          if (!active) {
            active = true;
            frozenPreviewHtml.value = previewHtml.value;
            doc.body.classList.add("is-col-resizing");
            try {
              handle.setPointerCapture?.(ev.pointerId);
            } catch {
              /* 忽略 */
            }
          }
          const deltaPct = (dx / tableWidth) * 100;
          currentPcts = dragColumnWidths(basePcts, index, deltaPct);
          colEls[index].style.width = `${currentPcts[index].toFixed(2)}%`;
          colEls[index + 1].style.width = `${currentPcts[index + 1].toFixed(2)}%`;
          const widths = allocateColumnWidths(currentPcts);
          for (let j = 0; j < ths.length; j += 1) {
            const entry = entryByKey.get(ths[j].dataset.colKey);
            if (entry) entry.width = widths[j];
          }
          showTip(ev.clientX, ev.clientY, `${currentPcts[index].toFixed(1)}%`);
        };
        activeColCleanup = () => {
          win.removeEventListener("pointermove", move);
          win.removeEventListener("pointerup", finish);
          win.removeEventListener("pointercancel", finish);
          win.removeEventListener("blur", finish);
          doc.body.classList.remove("is-col-resizing");
          hideTip();
          if (active) {
            active = false;
            invalidatePreview();
          }
        };
        win.addEventListener("pointermove", move);
        win.addEventListener("pointerup", finish);
        win.addEventListener("pointercancel", finish);
        win.addEventListener("blur", finish);
      };
      handle.addEventListener("pointerdown", onColPointerDown);
    });
  }

  // ── 预印纸可视化位置校准：纸面直拖 + 双击居中 ──────────────────────
  let activeCalibrationCleanup = null;
  if (isCalibrationActive.value) {
    const sheet = doc.querySelector(".sheet");
    const printLayer = doc.querySelector(".print-layer");
    if (sheet && printLayer) {
      const win = doc.defaultView || doc;
      doc.body.classList.add("is-calibrating");
      printLayer.title = localize("Arrastre para mover · doble clic = centrar");
      let calibrationTip = null;
      let activeCal = null;
      let lastCalTap = { at: 0, x: 0, y: 0 };

      const showCalTip = (clientX, clientY, text) => {
        if (!calibrationTip) {
          calibrationTip = doc.createElement("div");
          calibrationTip.className = "col-resize-tip";
          doc.body.appendChild(calibrationTip);
        }
        calibrationTip.textContent = text;
        calibrationTip.style.display = "block";
        const maxLeft = Math.max(8, (doc.documentElement.clientWidth || 800) - 150);
        calibrationTip.style.left = `${Math.min(maxLeft, Math.max(8, clientX + 12))}px`;
        calibrationTip.style.top = `${Math.max(8, clientY - 30)}px`;
      };
      const hideCalTip = () => {
        if (calibrationTip) calibrationTip.style.display = "none";
      };

      const onCalPointerDown = (e) => {
        if (e.button !== 0) return;
        e.preventDefault();
        e.stopPropagation();
        const now = Date.now();
        if (now - lastCalTap.at < 350 && Math.hypot(e.clientX - lastCalTap.x, e.clientY - lastCalTap.y) < 6) {
          lastCalTap = { at: 0, x: 0, y: 0 };
          hideCalTip();
          setCalibrationOffsets(0, 0);
          printLayer.style.transform = "translate(0mm, 0mm)";
          invalidatePreview();
          return;
        }
        lastCalTap = { at: now, x: e.clientX, y: e.clientY };
        const meta = ensureCalibrationMetaBlock();
        if (!meta) return;
        const startX = e.clientX;
        const startY = e.clientY;
        const baseX = currentCalibration("offset_x_mm");
        const baseY = currentCalibration("offset_y_mm");
        const sheetRect = sheet.getBoundingClientRect();
        const mmPerClientPx = 210 / (sheetRect.width || 1);
        let active = false;

        const finish = () => {
          win.removeEventListener("pointermove", move);
          win.removeEventListener("pointerup", finish);
          win.removeEventListener("pointercancel", finish);
          win.removeEventListener("blur", finish);
          doc.body.classList.remove("is-calibrating-drag");
          hideCalTip();
          activeCal = null;
          if (active) {
            active = false;
            invalidatePreview();
          }
        };
        const move = (ev) => {
          const dx = ev.clientX - startX;
          const dy = ev.clientY - startY;
          if (!active && Math.hypot(dx, dy) < 2) return;
          if (!active) {
            active = true;
            frozenPreviewHtml.value = previewHtml.value;
            doc.body.classList.add("is-calibrating-drag");
          }
          const nextX = snapCalibration(baseX + dx * mmPerClientPx);
          const nextY = snapCalibration(baseY + dy * mmPerClientPx);
          setCalibrationOffsets(nextX, nextY);
          printLayer.style.transform = `translate(${nextX}mm, ${nextY}mm)`;
          showCalTip(ev.clientX, ev.clientY, `X ${formatCalibration(nextX)} · Y ${formatCalibration(nextY)} mm`);
        };
        activeCal = () => {
          win.removeEventListener("pointermove", move);
          win.removeEventListener("pointerup", finish);
          win.removeEventListener("pointercancel", finish);
          win.removeEventListener("blur", finish);
          doc.body.classList.remove("is-calibrating-drag");
          hideCalTip();
          if (active) {
            active = false;
            invalidatePreview();
          }
        };
        win.addEventListener("pointermove", move);
        win.addEventListener("pointerup", finish);
        win.addEventListener("pointercancel", finish);
        win.addEventListener("blur", finish);
      };

      doc.addEventListener("pointerdown", onCalPointerDown);
      activeCalibrationCleanup = () => {
        try {
          activeCal?.();
          activeCal = null;
          printLayer.style.transform = "";
          calibrationTip?.remove();
          calibrationTip = null;
          doc.body.classList.remove("is-calibrating", "is-calibrating-drag");
          doc.removeEventListener("pointerdown", onCalPointerDown);
        } catch {
          /* iframe 已销毁 */
        }
      };
    }
  }

  // ── A4 / 标签自由排版：纸面 2D 拖动 + 八向缩放 + 吸附/重叠提示 + 双击还原 ──
  let activeLayoutCleanup = null;
  if (isLayoutActive.value) {
    const win = doc.defaultView || doc;
    const isLabel = isLabelLayoutTarget.value;
    const allowedBlocks = isLabel ? LABEL_LAYOUT_BLOCKS : A4_LAYOUT_BLOCKS;
    const firstCanvasEl = isLabel ? null : doc.querySelector(".pdf-canvas");
    let canvasEl = firstCanvasEl;
    let activeEditPage = 1;
    if (!isLabel && previewEditPage.value > 1) {
      const pageCanvas = doc.querySelector(`.page-wrap[data-page-wrap="${previewEditPage.value}"] .pdf-canvas.positioned`);
      if (pageCanvas) {
        canvasEl = pageCanvas;
        activeEditPage = previewEditPage.value;
      } else {
        previewEditPage.value = 1;
      }
    }
    const onFirstEditPage = isLabel || activeEditPage === 1;
    const targetEls = onFirstEditPage ? blocks.filter((el) => allowedBlocks.includes(el.getAttribute("data-block-type") || "")) : [];
    const labelEl = isLabel ? doc.querySelector(".label") : null;
    const ready = isLabel
      ? Boolean(labelEl?.classList.contains("positioned"))
      : Boolean(canvasEl?.classList.contains("positioned"));
    const hasRootElements = !isLabel && Boolean(draft.value?.elements?.some((el) => el && typeof el === "object" && el.enabled !== false && !el.parent_id));
    if ((targetEls.length || hasRootElements) && ready) {
      doc.body.classList.add("is-layout-editing");
      const labelRect = labelEl ? labelEl.getBoundingClientRect() : { width: 1, height: 1 };
      const canvasRect = canvasEl ? canvasEl.getBoundingClientRect() : { width: 1, height: 1 };
      const paperSize = draft.value?.paper_size || {};
      const paperW = isLabel ? Math.max(5, Number(paperSize.width_mm) || 40) : 0;
      const paperH = isLabel ? Math.max(5, Number(paperSize.height_mm) || 60) : 0;
      const a4ContentWidthMm = isLabel
        ? 0
        : Math.max(40, Number(canvasEl?.getAttribute?.("data-content-w-mm")) || 178);
      const a4ContentHeightMm = isLabel
        ? 0
        : Math.max(40, Number(canvasEl?.getAttribute?.("data-content-h-mm")) || 247);
      const mmPerPx = isLabel
        ? paperW / Math.max(1, labelRect.width || 1)
        : a4ContentWidthMm / Math.max(1, canvasRect.width || 1);
      const minSizeFor = (type) => {
        if (isLabel) return { w: 5, h: 3 };
        return { w: 12, h: type === "items" ? 15 : 5 };
      };

      const elByType = new Map();
      const frameByType = new Map();
      const boxByType = new Map();
      const elementDomByKey = new Map();
      const elementScopeByKey = new Map();
      const layoutFrames = [];
      let marqueeEl = null;
      let layoutTip = null;
      let activeLayout = null;
      let guideV = null;
      let guideH = null;
      let lastLayoutTap = { type: "", at: 0, x: 0, y: 0 };

      const showLayoutTip = (clientX, clientY, text) => {
        if (!layoutTip) {
          layoutTip = doc.createElement("div");
          layoutTip.className = "col-resize-tip";
          doc.body.appendChild(layoutTip);
        }
        layoutTip.textContent = text;
        layoutTip.style.display = "block";
        const maxLeft = Math.max(8, (doc.documentElement.clientWidth || 800) - 170);
        layoutTip.style.left = `${Math.min(maxLeft, Math.max(8, clientX + 12))}px`;
        layoutTip.style.top = `${Math.max(8, clientY - 30)}px`;
      };
      const hideLayoutTip = () => {
        if (layoutTip) layoutTip.style.display = "none";
      };

      const frameStyleFor = (box) =>
        `left:${box.x}mm;top:${box.y}mm;width:${box.w}mm;height:${box.h}mm;`;

      const applyBlockDom = (type, box) => {
        const el = elByType.get(type);
        if (!el) return;
        el.style.left = `${box.x}mm`;
        el.style.top = `${box.y}mm`;
        el.style.width = `${box.w}mm`;
        el.style.height = `${box.h}mm`;
        if (!isLabel) el.style.marginLeft = "";
        const frame = frameByType.get(type);
        if (frame) frame.setAttribute("style", frameStyleFor(box));
        boxByType.set(type, { ...box });
        fitPositionedBlocks(doc);
        refreshPreviewOverflow(doc);
      };

      const overlapSetFor = () => {
        const overlapping = new Set();
        if (isLabel) return overlapping;
        const entries = Array.from(boxByType.entries()).filter(([key]) => !String(key).startsWith("el:"));
        for (let i = 0; i < entries.length; i += 1) {
          const [ta, a] = entries[i];
          for (let j = i + 1; j < entries.length; j += 1) {
            const [tb, b] = entries[j];
            const overlapX = a.x < b.x + b.w - 0.5 && a.x + a.w - 0.5 > b.x;
            const overlapY = a.y < b.y + b.h - 0.5 && a.y + a.h - 0.5 > b.y;
            if (overlapX && overlapY) {
              overlapping.add(ta);
              overlapping.add(tb);
            }
          }
        }
        return overlapping;
      };

      const updateOverlap = () => {
        const overlapping = overlapSetFor();
        for (const [type, frame] of frameByType) {
          frame.classList.toggle("is-overlapping", overlapping.has(type));
        }
        layoutOverlap.value = overlapping.size;
        return overlapping;
      };

      const hideGuides = () => {
        if (guideV) guideV.style.display = "none";
        if (guideH) guideH.style.display = "none";
      };
      const showGuides = (vx, hy) => {
        if (guideV) {
          if (vx == null) guideV.style.display = "none";
          else {
            guideV.style.display = "block";
            guideV.style.left = `${vx}mm`;
          }
        }
        if (guideH) {
          if (hy == null) guideH.style.display = "none";
          else {
            guideH.style.display = "block";
            guideH.style.top = `${hy}mm`;
          }
        }
      };
      const snapAxis = (anchors, targets, threshold = 2) => {
        let best = null;
        for (const anchor of anchors) {
          for (const target of targets) {
            const delta = target - anchor;
            if (Math.abs(delta) <= threshold && (!best || Math.abs(delta) < Math.abs(best.delta))) {
              best = { delta, target };
            }
          }
        }
        return best;
      };
      const snapTargetsFor = (excludeType, scopeId = "__page__") => {
        const exclude = new Set(Array.isArray(excludeType) ? excludeType : [excludeType]);
        let boundsW = a4ContentWidthMm;
        let boundsH = a4ContentHeightMm;
        if (scopeId && scopeId !== "__page__") {
          const parentEl = elementList.value.find((item) => item && item.id === scopeId);
          const b = elementBoundsFor(parentEl);
          boundsW = b.w;
          boundsH = b.h;
        }
        const xs = [0, boundsW / 2, boundsW];
        const ys = [0, boundsH / 2, boundsH];
        for (const [t, b] of boxByType) {
          if (exclude.has(t)) continue;
          if ((elementScopeByKey.get(t) || "__page__") !== scopeId) continue;
          xs.push(b.x, b.x + b.w / 2, b.x + b.w);
          ys.push(b.y, b.y + b.h / 2, b.y + b.h);
        }
        return { xs, ys };
      };

      for (const el of targetEls) {
        const type = el.getAttribute("data-block-type") || "";
        if (!type) continue;
        elByType.set(type, el);
        const raw = layoutBox(type) || {};
        const min = minSizeFor(type);
        let box;
        if (isLabel) {
          box = {
            x: Math.max(0, Number(raw.x_mm) || 0),
            y: Math.max(0, Number(raw.y_mm) || 0),
            w: Math.max(min.w, Number(raw.w_mm) || min.w),
            h: Math.max(min.h, Number(raw.h_mm) || min.h),
          };
        } else {
          box = {
            x: Math.max(0, Number(raw.x_mm) || 0),
            y: Math.max(0, Number(raw.y_mm) || 0),
            w: Math.max(min.w, Number(raw.w_mm) || a4ContentWidthMm),
            h: Math.max(min.h, Number(raw.h_mm) || min.h),
          };
          box.w = Math.max(min.w, Math.min(box.w, a4ContentWidthMm));
          box.h = Math.max(min.h, Math.min(box.h, a4ContentHeightMm));
          box.x = Math.max(0, Math.min(box.x, Math.max(0, a4ContentWidthMm - box.w)));
          box.y = Math.max(0, Math.min(box.y, Math.max(0, a4ContentHeightMm - box.h)));
        }
        boxByType.set(type, box);
        const frame = doc.createElement("div");
        frame.className = "layout-frame";
        frame.setAttribute("data-layout-frame", type);
        frame.setAttribute("style", frameStyleFor(box));
        const resizeDirs = [
          ["nw", "corner nw"], ["ne", "corner ne"], ["se", "corner se"], ["sw", "corner sw"],
          ["n", "edge n"], ["s", "edge s"], ["e", "edge e"], ["w", "edge w"],
        ];
        for (const [dir, cls] of resizeDirs) {
          const handle = doc.createElement("span");
          handle.className = `layout-resize-handle ${cls}`;
          handle.dataset.layoutResize = type;
          handle.dataset.layoutDir = dir;
          handle.title = localize("Arrastrar para cambiar tamaño · doble clic = restablecer");
          frame.appendChild(handle);
        }
        (isLabel ? labelEl : canvasEl).appendChild(frame);
        frameByType.set(type, frame);
        layoutFrames.push(frame);
        if (!isLabel) applyBlockDom(type, box);
      }

      if (!isLabel && canvasEl) {
        const allElementDom = Array.from(canvasEl.querySelectorAll(".custom-el[data-element-id]"));
        const findRootDom = (id) =>
          allElementDom.find((node) => node.getAttribute("data-element-id") === id && !node.dataset.elementParent) || null;
        const findChildDom = (parentDom, id) =>
          Array.from(parentDom.querySelectorAll(".custom-el[data-element-id]")).find(
            (node) => node.getAttribute("data-element-id") === id && node.dataset.elementParent,
          ) || null;
        const selectedIds = new Set(
          selectedElementIds.value.length ? selectedElementIds.value : selectedElementId.value ? [selectedElementId.value] : [],
        );
        const resizeDirs = [
          ["nw", "corner nw"], ["ne", "corner ne"], ["se", "corner se"], ["sw", "corner sw"],
          ["n", "edge n"], ["s", "edge s"], ["e", "edge e"], ["w", "edge w"],
        ];
        const createElementFrame = (el, key, box, parentDom, locked) => {
          const frame = doc.createElement("div");
          frame.className = `layout-frame layout-frame-element${locked ? " is-locked" : ""}`;
          frame.setAttribute("data-layout-frame", key);
          frame.setAttribute("data-layout-element-frame", el.id);
          frame.setAttribute("data-layout-label", locked ? `${elementLabel(el)} · ${localize("Bloqueado")}` : elementLabel(el));
          frame.setAttribute("style", frameStyleFor(box));
          if (selectedIds.has(el.id)) frame.classList.add("is-selected");
          if (!locked) {
            for (const [dir, cls] of resizeDirs) {
              const handle = doc.createElement("span");
              handle.className = `layout-resize-handle ${cls}`;
              handle.dataset.layoutResize = key;
              handle.dataset.layoutDir = dir;
              handle.title = localize("Arrastrar para cambiar tamaño · doble clic = restablecer");
              frame.appendChild(handle);
            }
          }
          parentDom.appendChild(frame);
          frameByType.set(key, frame);
          layoutFrames.push(frame);
        };
        const customLayerEl = canvasEl.querySelector(".custom-el-layer");
        const rootElements = (draft.value?.elements || []).filter(
          (el) => el && typeof el === "object" && el.enabled !== false && !el.parent_id && el.id,
        );
        for (const el of rootElements) {
          const dom = findRootDom(el.id);
          if (!dom) continue;
          const key = `el:${el.id}`;
          const box = {
            x: Math.max(0, Number(el.x_mm) || 0),
            y: Math.max(0, Number(el.y_mm) || 0),
            w: Math.max(1, Number(el.w_mm) || 1),
            h: Math.max(0.5, Number(el.h_mm) || 0.5),
          };
          box.w = Math.max(1, Math.min(box.w, a4ContentWidthMm));
          box.h = Math.max(0.5, Math.min(box.h, a4ContentHeightMm));
          box.x = Math.max(0, Math.min(box.x, Math.max(0, a4ContentWidthMm - box.w)));
          box.y = Math.max(0, Math.min(box.y, Math.max(0, a4ContentHeightMm - box.h)));
          elementDomByKey.set(key, dom);
          boxByType.set(key, box);
          elementScopeByKey.set(key, "__page__");
          // 根元素帧挂在自由元素层内，确保与子元素一起高于区块边框与缩放手柄。
          createElementFrame(el, key, box, customLayerEl || canvasEl, isElementLocked(el));
          // 自由容器的子元素：frame 挂到 .custom-el-body 内，坐标使用容器内部 mm 空间。
          if (el.type === "group" && (el.group_layout || "free") === "free") {
            const bounds = elementBoundsFor(el);
            const childElements = (draft.value?.elements || []).filter(
              (item) => item && item.parent_id === el.id && item.enabled !== false && item.id,
            );
            for (const child of childElements) {
              const childDom = findChildDom(dom, child.id);
              if (!childDom || !childDom.parentElement) continue;
              const childKey = `el:${child.id}`;
              const cbox = {
                x: Math.max(0, Number(child.x_mm) || 0),
                y: Math.max(0, Number(child.y_mm) || 0),
                w: Math.max(1, Number(child.w_mm) || 1),
                h: Math.max(0.5, Number(child.h_mm) || 0.5),
              };
              cbox.w = Math.max(1, Math.min(cbox.w, bounds.w));
              cbox.h = Math.max(0.5, Math.min(cbox.h, bounds.h));
              cbox.x = Math.max(0, Math.min(cbox.x, Math.max(0, bounds.w - cbox.w)));
              cbox.y = Math.max(0, Math.min(cbox.y, Math.max(0, bounds.h - cbox.h)));
              elementDomByKey.set(childKey, childDom);
              boxByType.set(childKey, cbox);
              elementScopeByKey.set(childKey, el.id);
              createElementFrame(child, childKey, cbox, childDom.parentElement, isElementLocked(child));
            }
          }
        }
        guideV = doc.createElement("div");
        guideV.className = "layout-guide v";
        guideV.setAttribute("data-layout-guide", "v");
        guideH = doc.createElement("div");
        guideH.className = "layout-guide h";
        guideH.setAttribute("data-layout-guide", "h");
        canvasEl.appendChild(guideV);
        canvasEl.appendChild(guideH);
        marqueeEl = doc.createElement("div");
        marqueeEl.className = "layout-marquee";
        marqueeEl.style.cssText =
          "position:absolute;display:none;border:1px dashed #2563eb;background:rgba(37,99,235,0.08);z-index:41;pointer-events:none;box-sizing:border-box;";
        canvasEl.appendChild(marqueeEl);
        layoutFrames.push(guideV, guideH, marqueeEl);
        updateOverlap();
      }

      const syncSelectionDom = (ids) => {
        const active = new Set((ids || []).map((id) => `el:${id}`));
        for (const [k, f] of frameByType) {
          if (k.startsWith("el:")) f.classList.toggle("is-selected", active.has(k));
          else if (active.size) f.classList.remove("is-selected");
        }
      };
      syncLayoutSelection = syncSelectionDom;
      setSyncLayoutSelection(syncSelectionDom);
      setApplyElementNudgeDom((moves) => {
        for (const move of moves) {
          const key = `el:${move.el.id}`;
          const box = { x: move.x, y: move.y, w: move.w, h: move.h };
          const dom = elementDomByKey.get(key);
          if (dom) {
            dom.style.left = `${box.x}mm`;
            dom.style.top = `${box.y}mm`;
          }
          const frame = frameByType.get(key);
          if (frame) frame.setAttribute("style", frameStyleFor(box));
          if (boxByType.has(key)) boxByType.set(key, { ...box });
        }
        updateOverlap();
      });

      const startMarquee = (startEvent) => {
        if (!marqueeEl || !canvasEl) return;
        const rect = canvasEl.getBoundingClientRect();
        const additive = Boolean(startEvent.shiftKey || startEvent.metaKey || startEvent.ctrlKey);
        const baseIds = additive ? [...selectedElementIds.value] : [];
        const clampX = (px) => Math.max(0, Math.min(a4ContentWidthMm, (px - rect.left) * mmPerPx));
        const clampY = (px) => Math.max(0, Math.min(a4ContentHeightMm, (px - rect.top) * mmPerPx));
        const startX = clampX(startEvent.clientX);
        const startY = clampY(startEvent.clientY);
        let active = false;
        const boxEl = marqueeEl;
        const move = (ev) => {
          const cx = clampX(ev.clientX);
          const cy = clampY(ev.clientY);
          if (!active && Math.hypot(ev.clientX - startEvent.clientX, ev.clientY - startEvent.clientY) < 3) return;
          active = true;
          doc.body.classList.add("is-layout-dragging");
          hideGuides();
          boxEl.style.display = "block";
          boxEl.style.left = `${Math.min(startX, cx)}mm`;
          boxEl.style.top = `${Math.min(startY, cy)}mm`;
          boxEl.style.width = `${Math.abs(cx - startX)}mm`;
          boxEl.style.height = `${Math.abs(cy - startY)}mm`;
        };
        const finish = (ev) => {
          win.removeEventListener("pointermove", move);
          win.removeEventListener("pointerup", finish);
          win.removeEventListener("pointercancel", finish);
          win.removeEventListener("blur", finish);
          boxEl.style.display = "none";
          doc.body.classList.remove("is-layout-dragging");
          if (!active) {
            if (!additive) {
              selectedLayoutBlock.value = "";
              clearElementSelection();
            }
            return;
          }
          active = false;
          if (!ev || typeof ev.clientX !== "number" || typeof ev.clientY !== "number") return;
          const endX = clampX(ev.clientX);
          const endY = clampY(ev.clientY);
          const mx1 = Math.min(startX, endX);
          const my1 = Math.min(startY, endY);
          const mx2 = Math.max(startX, endX);
          const my2 = Math.max(startY, endY);
          if (mx2 - mx1 < 1 && my2 - my1 < 1) return;
          const hits = [];
          for (const [key, b] of boxByType) {
            if (!key.startsWith("el:")) continue;
            if ((elementScopeByKey.get(key) || "__page__") !== "__page__") continue;
            if (!frameByType.has(key)) continue;
            const elId = key.slice(3);
            const el = elementList.value.find((item) => item && item.id === elId);
            if (!el || el.parent_id) continue;
            if (b.x < mx2 && b.x + b.w > mx1 && b.y < my2 && b.y + b.h > my1) hits.push(elId);
          }
          const merged = [...baseIds];
          for (const id of hits) if (!merged.includes(id)) merged.push(id);
          if (merged.length) {
            selectedLayoutBlock.value = "";
            setElementSelection(merged, hits[hits.length - 1] || merged[merged.length - 1]);
            activateElementLayout();
          } else if (!additive) {
            selectedLayoutBlock.value = "";
            clearElementSelection();
          }
        };
        win.addEventListener("pointermove", move);
        win.addEventListener("pointerup", finish);
        win.addEventListener("pointercancel", finish);
        win.addEventListener("blur", finish);
      };

      const onLayoutPointerDown = (e) => {
        if (e.button !== 0) return;
        const handle = e.target?.closest?.(".layout-resize-handle");
        const blockEl = e.target?.closest?.("[data-block-type]");
        const clickedCustom = e.target?.closest?.(".custom-el[data-element-id]");
        // 区块通常铺满页面，按住 Shift 拖动可直接框选元素，避免与区块拖动冲突。
        if (!isLabel && e.shiftKey && !handle && !clickedCustom && canvasEl) {
          e.preventDefault();
          e.stopPropagation();
          startMarquee(e);
          return;
        }
        let type = handle?.dataset?.layoutResize || blockEl?.getAttribute?.("data-block-type") || "";
        if (!type && clickedCustom && !isLabel) {
          const clickedId = clickedCustom.getAttribute("data-element-id") || "";
          if (clickedId && frameByType.has(`el:${clickedId}`)) {
            type = `el:${clickedId}`;
          } else if (clickedId) {
            e.preventDefault();
            e.stopPropagation();
            selectElement(clickedId, e);
            return;
          }
        }
        if (!type) {
          if (!isLabel && canvasEl && e.target && !e.target.closest?.(".custom-el[data-element-id]")) {
            e.preventDefault();
            e.stopPropagation();
            startMarquee(e);
          }
          return;
        }
        const isElementTarget = type.startsWith("el:");
        if (isElementTarget) {
          if (!frameByType.has(type)) return;
        } else if (!elByType.has(type)) return;
        e.preventDefault();
        e.stopPropagation();
        const additive = Boolean(e.shiftKey || e.metaKey || e.ctrlKey);
        if (isElementTarget) {
          const clickedId = type.slice(3);
          selectedLayoutBlock.value = "";
          if (additive) {
            toggleElementSelection(clickedId);
            return;
          }
          if (!selectedElementIds.value.includes(clickedId)) {
            setElementSelection([clickedId], clickedId);
          } else {
            selectedElementId.value = clickedId;
            syncLayoutSelection?.(selectedElementIds.value);
          }
          for (const [k, f] of frameByType) if (!k.startsWith("el:")) f.classList.remove("is-selected");
        } else if (!isLabel) {
          selectedLayoutBlock.value = type;
          clearElementSelection();
          for (const [k, f] of frameByType) if (!k.startsWith("el:")) f.classList.toggle("is-selected", k === type);
        }
        let dragKeys = [];
        if (isElementTarget) {
          const clickedEl = elementList.value.find((el) => el && el.id === type.slice(3));
          if (isElementLocked(clickedEl)) {
            hideLayoutTip();
            hideGuides();
            return;
          }
          const resizeMode = Boolean(handle?.dataset?.layoutDir);
          if (resizeMode) {
            dragKeys = [type];
          } else {
            const selectedIdsNow = selectedElementIds.value.includes(type.slice(3))
              ? selectedElementIds.value
              : [type.slice(3)];
            dragKeys = selectedIdsNow
              .map((id) => `el:${id}`)
              .filter((key) => frameByType.has(key) && boxByType.has(key) && elementDomByKey.has(key))
              .filter((key) => {
                const el = elementList.value.find((item) => item && item.id === key.slice(3));
                return el && !isElementLocked(el);
              })
              .filter((key) => {
                const el = elementList.value.find((item) => item && item.id === key.slice(3));
                return !(el && el.parent_id && selectedIdsNow.includes(el.parent_id));
              });
            if (!dragKeys.includes(type)) return;
          }
        }
        const now = Date.now();
        if (
          !isElementTarget &&
          lastLayoutTap.type === type &&
          now - lastLayoutTap.at < 350 &&
          Math.hypot(e.clientX - lastLayoutTap.x, e.clientY - lastLayoutTap.y) < 6
        ) {
          lastLayoutTap = { type: "", at: 0, x: 0, y: 0 };
          hideLayoutTip();
          hideGuides();
          restoreLayoutBlock(type);
          return;
        }
        lastLayoutTap = { type, at: now, x: e.clientX, y: e.clientY };
        const frame = frameByType.get(type);
        const current = boxByType.get(type);
        if (!frame || !current) return;
        const startBox = { ...current };
        const startX = e.clientX;
        const startY = e.clientY;
        const resizeDir = handle?.dataset?.layoutDir || "";
        const isResize = Boolean(resizeDir);
        const dirN = resizeDir.includes("n");
        const dirS = resizeDir.includes("s");
        const dirE = resizeDir.includes("e");
        const dirW = resizeDir.includes("w");
        const dragStarts = new Map();
        if (isElementTarget && !isResize) {
          for (const key of dragKeys) {
            const b = boxByType.get(key);
            const el = elementList.value.find((item) => item && item.id === key.slice(3));
            if (!b || !el) continue;
            dragStarts.set(key, { box: { ...b }, bounds: elementBoundsFor(el) });
          }
        }
        const primaryBounds = isElementTarget
          ? dragStarts.get(type)?.bounds || elementBoundsFor(elementList.value.find((item) => item && item.id === type.slice(3)))
          : { w: a4ContentWidthMm, h: a4ContentHeightMm };
        const primaryScope = isElementTarget ? elementScopeByKey.get(type) || "__page__" : "__page__";
        const min = minSizeFor(type);
        const limitText = localize(primaryScope === "__page__" ? "Límite de página" : "Límite del contenedor");
        const overlapText = localize("Superpuesto");
        const box = { ...startBox };
        let active = false;

        const finish = () => {
          win.removeEventListener("pointermove", move);
          win.removeEventListener("pointerup", finish);
          win.removeEventListener("pointercancel", finish);
          win.removeEventListener("blur", finish);
          frame.classList.remove("is-active");
          doc.body.classList.remove("is-layout-dragging");
          hideLayoutTip();
          hideGuides();
          activeLayout = null;
          if (!isLabel) updateOverlap();
          if (active) {
            active = false;
            invalidatePreview();
          }
        };
        const move = (ev) => {
          const dx = ev.clientX - startX;
          const dy = ev.clientY - startY;
          if (!active && Math.hypot(dx, dy) < 2) return;
          if (!active) {
            active = true;
            frozenPreviewHtml.value = previewHtml.value;
            frame.classList.add("is-active");
            doc.body.classList.add("is-layout-dragging");
          }
          const dxMm = dx * mmPerPx;
          const dyMm = dy * mmPerPx;
          if (isElementTarget) {
            let wasClamped = false;
            const minEl = { w: 1, h: 0.5 };
            const boundsW = primaryBounds.w;
            const boundsH = primaryBounds.h;
            const targets = ev.altKey ? { xs: [], ys: [] } : snapTargetsFor(isResize ? [type] : dragKeys, primaryScope);
            let snappedX = null;
            let snappedY = null;
            const snapEdge = (value, anchor, axis, minValue, maxValue) => {
              const hit = snapAxis([anchor], targets[axis]);
              if (!hit) return value;
              const next = roundLayoutHalf(value + hit.delta);
              if (next < minValue - 0.001 || next > maxValue + 0.001) return value;
              if (axis === "xs") snappedX = hit.target;
              else snappedY = hit.target;
              return next;
            };
            const applyBox = (key, targetBox) => {
              const elId = key.slice(3);
              const elObj = elementList.value.find((el) => el && el.id === elId);
              if (elObj) {
                elObj.x_mm = targetBox.x;
                elObj.y_mm = targetBox.y;
                elObj.w_mm = targetBox.w;
                elObj.h_mm = targetBox.h;
              }
              const dom = elementDomByKey.get(key);
              if (dom) {
                dom.style.left = `${targetBox.x}mm`;
                dom.style.top = `${targetBox.y}mm`;
                dom.style.width = `${targetBox.w}mm`;
                dom.style.height = `${targetBox.h}mm`;
              }
              const targetFrame = frameByType.get(key) || frame;
              targetFrame.setAttribute("style", frameStyleFor(targetBox));
              boxByType.set(key, { ...targetBox });
            };
            if (isResize) {
              const rightEdge = startBox.x + startBox.w;
              const bottomEdge = startBox.y + startBox.h;
              box.x = startBox.x;
              box.y = startBox.y;
              box.w = startBox.w;
              box.h = startBox.h;
              if (dirW) {
                const rawX = startBox.x + dxMm;
                if (rawX < 0) wasClamped = true;
                let nextX = Math.max(0, Math.min(rightEdge - minEl.w, roundLayoutHalf(rawX)));
                nextX = snapEdge(nextX, nextX, "xs", 0, rightEdge - minEl.w);
                box.x = nextX;
                box.w = rightEdge - nextX;
              } else if (dirE) {
                const maxW = Math.max(minEl.w, boundsW - startBox.x);
                const rawW = startBox.w + dxMm;
                if (rawW < minEl.w || rawW > maxW) wasClamped = true;
                let nextW = Math.max(minEl.w, Math.min(maxW, roundLayoutHalf(rawW)));
                nextW = snapEdge(nextW, startBox.x + nextW, "xs", minEl.w, maxW);
                box.w = nextW;
              }
              if (dirN) {
                const rawY = startBox.y + dyMm;
                if (rawY < 0) wasClamped = true;
                let nextY = Math.max(0, Math.min(bottomEdge - minEl.h, roundLayoutHalf(rawY)));
                nextY = snapEdge(nextY, nextY, "ys", 0, bottomEdge - minEl.h);
                box.y = nextY;
                box.h = bottomEdge - nextY;
              } else if (dirS) {
                const maxH = Math.max(minEl.h, boundsH - startBox.y);
                const rawH = startBox.h + dyMm;
                if (rawH < minEl.h || rawH > maxH) wasClamped = true;
                let nextH = Math.max(minEl.h, Math.min(maxH, roundLayoutHalf(rawH)));
                nextH = snapEdge(nextH, startBox.y + nextH, "ys", minEl.h, maxH);
                box.h = nextH;
              }
              applyBox(type, box);
            } else {
              const maxX = Math.max(0, boundsW - startBox.w);
              const maxY = Math.max(0, boundsH - startBox.h);
              const rawX = startBox.x + dxMm;
              const rawY = startBox.y + dyMm;
              if (rawX < 0 || rawX > maxX) wasClamped = true;
              if (rawY < 0 || rawY > maxY) wasClamped = true;
              let nextX = Math.max(0, Math.min(maxX, roundLayoutHalf(rawX)));
              let nextY = Math.max(0, Math.min(maxY, roundLayoutHalf(rawY)));
              const hitX = snapAxis([nextX, nextX + startBox.w / 2, nextX + startBox.w], targets.xs);
              if (hitX) {
                const candidate = roundLayoutHalf(nextX + hitX.delta);
                if (candidate >= 0 && candidate <= maxX) {
                  nextX = candidate;
                  snappedX = hitX.target;
                }
              }
              const hitY = snapAxis([nextY, nextY + startBox.h / 2, nextY + startBox.h], targets.ys);
              if (hitY) {
                const candidate = roundLayoutHalf(nextY + hitY.delta);
                if (candidate >= 0 && candidate <= maxY) {
                  nextY = candidate;
                  snappedY = hitY.target;
                }
              }
              box.x = nextX;
              box.y = nextY;
              box.w = startBox.w;
              box.h = startBox.h;
              const deltaX = box.x - startBox.x;
              const deltaY = box.y - startBox.y;
              if (dragStarts.size > 1) {
                for (const [key, start] of dragStarts) {
                  if (key === type) {
                    applyBox(type, box);
                    continue;
                  }
                  const maxTX = Math.max(0, start.bounds.w - start.box.w);
                  const maxTY = Math.max(0, start.bounds.h - start.box.h);
                  const moved = {
                    w: start.box.w,
                    h: start.box.h,
                    x: Math.max(0, Math.min(maxTX, roundLayoutHalf(start.box.x + deltaX))),
                    y: Math.max(0, Math.min(maxTY, roundLayoutHalf(start.box.y + deltaY))),
                  };
                  applyBox(key, moved);
                }
              } else {
                applyBox(type, box);
              }
            }
            if (primaryScope === "__page__") showGuides(snappedX, snappedY);
            else hideGuides();
            const suffix = wasClamped ? ` · ${limitText}` : "";
            if (isResize) showLayoutTip(ev.clientX, ev.clientY, `W ${box.w.toFixed(1)} · H ${box.h.toFixed(1)} mm${suffix}`);
            else {
              const countText = dragStarts.size > 1 ? ` · ${dragStarts.size}` : "";
              showLayoutTip(ev.clientX, ev.clientY, `X ${box.x.toFixed(1)} · Y ${box.y.toFixed(1)} mm${countText}${suffix}`);
            }
            return;
          }
          if (isLabel) {
            if (isResize) {
              let nextX = startBox.x;
              let nextY = startBox.y;
              let nextW = startBox.w;
              let nextH = startBox.h;
              if (dirE) nextW = Math.max(min.w, Math.min(paperW - startBox.x, roundLayoutHalf(startBox.w + dxMm)));
              if (dirS) nextH = Math.max(min.h, Math.min(paperH - startBox.y, roundLayoutHalf(startBox.h + dyMm)));
              if (dirW) {
                const right = startBox.x + startBox.w;
                nextX = Math.max(0, Math.min(right - min.w, roundLayoutHalf(startBox.x + dxMm)));
                nextW = right - nextX;
              }
              if (dirN) {
                const bottom = startBox.y + startBox.h;
                nextY = Math.max(0, Math.min(bottom - min.h, roundLayoutHalf(startBox.y + dyMm)));
                nextH = bottom - nextY;
              }
              box.x = roundLayoutHalf(nextX);
              box.y = roundLayoutHalf(nextY);
              box.w = roundLayoutHalf(nextW);
              box.h = roundLayoutHalf(nextH);
              saveLabelLayoutBox(type, box);
              applyBlockDom(type, box);
              showLayoutTip(ev.clientX, ev.clientY, `W ${box.w.toFixed(1)} · H ${box.h.toFixed(1)} mm`);
            } else {
              box.x = Math.max(0, Math.min(paperW - startBox.w, roundLayoutHalf(startBox.x + dxMm)));
              box.y = Math.max(0, Math.min(paperH - startBox.h, roundLayoutHalf(startBox.y + dyMm)));
              saveLabelLayoutBox(type, box);
              applyBlockDom(type, box);
              showLayoutTip(ev.clientX, ev.clientY, `X ${box.x.toFixed(1)} · Y ${box.y.toFixed(1)} mm`);
            }
            return;
          }
          const targets = ev.altKey ? { xs: [], ys: [] } : snapTargetsFor(type);
          let snappedX = null;
          let snappedY = null;
          let clamped = false;
          if (isResize) {
            const rightEdge = startBox.x + startBox.w;
            const bottomEdge = startBox.y + startBox.h;
            box.x = startBox.x;
            box.y = startBox.y;
            box.w = startBox.w;
            box.h = startBox.h;
            if (dirW) {
              const rawX = startBox.x + dxMm;
              if (rawX < 0) clamped = true;
              let nextX = Math.max(0, Math.min(rightEdge - min.w, roundLayoutHalf(rawX)));
              const sx = snapAxis([nextX], targets.xs);
              if (sx) {
                nextX = Math.max(0, Math.min(rightEdge - min.w, roundLayoutHalf(nextX + sx.delta)));
                snappedX = sx.target;
              }
              box.x = nextX;
              box.w = rightEdge - nextX;
            } else if (dirE) {
              const maxW = Math.max(min.w, a4ContentWidthMm - startBox.x);
              const rawW = startBox.w + dxMm;
              if (rawW < min.w || rawW > maxW) clamped = true;
              let nextW = Math.max(min.w, Math.min(maxW, roundLayoutHalf(rawW)));
              const sx = snapAxis([startBox.x + nextW], targets.xs);
              if (sx) {
                nextW = Math.max(min.w, Math.min(maxW, roundLayoutHalf(nextW + sx.delta)));
                snappedX = sx.target;
              }
              box.w = nextW;
            }
            if (dirN) {
              const rawY = startBox.y + dyMm;
              if (rawY < 0) clamped = true;
              let nextY = Math.max(0, Math.min(bottomEdge - min.h, roundLayoutHalf(rawY)));
              const sy = snapAxis([nextY], targets.ys);
              if (sy) {
                nextY = Math.max(0, Math.min(bottomEdge - min.h, roundLayoutHalf(nextY + sy.delta)));
                snappedY = sy.target;
              }
              box.y = nextY;
              box.h = bottomEdge - nextY;
            } else if (dirS) {
              const maxH = Math.max(min.h, a4ContentHeightMm - startBox.y);
              const rawH = startBox.h + dyMm;
              if (rawH < min.h || rawH > maxH) clamped = true;
              let nextH = Math.max(min.h, Math.min(maxH, roundLayoutHalf(rawH)));
              const sy = snapAxis([startBox.y + nextH], targets.ys);
              if (sy) {
                nextH = Math.max(min.h, Math.min(maxH, roundLayoutHalf(nextH + sy.delta)));
                snappedY = sy.target;
              }
              box.h = nextH;
            }
          } else {
            const maxX = Math.max(0, a4ContentWidthMm - startBox.w);
            const maxY = Math.max(0, a4ContentHeightMm - startBox.h);
            const rawX = startBox.x + dxMm;
            const rawY = startBox.y + dyMm;
            if (rawX < 0 || rawX > maxX) clamped = true;
            if (rawY < 0 || rawY > maxY) clamped = true;
            let nextX = roundLayoutHalf(rawX);
            let nextY = roundLayoutHalf(rawY);
            const sx = snapAxis([nextX, nextX + startBox.w / 2, nextX + startBox.w], targets.xs);
            if (sx) {
              nextX = roundLayoutHalf(nextX + sx.delta);
              snappedX = sx.target;
            }
            const sy = snapAxis([nextY, nextY + startBox.h / 2, nextY + startBox.h], targets.ys);
            if (sy) {
              nextY = roundLayoutHalf(nextY + sy.delta);
              snappedY = sy.target;
            }
            box.x = Math.max(0, Math.min(maxX, nextX));
            box.y = Math.max(0, Math.min(maxY, nextY));
            box.w = startBox.w;
            box.h = startBox.h;
            if (box.x !== nextX || box.y !== nextY) clamped = true;
          }
          showGuides(snappedX, snappedY);
          saveA4LayoutBox(type, box);
          applyBlockDom(type, box);
          const overlapping = updateOverlap();
          const suffixParts = [];
          if (clamped) suffixParts.push(limitText);
          if (overlapping.has(type)) suffixParts.push(overlapText);
          const suffix = suffixParts.length ? ` · ${suffixParts.join(" · ")}` : "";
          if (isResize) {
            showLayoutTip(ev.clientX, ev.clientY, `W ${box.w.toFixed(1)} · H ${box.h.toFixed(1)} mm${suffix}`);
          } else {
            showLayoutTip(ev.clientX, ev.clientY, `X ${box.x.toFixed(1)} · Y ${box.y.toFixed(1)} mm${suffix}`);
          }
        };
        activeLayout = () => {
          win.removeEventListener("pointermove", move);
          win.removeEventListener("pointerup", finish);
          win.removeEventListener("pointercancel", finish);
          win.removeEventListener("blur", finish);
          frame.classList.remove("is-active");
          doc.body.classList.remove("is-layout-dragging");
          hideLayoutTip();
          hideGuides();
          if (active) {
            active = false;
            invalidatePreview();
          }
        };
        win.addEventListener("pointermove", move);
        win.addEventListener("pointerup", finish);
        win.addEventListener("pointercancel", finish);
        win.addEventListener("blur", finish);
      };

      doc.addEventListener("pointerdown", onLayoutPointerDown);
      activeLayoutCleanup = () => {
        try {
          activeLayout?.();
          activeLayout = null;
          layoutTip?.remove();
          layoutTip = null;
          marqueeEl?.remove();
          marqueeEl = null;
          doc.body.classList.remove("is-layout-editing", "is-layout-dragging");
          doc.removeEventListener("pointerdown", onLayoutPointerDown);
          for (const item of layoutFrames) item.remove();
          layoutFrames.length = 0;
          frameByType.clear();
          boxByType.clear();
          elementDomByKey.clear();
          elementScopeByKey.clear();
          layoutOverlap.value = 0;
          syncLayoutSelection = null;
          setSyncLayoutSelection(null);
          setApplyElementNudgeDom(null);
        } catch {
          /* iframe 已销毁 */
        }
      };
    }
  }

  bindPreviewScroll(doc);
  previewCleanup = () => {
    try {
      activeLayoutCleanup?.();
      activeLayoutCleanup = null;
      activeCalibrationCleanup?.();
      activeCalibrationCleanup = null;
      activeColCleanup?.();
      activeColCleanup = null;
      doc.removeEventListener("pointerdown", onPanPointerDown, true);
      doc.removeEventListener("pointermove", onPanPointerMove, true);
      doc.removeEventListener("pointerup", onPanPointerUp, true);
      doc.removeEventListener("pointercancel", onPanPointerUp, true);
      doc.removeEventListener("pointerdown", onPointerDown);
      doc.removeEventListener("pointermove", onMove);
      doc.removeEventListener("pointerup", onUp);
      doc.removeEventListener("keydown", onHistoryKeydown);
      doc.removeEventListener("keydown", onElementKeydown);
      doc.removeEventListener("keydown", onPanKeyDown);
      doc.removeEventListener("keydown", onShortcutsKeydown);
      doc.removeEventListener("keyup", onPanKeyUp);
      doc.removeEventListener("wheel", onWheel);
      cleanupPreviewScroll?.();
      doc.body.classList.remove("is-panning", "is-pan-ready");
      for (const handle of handles) handle.remove();
      resizeTip?.remove();
      resizeTip = null;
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
