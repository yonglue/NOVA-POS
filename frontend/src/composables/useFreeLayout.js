import { computed, nextTick, watch } from "vue";

/**
 * Manages free-layout block geometry, styles, auto-capture on entry,
 * and automatic revert of unchanged temporary coordinates on exit.
 */
export function useFreeLayout(ctx) {
  const {
    A4_LAYOUT_BLOCKS,
    LABEL_LAYOUT_BLOCKS,
    LAYOUT_STYLE_DEFAULTS,
    LAYOUT_STYLE_KEYS,
    clearElementSelection,
    draft,
    editorOpen,
    invalidatePreview,
    isLabelLayoutTarget,
    isLayoutActive,
    layoutAutoCaptured,
    layoutBaseline,
    layoutCapturedPositions,
    layoutEntryDraft,
    layoutEntryPositions,
    layoutMode,
    layoutOverlap,
    onPreviewLoad,
    orientationSupported,
    previewEditPage,
    resetHistory,
    savedSnapshot,
    selectedLayoutBlock,
    stopHistoryTimer,
  } = ctx;

function layoutPositions(create = false) {
  if (!draft.value) return null;
  if (!draft.value.positions || typeof draft.value.positions !== "object") {
    if (!create) return null;
    draft.value.positions = {};
  }
  return draft.value.positions;
}

function layoutBox(type) {
  const map = layoutPositions(false);
  const box = map ? map[type] : null;
  return box && typeof box === "object" ? box : null;
}

function saveLabelLayoutBox(type, box) {
  const map = layoutPositions(true);
  if (!map) return;
  map[type] = {
    x_mm: Math.round(box.x * 10) / 10,
    y_mm: Math.round(box.y * 10) / 10,
    w_mm: Math.round(box.w * 10) / 10,
    h_mm: Math.round(box.h * 10) / 10,
  };
}

function saveA4LayoutBox(type, box) {
  const map = layoutPositions(true);
  if (!map) return;
  const prev = map[type] && typeof map[type] === "object" ? map[type] : {};
  map[type] = {
    ...prev,
    x_mm: Math.round(Math.max(0, Number(box.x) || 0) * 10) / 10,
    y_mm: Math.round(Math.max(0, Number(box.y) || 0) * 10) / 10,
    w_mm: Math.round(Math.max(5, Number(box.w) || 5) * 10) / 10,
    h_mm: Math.round(Math.max(3, Number(box.h) || 3) * 10) / 10,
  };
}

const visibleLayoutBlocks = computed(() => {
  if (!draft.value) return [];
  return (draft.value.blocks || []).filter(
    (block) => block && block.enabled !== false && A4_LAYOUT_BLOCKS.includes(block.type),
  );
});

const selectedLayoutStyleBlock = computed(() => {
  if (!isLayoutActive.value || isLabelLayoutTarget.value || !selectedLayoutBlock.value) return "";
  return visibleLayoutBlocks.value.some((block) => block.type === selectedLayoutBlock.value)
    ? selectedLayoutBlock.value
    : "";
});

const selectedLayoutStyle = computed(() => layoutStyleFor(selectedLayoutStyleBlock.value || ""));

/** 与 pdfPreview 的页面边距/内容区算法保持一致（订单类 PDF 自由排版逻辑内容区）。 */
const a4ContentSize = computed(() => {
  const headerBlock = (draft.value?.blocks || []).find((block) => block && block.type === "header");
  const rawMargin = Number(headerBlock?.options?.page_margin_mm) || 0;
  const margin = rawMargin >= 5 && rawMargin <= 20 ? rawMargin : 16;
  const landscape = orientationSupported.value && draft.value?.orientation === "landscape";
  const pageW = landscape ? 297 : 210;
  const pageH = landscape ? 210 : 297;
  return {
    w: Math.max(20, pageW - 2 * margin),
    h: Math.max(20, pageH - margin - 34),
  };
});
const selectedLayoutBox = computed(() => {
  const type = selectedLayoutStyleBlock.value;
  if (!type) return null;
  const raw = layoutBox(type) || {};
  const minW = 12;
  const minH = type === "items" ? 15 : 5;
  const maxW = a4ContentSize.value.w;
  const maxH = a4ContentSize.value.h;
  const round = (n) => Math.round(n * 10) / 10;
  return {
    x_mm: round(Math.max(0, Math.min(maxW, Number(raw.x_mm) || 0))),
    y_mm: round(Math.max(0, Math.min(maxH, Number(raw.y_mm) || 0))),
    w_mm: round(Math.max(minW, Math.min(maxW, Number(raw.w_mm) || maxW))),
    h_mm: round(Math.max(minH, Math.min(maxH, Number(raw.h_mm) || minH))),
  };
});

function setLayoutGeometry(key, value) {
  const type = selectedLayoutStyleBlock.value;
  if (!type) return;
  const raw = Number(value);
  if (!Number.isFinite(raw)) return;
  const box = { ...(selectedLayoutBox.value || {}) };
  const maxW = a4ContentSize.value.w;
  const maxH = a4ContentSize.value.h;
  const minW = 12;
  const minH = type === "items" ? 15 : 5;
  if (key === "x_mm") {
    // 输入 X 时按右边界留白收窄宽度，避免整宽区块被卡在 0 无法右移。
    box.x_mm = Math.max(0, Math.min(maxW - minW, raw));
    box.w_mm = Math.min(box.w_mm, maxW - box.x_mm);
  } else if (key === "y_mm") {
    box.y_mm = Math.max(0, Math.min(maxH - minH, raw));
    box.h_mm = Math.min(box.h_mm, maxH - box.y_mm);
  } else if (key === "w_mm") {
    box.w_mm = Math.max(minW, Math.min(maxW - box.x_mm, raw));
  } else if (key === "h_mm") {
    box.h_mm = Math.max(minH, Math.min(maxH - box.y_mm, raw));
  } else {
    return;
  }
  saveA4LayoutBox(type, {
    x: box.x_mm,
    y: box.y_mm,
    w: box.w_mm,
    h: box.h_mm,
  });
  invalidatePreview();
}

function layoutStyleFor(type) {
  const raw = layoutBox(type) || {};
  const style = { ...LAYOUT_STYLE_DEFAULTS };
  if (Number(raw.font_scale) >= 70 && Number(raw.font_scale) <= 150) {
    style.font_scale = Math.round(Number(raw.font_scale));
  }
  if (["auto", "left", "center", "right"].includes(raw.align)) style.align = raw.align;
  if (Number.isFinite(Number(raw.padding_mm))) {
    style.padding_mm = Math.max(0, Math.min(10, Number(raw.padding_mm)));
  }
  style.border = raw.border === true;
  if (Number.isFinite(Number(raw.border_width_mm))) {
    style.border_width_mm = Math.max(0.1, Math.min(2, Number(raw.border_width_mm)));
  }
  if (typeof raw.border_color === "string" && /^#[0-9a-fA-F]{6}$/.test(raw.border_color)) {
    style.border_color = raw.border_color.toLowerCase();
  }
  if (typeof raw.background_color === "string" && /^#[0-9a-fA-F]{6}$/.test(raw.background_color)) {
    style.background_color = raw.background_color.toLowerCase();
  }
  return style;
}

function setLayoutStyle(key, value) {
  const type = selectedLayoutBlock.value;
  const box = type ? layoutBox(type) : null;
  if (!box) return;
  if (key === "font_scale") {
    box.font_scale = Math.max(70, Math.min(150, Math.round(Number(value) || 100)));
  } else if (key === "align") {
    box.align = ["auto", "left", "center", "right"].includes(value) ? value : "auto";
  } else if (key === "padding_mm") {
    const raw = Number(value);
    box.padding_mm = Number.isFinite(raw) ? Math.round(Math.max(0, Math.min(10, raw)) * 10) / 10 : 0;
  } else if (key === "border") {
    box.border = Boolean(value);
  } else if (key === "border_width_mm") {
    const raw = Number(value);
    box.border_width_mm = Number.isFinite(raw)
      ? Math.round(Math.max(0.1, Math.min(2, raw)) * 10) / 10
      : 0.3;
  } else if (key === "border_color") {
    if (/^#[0-9a-fA-F]{6}$/.test(String(value || ""))) box.border_color = String(value).toLowerCase();
  } else if (key === "background_color") {
    if (value === "") {
      delete box.background_color;
    } else if (/^#[0-9a-fA-F]{6}$/.test(String(value))) {
      box.background_color = String(value).toLowerCase();
    }
  }
  invalidatePreview();
}

function resetLayoutStyle() {
  const type = selectedLayoutBlock.value;
  const box = type ? layoutBox(type) : null;
  if (!box) return;
  for (const key of LAYOUT_STYLE_KEYS) delete box[key];
  invalidatePreview();
}

function removeLayoutBox(type) {
  const map = layoutPositions(false);
  if (!map) return;
  delete map[type];
  if (!Object.keys(map).length) delete draft.value.positions;
}

function clearLayoutEntryState() {
  layoutEntryDraft.value = "";
  layoutEntryPositions.value = null;
  layoutCapturedPositions.value = "";
  layoutAutoCaptured.value = false;
}

function markLayoutAutoCapture() {
  if (!layoutMode.value || !draft.value) return;
  layoutAutoCaptured.value = true;
  layoutCapturedPositions.value = JSON.stringify(draft.value.positions ?? null);
}

function revertUnchangedLayoutOnExit() {
  if (!layoutMode.value || !draft.value || !layoutAutoCaptured.value) {
    clearLayoutEntryState();
    return;
  }
  const currentPositions = draft.value.positions ?? null;
  if (JSON.stringify(currentPositions) !== layoutCapturedPositions.value) {
    clearLayoutEntryState();
    return;
  }
  const entryPositions = layoutEntryPositions.value;
  const entryDraft = layoutEntryDraft.value;
  const probe = JSON.parse(JSON.stringify(draft.value));
  if (entryPositions == null) delete probe.positions;
  else probe.positions = JSON.parse(JSON.stringify(entryPositions));
  if (entryDraft && JSON.stringify(probe) === entryDraft) {
    // 仅发生了进入自由排版时的自动坐标采集，还原到进入前状态。
    stopHistoryTimer();
    invalidatePreview();
    draft.value = JSON.parse(entryDraft);
    layoutBaseline.value = entryPositions ? JSON.parse(JSON.stringify(entryPositions)) : {};
    if (savedSnapshot.value === entryDraft) resetHistory(draft.value);
  } else if (entryPositions == null) {
    delete draft.value.positions;
    layoutBaseline.value = {};
  } else {
    draft.value.positions = JSON.parse(JSON.stringify(entryPositions));
    layoutBaseline.value = JSON.parse(JSON.stringify(entryPositions));
  }
  clearLayoutEntryState();
}

function clearLayoutPositions() {
  if (draft.value && draft.value.positions) delete draft.value.positions;
  layoutBaseline.value = {};
  layoutOverlap.value = 0;
  selectedLayoutBlock.value = "";
  layoutMode.value = false;
  clearLayoutEntryState();
}

function restoreLayoutBlock(type) {
  if (isLabelLayoutTarget.value) {
    const base = layoutBaseline.value?.[type];
    if (base) {
      saveLabelLayoutBox(type, {
        x: Number(base.x_mm) || 0,
        y: Number(base.y_mm) || 0,
        w: Number(base.w_mm) || 5,
        h: Number(base.h_mm) || 3,
      });
      invalidatePreview();
    }
    return;
  }
  const base = layoutBaseline.value?.[type];
  if (base && Number.isFinite(Number(base.y_mm)) && Number(base.h_mm) > 0) {
    saveA4LayoutBox(type, {
      x: Number(base.x_mm) || 0,
      y: Number(base.y_mm) || 0,
      w: Number(base.w_mm) || 160,
      h: Number(base.h_mm) || 20,
    });
    invalidatePreview();
    return;
  }
  removeLayoutBox(type);
  invalidatePreview();
}

function toggleLayout() {
  if (!layoutMode.value) {
    previewEditPage.value = 1;
    layoutBaseline.value = JSON.parse(JSON.stringify(draft.value?.positions || {}));
    layoutEntryDraft.value = JSON.stringify(draft.value ?? null);
    layoutEntryPositions.value = draft.value?.positions
      ? JSON.parse(JSON.stringify(draft.value.positions))
      : null;
    layoutCapturedPositions.value = "";
    layoutAutoCaptured.value = false;
  } else {
    revertUnchangedLayoutOnExit();
    selectedLayoutBlock.value = "";
    clearElementSelection();
  }
  layoutMode.value = !layoutMode.value;
}

function roundLayoutHalf(value) {
  return Math.round(value * 2) / 2;
}

function captureA4LayoutPositions(doc, blocks, fillMissingOnly = false) {
  if (!draft.value) return false;
  const canvas = doc.querySelector(".pdf-canvas");
  if (!canvas) return false;
  const rect = canvas.getBoundingClientRect();
  if (rect.width <= 0 || rect.height <= 0) return false;
  const contentW = Math.max(40, Number(canvas.getAttribute("data-content-w-mm")) || 178);
  const contentH = Math.max(40, Number(canvas.getAttribute("data-content-h-mm")) || 247);
  const pxPerMm = rect.width / contentW;
  const map = layoutPositions(true);
  if (!map) return false;
  let changed = false;
  for (const el of blocks) {
    const type = el.getAttribute("data-block-type") || "";
    if (!A4_LAYOUT_BLOCKS.includes(type)) continue;
    const existing = map[type];
    if (
      fillMissingOnly &&
      existing &&
      Number.isFinite(Number(existing.x_mm)) &&
      Number.isFinite(Number(existing.y_mm)) &&
      Number(existing.w_mm) > 0 &&
      Number(existing.h_mm) > 0
    ) continue;
    const br = el.getBoundingClientRect();
    if (br.width <= 0 || br.height <= 0) continue;
    let x = roundLayoutHalf((br.left - rect.left) / pxPerMm);
    let y = roundLayoutHalf((br.top - rect.top) / pxPerMm);
    x = Math.max(0, Math.min(Math.max(0, contentW - 5), x));
    y = Math.max(0, Math.min(Math.max(0, contentH - 3), y));
    const w = Math.max(5, Math.min(roundLayoutHalf(br.width / pxPerMm), contentW - x));
    const h = Math.max(3, Math.min(roundLayoutHalf(br.height / pxPerMm), contentH - y));
    const prev = map[type] && typeof map[type] === "object" ? map[type] : {};
    map[type] = { ...prev, x_mm: x, y_mm: y, w_mm: w, h_mm: h };
    changed = true;
  }
  if (!changed) return false;
  if (!Object.keys(map).length) delete draft.value.positions;
  layoutBaseline.value = JSON.parse(JSON.stringify(layoutPositions(false) || {}));
  markLayoutAutoCapture();
  return true;
}

function captureLabelLayoutPositions(doc, blocks) {
  if (!draft.value) return false;
  const labelEl = doc.querySelector(".label");
  if (!labelEl) return false;
  const rect = labelEl.getBoundingClientRect();
  if (rect.width <= 0 || rect.height <= 0) return false;
  const paperW = Math.max(10, Number(draft.value.paper_size?.width_mm) || 40);
  const paperH = Math.max(10, Number(draft.value.paper_size?.height_mm) || 60);
  const pxPerMm = rect.width / paperW;
  const positions = {};
  for (const el of blocks) {
    const type = el.getAttribute("data-block-type");
    if (!type || !LABEL_LAYOUT_BLOCKS.includes(type)) continue;
    const br = el.getBoundingClientRect();
    if (br.width <= 0 || br.height <= 0) continue;
    let x = roundLayoutHalf((br.left - rect.left) / pxPerMm);
    let y = roundLayoutHalf((br.top - rect.top) / pxPerMm);
    x = Math.max(0, Math.min(paperW - 5, x));
    y = Math.max(0, Math.min(paperH - 3, y));
    const w = Math.max(5, Math.min(paperW - x, roundLayoutHalf(br.width / pxPerMm)));
    const h = Math.max(3, Math.min(paperH - y, roundLayoutHalf(br.height / pxPerMm)));
    positions[type] = { x_mm: x, y_mm: y, w_mm: w, h_mm: h };
  }
  if (!Object.keys(positions).length) return false;
  draft.value.positions = positions;
  layoutBaseline.value = JSON.parse(JSON.stringify(positions));
  markLayoutAutoCapture();
  return true;
}

watch(isLayoutActive, () => {
  nextTick(() => {
    if (!editorOpen.value) return;
    onPreviewLoad();
  });
});


  return {
    a4ContentSize,
    captureA4LayoutPositions,
    captureLabelLayoutPositions,
    clearLayoutEntryState,
    clearLayoutPositions,
    layoutBox,
    layoutPositions,
    resetLayoutStyle,
    restoreLayoutBlock,
    revertUnchangedLayoutOnExit,
    roundLayoutHalf,
    saveA4LayoutBox,
    saveLabelLayoutBox,
    selectedLayoutBox,
    selectedLayoutStyle,
    selectedLayoutStyleBlock,
    setLayoutGeometry,
    setLayoutStyle,
    toggleLayout,
    visibleLayoutBlocks,
  };
}
