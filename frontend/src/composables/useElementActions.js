import { localize } from "./useI18n";

/**
 * Provides multi-selection element manipulation actions (align, distribute,
 * lock/unlock, remove, layer reorder, center, reset position, duplicate).
 */
export function useElementActions(ctx) {
  const {
    a4ContentSize,
    clearElementSelection,
    draft,
    elementBoundsFor,
    elementLimit,
    elementList,
    flushElementNudgeTimer,
    invalidatePreview,
    isElementLocked,
    nextElementId,
    roundLayoutHalf,
    selectedElement,
    selectedElementIsRootOrFree,
    selectedElements,
    selectedLayoutBlock,
    setElementSelection,
    showToast,
  } = ctx;

function alignSelectedElements(mode) {
  const items = selectedElements.value.filter((el) => el && !isElementLocked(el));
  if (items.length < 2) return;
  const groups = new Map();
  for (const el of items) {
    const key = el.parent_id || "";
    if (!groups.has(key)) groups.set(key, []);
    groups.get(key).push(el);
  }
  let changed = false;
  for (const [parentId, group] of groups) {
    if (group.length < 2) continue;
    const bounds = parentId ? elementBoundsFor(group[0]) : { w: a4ContentSize.value.w, h: a4ContentSize.value.h };
    const boxes = group.map((el) => ({
      el,
      x: Number(el.x_mm) || 0,
      y: Number(el.y_mm) || 0,
      w: Math.max(1, Number(el.w_mm) || 1),
      h: Math.max(0.5, Number(el.h_mm) || 0.5),
    }));
    const minX = Math.min(...boxes.map((b) => b.x));
    const maxX = Math.max(...boxes.map((b) => b.x + b.w));
    const minY = Math.min(...boxes.map((b) => b.y));
    const maxY = Math.max(...boxes.map((b) => b.y + b.h));
    const centerX = (minX + maxX) / 2;
    const centerY = (minY + maxY) / 2;
    for (const b of boxes) {
      let nx = b.x;
      let ny = b.y;
      if (mode === "left") nx = minX;
      else if (mode === "hcenter") nx = centerX - b.w / 2;
      else if (mode === "right") nx = maxX - b.w;
      else if (mode === "top") ny = minY;
      else if (mode === "vcenter") ny = centerY - b.h / 2;
      else if (mode === "bottom") ny = maxY - b.h;
      nx = roundLayoutHalf(Math.max(0, Math.min(Math.max(0, bounds.w - b.w), nx)));
      ny = roundLayoutHalf(Math.max(0, Math.min(Math.max(0, bounds.h - b.h), ny)));
      if (nx !== b.x || ny !== b.y) {
        b.el.x_mm = nx;
        b.el.y_mm = ny;
        changed = true;
      }
    }
  }
  if (changed) invalidatePreview();
}
function distributeSelectedElements(axis) {
  const items = selectedElements.value.filter((el) => el && !isElementLocked(el));
  if (items.length < 3) return;
  const groups = new Map();
  for (const el of items) {
    const key = el.parent_id || "";
    if (!groups.has(key)) groups.set(key, []);
    groups.get(key).push(el);
  }
  let changed = false;
  for (const [parentId, group] of groups) {
    if (group.length < 3) continue;
    const bounds = parentId ? elementBoundsFor(group[0]) : { w: a4ContentSize.value.w, h: a4ContentSize.value.h };
    const horizontal = axis === "h";
    const boxes = group
      .map((el) => ({
        el,
        x: Number(el.x_mm) || 0,
        y: Number(el.y_mm) || 0,
        w: Math.max(1, Number(el.w_mm) || 1),
        h: Math.max(0.5, Number(el.h_mm) || 0.5),
      }))
      .sort((a, b) => (horizontal ? a.x - b.x : a.y - b.y));
    const first = boxes[0];
    const last = boxes[boxes.length - 1];
    const start = horizontal ? first.x : first.y;
    const end = horizontal ? last.x + last.w : last.y + last.h;
    const totalSize = boxes.reduce((sum, b) => sum + (horizontal ? b.w : b.h), 0);
    const gap = (end - start - totalSize) / (boxes.length - 1);
    let cursor = start;
    for (const b of boxes) {
      const nextPos = roundLayoutHalf(cursor);
      if (horizontal) {
        b.el.x_mm = Math.max(0, Math.min(Math.max(0, bounds.w - b.w), nextPos));
        cursor += b.w + gap;
      } else {
        b.el.y_mm = Math.max(0, Math.min(Math.max(0, bounds.h - b.h), nextPos));
        cursor += b.h + gap;
      }
      changed = true;
    }
  }
  if (changed) invalidatePreview();
}
function setSelectedElementsLocked(locked) {
  let changed = false;
  for (const el of selectedElements.value) {
    if (!el) continue;
    if (el.locked !== Boolean(locked)) {
      el.locked = Boolean(locked);
      changed = true;
    }
  }
  if (changed) invalidatePreview();
}
function removeSelectedElements() {
  if (!draft.value || !Array.isArray(draft.value.elements)) return;
  const selected = selectedElements.value.filter((el) => el && !isElementLocked(el));
  if (!selected.length) {
    showToast(localize("El elemento está bloqueado. Desbloquéelo antes de eliminarlo."), "error");
    return;
  }
  const removeIds = new Set();
  const collect = (el) => {
    if (!el || removeIds.has(el.id)) return;
    removeIds.add(el.id);
    if (el.type === "group") {
      for (const child of elementList.value) {
        if (child && child.parent_id === el.id) collect(child);
      }
    }
  };
  for (const el of selected) collect(el);
  draft.value.elements = elementList.value.filter((el) => el && !removeIds.has(el.id));
  selectedLayoutBlock.value = "";
  clearElementSelection();
  invalidatePreview();
}
function elementCanFreeMove(el) {
  if (!el || isElementLocked(el)) return false;
  if (!el.parent_id) return true;
  const parent = elementList.value.find((item) => item && item.id === el.parent_id);
  return Boolean(parent && (parent.group_layout || "free") === "free");
}
function moveSelectedElementLayer(mode) {
  if (!draft.value || !Array.isArray(draft.value.elements) || !selectedElement.value) return;
  const el = selectedElement.value;
  if (isElementLocked(el)) return;
  const parentId = el.parent_id || "";
  const siblings = elementList.value.filter((item) => item && (item.parent_id || "") === parentId);
  const pos = siblings.findIndex((item) => item.id === el.id);
  if (pos < 0) return;
  let target = pos;
  if (mode === "front") target = siblings.length - 1;
  else if (mode === "back") target = 0;
  else if (mode === "forward") target = Math.min(siblings.length - 1, pos + 1);
  else if (mode === "backward") target = Math.max(0, pos - 1);
  if (target === pos) return;
  const arr = draft.value.elements;
  const idxA = arr.indexOf(el);
  const idxB = arr.indexOf(siblings[target]);
  if (idxA < 0 || idxB < 0) return;
  [arr[idxA], arr[idxB]] = [arr[idxB], arr[idxA]];
  invalidatePreview();
}
function centerSelectedElement(axis) {
  const el = selectedElement.value;
  if (!el || isElementLocked(el) || !selectedElementIsRootOrFree.value) return;
  const bounds = elementBoundsFor(el);
  if (axis === "h") {
    const w = Math.max(1, Math.min(bounds.w, Number(el.w_mm) || 1));
    const next = Math.round((Math.max(0, bounds.w - w) / 2) * 10) / 10;
    if (next === (Number(el.x_mm) || 0)) return;
    el.x_mm = next;
  } else {
    const h = Math.max(0.5, Math.min(bounds.h, Number(el.h_mm) || 0.5));
    const next = Math.round((Math.max(0, bounds.h - h) / 2) * 10) / 10;
    if (next === (Number(el.y_mm) || 0)) return;
    el.y_mm = next;
  }
  invalidatePreview();
}
function resetSelectedElementPosition() {
  const el = selectedElement.value;
  if (!el || isElementLocked(el) || !selectedElementIsRootOrFree.value) return;
  if ((Number(el.x_mm) || 0) === 0 && (Number(el.y_mm) || 0) === 0) return;
  el.x_mm = 0;
  el.y_mm = 0;
  invalidatePreview();
}
function duplicateSelectedElements() {
  if (!draft.value || !Array.isArray(draft.value.elements)) return false;
  const selected = selectedElements.value;
  if (!selected.length) return false;
  const selectedIds = new Set(selected.map((el) => el.id));
  const roots = selected.filter((el) => !el.parent_id || !selectedIds.has(el.parent_id));
  const inserts = [];
  const copyRoots = [];
  const cloneOne = (source, parentId, offset) => {
    const copy = JSON.parse(JSON.stringify(source));
    copy.id = nextElementId(source.type);
    copy.parent_id = parentId || "";
    copy.locked = false;
    if (offset) {
      const bounds = elementBoundsFor(source);
      const w = Math.max(1, Number(copy.w_mm) || 1);
      const h = Math.max(0.5, Number(copy.h_mm) || 0.5);
      copy.x_mm = Math.round(Math.max(0, Math.min(Math.max(0, bounds.w - w), (Number(copy.x_mm) || 0) + 4)) * 10) / 10;
      copy.y_mm = Math.round(Math.max(0, Math.min(Math.max(0, bounds.h - h), (Number(copy.y_mm) || 0) + 4)) * 10) / 10;
    }
    return copy;
  };
  const cloneTree = (source, parentId, offset) => {
    const copy = cloneOne(source, parentId, offset);
    inserts.push(copy);
    if (source.type === "group") {
      for (const child of elementList.value.filter((el) => el && el.parent_id === source.id)) {
        cloneTree(child, copy.id, false);
      }
    }
    return copy;
  };
  for (const source of roots) {
    if (!source) continue;
    const copy = cloneTree(source, source.parent_id || "", true);
    copyRoots.push(copy);
  }
  if (!inserts.length) return false;
  if (elementList.value.length + inserts.length > elementLimit.value) {
    showToast(`${localize("Máximo de elementos")}: ${elementLimit.value}`, "error");
    return false;
  }
  const lastIndex = elementList.value.reduce((max, el, index) => (el && roots.some((root) => root.id === el.id) ? index : max), 0);
  elementList.value.splice(lastIndex + 1, 0, ...inserts);
  flushElementNudgeTimer();
  selectedLayoutBlock.value = "";
  setElementSelection(copyRoots.map((el) => el.id), copyRoots[copyRoots.length - 1]?.id || copyRoots[0]?.id || "");
  invalidatePreview();
  return true;
}

  return {
    alignSelectedElements,
    centerSelectedElement,
    distributeSelectedElements,
    duplicateSelectedElements,
    elementCanFreeMove,
    moveSelectedElementLayer,
    removeSelectedElements,
    resetSelectedElementPosition,
    setSelectedElementsLocked,
  };
}
