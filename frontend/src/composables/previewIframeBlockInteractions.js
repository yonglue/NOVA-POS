import { localize } from "./useI18n";
import { allocateColumnWidths, dragColumnWidths } from "../utils/print/columnResize";
import { readColumnPercents } from "../utils/print/previewDom";

/**
 * Attaches preview block drag/reorder, PDF table column resize, and
 * preprinted-paper calibration interactions. Returns a cleanup callback.
 */
export function setupPreviewBlockInteractions(ctx) {
  const {
    doc,
    blocks,
    draft,
    focusBlock,
    reorderByType,
    isCalibrationActive,
    isLayoutActive,
    frozenPreviewHtml,
    previewHtml,
    invalidatePreview,
    currentCalibration,
    ensureCalibrationMetaBlock,
    setCalibrationOffsets,
    snapCalibration,
    formatCalibration,
  } = ctx;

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

  doc.addEventListener("pointerdown", onPointerDown);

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

  function cleanup() {
    try {
      activeCalibrationCleanup?.();
      activeCalibrationCleanup = null;
      activeColCleanup?.();
      activeColCleanup = null;
      reset();
      doc.removeEventListener("pointerdown", onPointerDown);
      for (const handle of handles) handle.remove();
      resizeTip?.remove();
      resizeTip = null;
      doc.body.classList.remove("is-col-resizing");
    } catch {
      /* iframe 已销毁 */
    }
  }

  return { cleanup };
}
