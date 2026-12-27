import { computed, ref, watch } from "vue";
import { localize } from "./useI18n";
import { qrMatrix } from "../utils/print/qr";
import { isEditableTarget } from "./useDraftHistory";
import { useElementSnippets } from "./useElementSnippets";
import { useElementActions } from "./useElementActions";

/**
 * 打印模板自由元素编辑器：元素元数据、派生列表、选择/多选、增删复制、
 * 属性与几何更新、片段、批量操作、键盘微调以及发布前检查。
 */
export function usePrintTemplateElements({
  A4_LAYOUT_BLOCKS,
  A4_POSITION_DOCS,
  PDF_FREE_LAYOUT_PAPERS,
  a4ContentSize,
  activateElementLayout,
  blockLabel,
  current,
  draft,
  editPageForElement,
  editorOpen,
  ensurePreviewPageForElement,
  family,
  focusBlock,
  frozenPreviewHtml,
  importReview,
  invalidatePreview,
  isA4LayoutTarget,
  isLabelLayoutTarget,
  isLayoutActive,
  meta,
  preflightOpen,
  previewEditPage,
  previewHtml,
  previewOverflowBlockTypes,
  previewPageCount,
  roundLayoutHalf,
  selectedElementId,
  selectedElementIds,
  selectedLayoutBlock,
  setPreviewEditPage,
  shortcutsOpen,
  showToast,
}) {
const elementSnippets = ref([]);
const snippetName = ref("");
let syncLayoutSelection = null;
let applyElementNudgeDom = null;
let elementNudgeTimer = null;
const ELEMENT_SNIPPET_STORAGE_KEY = "nova.print-element-snippets.v1";
const ELEMENT_SNIPPET_LIMIT = 20;
const ELEMENT_FALLBACK_DEFAULTS = {
  enabled: true,
  locked: false,
  page_scope: "first",
  parent_id: "",
  x_mm: 0,
  y_mm: 0,
  w_mm: 40,
  h_mm: 8,
  text: "",
  field: "",
  qr_content: "summary",
  qr_text: "",
  qr_ec: "M",
  line_style: "solid",
  group_layout: "free",
  shape: "rectangle",
  corner_radius_mm: 2,
  flip_h: false,
  flip_v: false,
  gap_mm: 2,
  font_size: 10,
  font_weight: "normal",
  underline: false,
  uppercase: false,
  align: "left",
  valign: "top",
  color: "#0f172a",
  background_color: "",
  border: false,
  border_width_mm: 0.3,
  border_color: "#cbd5e1",
  padding_mm: 0,
};
const ELEMENT_FALLBACK_TYPES = [
  { key: "text", label: "Texto libre" },
  { key: "field", label: "Campo de datos" },
  { key: "line", label: "Línea" },
  { key: "rect", label: "Rectángulo / fondo" },
  { key: "shape", label: "Forma / símbolo" },
  { key: "group", label: "Contenedor" },
];
const ELEMENT_SHAPE_FALLBACKS = [
  { key: "rectangle", label: "Rectángulo" },
  { key: "rounded_rect", label: "Rectángulo redondeado" },
  { key: "circle", label: "Círculo" },
  { key: "ellipse", label: "Elipse" },
  { key: "triangle", label: "Triángulo" },
  { key: "diamond", label: "Rombo" },
  { key: "check", label: "Marca de verificación" },
  { key: "cross", label: "Cruz" },
  { key: "arrow_right", label: "Flecha derecha" },
];
const ELEMENT_SYMBOL_SHAPES = ["check", "cross", "arrow_right"];
const ELEMENT_QR_CONTENT_FALLBACKS = [
  { key: "summary", label: "Resumen del documento" },
  { key: "doc_no", label: "Solo número de documento" },
  { key: "items", label: "Resumen de artículos" },
  { key: "company", label: "Datos de la empresa" },
  { key: "client", label: "Datos del cliente" },
  { key: "totals", label: "Totales" },
  { key: "payment", label: "Datos de pago" },
  { key: "custom", label: "Texto personalizado" },
];
const ELEMENT_QR_EC_OPTIONS = ["L", "M", "Q", "H"];
const ELEMENT_PAGE_SCOPE_FALLBACKS = [
  { key: "first", label: "Solo primera página" },
  { key: "all", label: "Todas las páginas" },
  { key: "last", label: "Solo última página" },
];
const ELEMENT_LAYOUT_FALLBACKS = [
  { key: "free", label: "Libre (coordenadas)" },
  { key: "row", label: "Fila horizontal" },
  { key: "column", label: "Columna vertical" },
];
const ELEMENT_ALIGN_OPTIONS = ["left", "center", "right"];
const ELEMENT_VALIGN_OPTIONS = ["top", "middle", "bottom"];
const ELEMENT_LINE_STYLE_OPTIONS = ["solid", "dashed", "dotted"];
let elementIdSeq = 0;
const elementMeta = computed(() => meta.value?.elements || {});
const elementTypeDefs = computed(() => elementMeta.value.types || ELEMENT_FALLBACK_TYPES);
const elementShapeDefs = computed(() => elementMeta.value.shapes || ELEMENT_SHAPE_FALLBACKS);
const elementFieldDefs = computed(() => elementMeta.value.fields || []);
const elementQrContentDefs = computed(() => elementMeta.value.qr_contents || ELEMENT_QR_CONTENT_FALLBACKS);
const elementPageScopeDefs = computed(() => elementMeta.value.page_scopes || ELEMENT_PAGE_SCOPE_FALLBACKS);
const elementLayoutDefs = computed(() => elementMeta.value.group_layouts || ELEMENT_LAYOUT_FALLBACKS);
const elementLimit = computed(() => Math.max(1, Number(elementMeta.value.limit) || 80));
const copyLayoutTargets = computed(() => {
  const cur = current.value;
  if (!cur || !elementsAvailable.value) return [];
  return A4_POSITION_DOCS.filter((docType) => {
    if (docType === cur.doc_type) return false;
    const def = meta.value?.doc_types?.[docType];
    if (!def) return false;
    const papers = def.papers || PDF_FREE_LAYOUT_PAPERS;
    const renderers = def.renderers || ["pdf"];
    return papers.includes(cur.paper) && renderers.includes(cur.renderer);
  });
});
const elementList = computed(() => {
  if (!draft.value || !Array.isArray(draft.value.elements)) return [];
  return draft.value.elements;
});
const elementsAvailable = computed(
  () =>
    Boolean(
      draft.value &&
        current.value &&
        current.value.renderer === "pdf" &&
        family.value === "pdf" &&
        PDF_FREE_LAYOUT_PAPERS.includes(current.value.paper) &&
        (elementMeta.value.doc_types || A4_POSITION_DOCS).includes(current.value.doc_type),
    ),
);
const orderedElementRows = computed(() => {
  const list = elementList.value;
  const ids = new Set(list.map((el) => el?.id));
  const roots = list.filter((el) => el && (!el.parent_id || !ids.has(el.parent_id)));
  const rows = [];
  for (const root of roots) {
    rows.push({ el: root, isChild: false });
    if (root.type === "group") {
      for (const child of list) {
        if (child && child.parent_id === root.id) rows.push({ el: child, isChild: true });
      }
    }
  }
  return rows;
});
const selectedElement = computed(() => {
  const id = selectedElementId.value;
  if (!id) return null;
  return elementList.value.find((el) => el && el.id === id) || null;
});
const selectedElementParent = computed(() => {
  const parentId = selectedElement.value?.parent_id;
  if (!parentId) return null;
  return elementList.value.find((el) => el && el.id === parentId) || null;
});
const isElementLocked = (el) => {
  if (!el) return false;
  if (el.locked) return true;
  if (!el.parent_id) return false;
  const parent = elementList.value.find((item) => item && item.id === el.parent_id);
  return Boolean(parent?.locked);
};
const selectedElementLocked = computed(() => isElementLocked(selectedElement.value));
const selectedElementAutoLayout = computed(() => {
  const parent = selectedElementParent.value;
  return Boolean(parent && ["row", "column"].includes(parent.group_layout));
});
const selectedElementIsRootOrFree = computed(() => {
  if (!selectedElement.value) return false;
  const parent = selectedElementParent.value;
  return !parent || parent.group_layout === "free";
});
const selectedElementLayerInfo = computed(() => {
  const el = selectedElement.value;
  if (!el) return { pos: -1, total: 0, isTop: true, isBottom: true };
  const parentId = el.parent_id || "";
  const siblings = elementList.value.filter((item) => item && (item.parent_id || "") === parentId);
  const pos = siblings.findIndex((item) => item.id === el.id);
  return {
    pos,
    total: siblings.length,
    isTop: pos < 0 || pos >= siblings.length - 1,
    isBottom: pos <= 0,
  };
});
const selectedElementBox = computed(() => {
  const el = selectedElement.value;
  if (!el) return null;
  const round = (n) => Math.round(n * 10) / 10;
  return {
    x_mm: round(Math.max(0, Number(el.x_mm) || 0)),
    y_mm: round(Math.max(0, Number(el.y_mm) || 0)),
    w_mm: round(Math.max(0, Number(el.w_mm) || 0)),
    h_mm: round(Math.max(0, Number(el.h_mm) || 0)),
  };
});
const elementTypeLabel = (type) => elementTypeDefs.value.find((item) => item.key === type)?.label || type;
const elementShapeLabel = (key) => elementShapeDefs.value.find((item) => item.key === key)?.label || key;
const elementFieldLabel = (key) => elementFieldDefs.value.find((item) => item.key === key)?.label || key;
const elementQrContentLabel = (key) => elementQrContentDefs.value.find((item) => item.key === key)?.label || key;
const isSymbolShape = (el) => Boolean(el && el.type === "shape" && ELEMENT_SYMBOL_SHAPES.includes(el.shape || "rectangle"));
const selectedQrTooSmall = computed(() => {
  const el = selectedElement.value;
  if (!el || el.type !== "field" || el.field !== "qr_code") return false;
  if (selectedElementAutoLayout.value) return false;
  const w = Number(selectedElementBox.value?.w_mm) || 0;
  const h = Number(selectedElementBox.value?.h_mm) || 0;
  return w > 0 && h > 0 && Math.min(w, h) < 18;
});
const selectedQrTextTooLong = computed(() => {
  const el = selectedElement.value;
  if (!el || el.type !== "field" || el.field !== "qr_code") return false;
  if ((el.qr_content || "summary") !== "custom") return false;
  const text = String(el.qr_text || "").trim();
  if (!text) return false;
  const ec = ELEMENT_QR_EC_OPTIONS.includes(el.qr_ec) ? el.qr_ec : "M";
  return !qrMatrix(text, ec);
});
const elementLayoutLabel = (key) => elementLayoutDefs.value.find((item) => item.key === key)?.label || key;
const elementChoiceLabel = (value) =>
  ({
    solid: "Línea continua",
    dashed: "Línea discontinua",
    dotted: "Línea de puntos",
    free: "Libre (coordenadas)",
    row: "Fila horizontal",
    column: "Columna vertical",
    left: "Izquierda",
    center: "Centro",
    right: "Derecha",
    top: "Arriba",
    middle: "Medio",
    bottom: "Abajo",
    normal: "Normal",
    bold: "Negrita",
  })[value] || value;
const elementLabel = (el) => {
  if (!el) return "";
  if (el.type === "text") {
    const raw = String(el.text || "").trim().replace(/\s+/g, " ");
    return raw ? (raw.length > 22 ? `${raw.slice(0, 22)}…` : raw) : localize("Texto libre");
  }
  if (el.type === "field") {
    const label = localize(elementFieldLabel(el.field || "doc_no"));
    if (el.field === "qr_code") return `${label} · ${localize(elementQrContentLabel(el.qr_content || "summary"))}`;
    return label;
  }
  if (el.type === "shape") return `${localize(elementTypeLabel("shape"))} · ${localize(elementShapeLabel(el.shape || "rectangle"))}`;
  if (el.type === "group") return `${localize(elementTypeLabel("group"))} · ${localize(elementLayoutLabel(el.group_layout || "free"))}`;
  return localize(elementTypeLabel(el.type || "text"));
};
const nextElementId = (type) => {
  const existing = new Set(elementList.value.map((el) => el?.id));
  let id = "";
  do {
    elementIdSeq += 1;
    id = `el_${type}_${Date.now().toString(36)}_${elementIdSeq}`;
  } while (existing.has(id));
  return id;
};
const clampElementNumber = (value, min, max, fallback) => {
  const raw = Number(value);
  if (!Number.isFinite(raw)) return fallback;
  return Math.round(Math.max(min, Math.min(max, raw)) * 10) / 10;
};
function createElementRecord(type, parentId = "") {
  const defaults = { ...ELEMENT_FALLBACK_DEFAULTS, ...(elementMeta.value.defaults || {}) };
  const el = {
    ...defaults,
    id: nextElementId(type),
    type,
    enabled: true,
    parent_id: parentId || "",
  };
  el.text = type === "text" ? "Texto" : "";
  el.field = type === "field" ? "doc_no" : "";
  el.w_mm = type === "line" ? 80 : type === "rect" ? 50 : type === "shape" ? 18 : type === "group" ? 90 : 55;
  el.h_mm = type === "line" ? 4 : type === "rect" ? 14 : type === "shape" ? 18 : type === "group" ? 28 : 8;
  if (type === "shape") {
    el.shape = "rectangle";
    el.background_color = "#f1f5f9";
    el.border = true;
    el.border_color = "#94a3b8";
    el.border_width_mm = 0.3;
  }
  const parent = parentId ? elementList.value.find((item) => item && item.id === parentId) : null;
  if (parent) {
    const layoutMode = parent.group_layout || "free";
    if (layoutMode === "free") {
      const siblings = elementList.value.filter((item) => item && item.parent_id === parentId);
      const index = siblings.length;
      el.x_mm = 4 + (index % 4) * 4;
      el.y_mm = 4 + (index % 6) * 5;
      el.w_mm = type === "line" ? 32 : type === "rect" ? 28 : type === "shape" ? 12 : 35;
      el.h_mm = type === "line" ? 4 : type === "rect" ? 10 : type === "shape" ? 12 : 7;
    } else {
      el.x_mm = 0;
      el.y_mm = 0;
      el.w_mm = 0;
      el.h_mm = 0;
    }
  } else {
    const rootCount = elementList.value.filter((item) => item && !item.parent_id).length;
    const contentW = a4ContentSize.value.w;
    const contentH = a4ContentSize.value.h;
    el.x_mm = Math.max(0, Math.min(Math.max(0, contentW - el.w_mm), 10 + (rootCount % 5) * 7));
    el.y_mm = Math.max(0, Math.min(Math.max(0, contentH - el.h_mm), 10 + (rootCount % 7) * 9));
  }
  return el;
}
function addElement(type, parentId = "") {
  if (!draft.value || !elementsAvailable.value) return;
  if (elementList.value.length >= elementLimit.value) {
    showToast(`${localize("Máximo de elementos")}: ${elementLimit.value}`, "error");
    return;
  }
  const parent = parentId ? elementList.value.find((el) => el && el.id === parentId) : null;
  if (parentId && (!parent || parent.type !== "group")) return;
  if (parentId && type === "group") return;
  if (!Array.isArray(draft.value.elements)) draft.value.elements = [];
  const el = createElementRecord(type, parentId);
  if (!parent && previewPageCount.value > 1 && previewEditPage.value > 1) {
    el.page_scope = previewEditPage.value >= previewPageCount.value ? "last" : "all";
  }
  draft.value.elements.push(el);
  selectedLayoutBlock.value = "";
  setElementSelection([el.id], el.id);
  activateElementLayout();
  invalidatePreview();
}
function duplicateElement(id) {
  const source = elementList.value.find((el) => el && el.id === id);
  if (!source || elementList.value.length >= elementLimit.value) return;
  const cloneOne = (el, parentId) => {
    const copy = JSON.parse(JSON.stringify(el));
    copy.id = nextElementId(el.type);
    copy.parent_id = parentId || "";
    copy.locked = false;
    if (!el.parent_id || parentId === el.parent_id) {
      copy.x_mm = Math.max(0, Number(copy.x_mm) || 0) + 4;
      copy.y_mm = Math.max(0, Number(copy.y_mm) || 0) + 4;
    }
    return copy;
  };
  const copy = cloneOne(source, source.parent_id || "");
  const inserts = [copy];
  if (source.type === "group") {
    for (const child of elementList.value.filter((el) => el && el.parent_id === source.id)) {
      inserts.push(cloneOne(child, copy.id));
    }
  }
  const index = elementList.value.findIndex((el) => el && el.id === id);
  elementList.value.splice(index + 1, 0, ...inserts.slice(0, Math.max(0, elementLimit.value - elementList.value.length)));
  selectedLayoutBlock.value = "";
  setElementSelection([copy.id], copy.id);
  invalidatePreview();
}
function toggleElementLock(id) {
  const el = elementList.value.find((item) => item && item.id === id);
  if (!el) return;
  updateElement(id, "locked", !el.locked);
}
function removeElement(id) {
  if (!draft.value || !Array.isArray(draft.value.elements)) return;
  const target = elementList.value.find((el) => el && el.id === id);
  if (isElementLocked(target)) {
    showToast(localize("El elemento está bloqueado. Desbloquéelo antes de eliminarlo."), "error");
    return;
  }
  draft.value.elements = draft.value.elements.filter((el) => el && el.id !== id && el.parent_id !== id);
  const remaining = (selectedElementIds.value.length ? selectedElementIds.value : selectedElementId.value ? [selectedElementId.value] : []).filter((item) => item !== id);
  setElementSelection(remaining, selectedElementId.value === id ? remaining[remaining.length - 1] || "" : selectedElementId.value);
  invalidatePreview();
}
function moveElement(id, delta) {
  const list = elementList.value;
  const target = list.find((el) => el && el.id === id);
  if (!target) return;
  const parentId = target.parent_id || "";
  const siblings = list.filter((el) => el && (el.parent_id || "") === parentId);
  const pos = siblings.findIndex((el) => el.id === id);
  const nextPos = pos + delta;
  if (nextPos < 0 || nextPos >= siblings.length) return;
  const aIndex = list.indexOf(siblings[pos]);
  const bIndex = list.indexOf(siblings[nextPos]);
  [list[aIndex], list[bIndex]] = [list[bIndex], list[aIndex]];
  invalidatePreview();
}
function setElementSelection(ids, primaryId = "") {
  const validSet = new Set(elementList.value.filter((el) => el && el.id).map((el) => el.id));
  const next = [];
  for (const id of ids || []) {
    if (id && validSet.has(id) && !next.includes(id)) next.push(id);
  }
  selectedElementIds.value = next;
  const primary = primaryId && next.includes(primaryId) ? primaryId : next[next.length - 1] || "";
  selectedElementId.value = primary;
}
function clearElementSelection() {
  setElementSelection([], "");
}
function toggleElementSelection(id) {
  if (!id) return;
  const cur = selectedElementIds.value;
  if (cur.includes(id)) {
    if (cur.length <= 1) {
      setElementSelection(cur, id);
      return;
    }
    const next = cur.filter((item) => item !== id);
    setElementSelection(next, next[next.length - 1] || "");
    return;
  }
  setElementSelection([...cur, id], id);
}
function selectElement(id, ev = null) {
  if (!id) {
    clearElementSelection();
    return;
  }
  selectedLayoutBlock.value = "";
  const additive = Boolean(ev && (ev.shiftKey || ev.metaKey || ev.ctrlKey));
  if (additive) toggleElementSelection(id);
  else setElementSelection([id], id);
  if (selectedElementId.value) {
    activateElementLayout();
    ensurePreviewPageForElement(elementList.value.find((el) => el && el.id === selectedElementId.value));
  }
}
function selectLayoutBlock(type) {
  selectedLayoutBlock.value = type || "";
  clearElementSelection();
  syncLayoutSelection?.([]);
  if (type && isA4LayoutTarget.value && previewEditPage.value > 1) setPreviewEditPage(1);
}
watch(
  () => [selectedElementId.value, selectedElementIds.value.join(",")],
  () => {
    const ids = selectedElementIds.value.length
      ? selectedElementIds.value
      : selectedElementId.value
        ? [selectedElementId.value]
        : [];
    if (selectedElementIds.value.length && selectedElementId.value && !selectedElementIds.value.includes(selectedElementId.value)) {
      setElementSelection([...selectedElementIds.value, selectedElementId.value], selectedElementId.value);
      return;
    }
    if (selectedElementId.value && !selectedElementIds.value.includes(selectedElementId.value)) {
      setElementSelection([selectedElementId.value], selectedElementId.value);
      return;
    }
    syncLayoutSelection?.(ids);
  },
);
const selectedElements = computed(() => {
  const ids = selectedElementIds.value.length
    ? selectedElementIds.value
    : selectedElementId.value
      ? [selectedElementId.value]
      : [];
  return ids.map((id) => elementList.value.find((el) => el && el.id === id)).filter(Boolean);
});
const hasUnlockedSelected = computed(() => selectedElements.value.some((el) => !isElementLocked(el)));
const hasLockedSelected = computed(() => selectedElements.value.some((el) => isElementLocked(el)));
const elementPaddingMm = (el) => Math.max(0, Math.min(8, Number(el?.padding_mm) || 0));
const elementBorderMm = (el) => (el?.border ? Math.max(0.1, Math.min(2, Number(el.border_width_mm) || 0.3)) : 0);
function elementBoundsFor(el) {
  if (!el || !el.parent_id) return { w: a4ContentSize.value.w, h: a4ContentSize.value.h };
  const parent = elementList.value.find((item) => item && item.id === el.parent_id);
  if (!parent) return { w: a4ContentSize.value.w, h: a4ContentSize.value.h };
  const inset = elementPaddingMm(parent) + elementBorderMm(parent);
  return {
    w: Math.max(1, (Number(parent.w_mm) || 0) - inset * 2),
    h: Math.max(0.5, (Number(parent.h_mm) || 0) - inset * 2),
  };
}
const selectedElementBounds = computed(() => elementBoundsFor(selectedElement.value));
const preflightIssues = computed(() => {
  const issues = [];
  if (!draft.value || !current.value) return issues;
  const visibleBlockTypes = new Set(
    (draft.value.blocks || [])
      .filter((block) => block && block.enabled !== false && A4_LAYOUT_BLOCKS.includes(block.type))
      .map((block) => block.type),
  );
  for (const blockType of previewOverflowBlockTypes.value) {
    if (!visibleBlockTypes.has(blockType)) continue;
    issues.push({
      id: `block-overflow:${blockType}`,
      severity: "warning",
      kind: "block",
      blockType,
      messageKey: "El bloque se desborda del área asignada",
      detail: localize(blockLabel(blockType)),
    });
  }
  const allElements = Array.isArray(draft.value.elements) ? draft.value.elements.filter((el) => el && typeof el === "object") : [];
  const enabledElements = allElements.filter((el) => el.enabled !== false);
  if (elementsAvailable.value) {
    const byId = new Map(allElements.map((el) => [el.id, el]));
    for (const el of enabledElements) {
      const parent = el.parent_id ? byId.get(el.parent_id) : null;
      const autoLayout = Boolean(parent && ["row", "column"].includes(parent.group_layout));
      if (!autoLayout) {
        const bounds = elementBoundsFor(el);
        const x = Number(el.x_mm) || 0;
        const y = Number(el.y_mm) || 0;
        const w = Math.max(0, Number(el.w_mm) || 0);
        const h = Math.max(0, Number(el.h_mm) || 0);
        const outside = x < -0.05 || y < -0.05 || x + w > bounds.w + 0.25 || y + h > bounds.h + 0.25;
        if (outside) {
          issues.push({
            id: `${parent ? "element-container" : "element-page"}:${el.id}`,
            severity: "error",
            kind: "element",
            elementId: el.id,
            messageKey: parent ? "El elemento se sale de su contenedor" : "El elemento sale del área imprimible de la página",
            detail: elementLabel(el),
          });
        }
      }
      if (el.type === "field" && el.field === "qr_code") {
        if ((el.qr_content || "summary") === "custom") {
          const text = String(el.qr_text || "").trim();
          if (text) {
            const ec = ELEMENT_QR_EC_OPTIONS.includes(el.qr_ec) ? el.qr_ec : "M";
            if (!qrMatrix(text, ec)) {
              issues.push({
                id: `element-qr-long:${el.id}`,
                severity: "error",
                kind: "element",
                elementId: el.id,
                messageKey: "二维码内容过长，无法生成，请缩短内容或降低纠错级别。",
                detail: elementLabel(el),
              });
            }
          }
        }
        if (!autoLayout) {
          const minSide = Math.min(Number(el.w_mm) || 0, Number(el.h_mm) || 0);
          if (minSide > 0 && minSide < 18) {
            issues.push({
              id: `element-qr-small:${el.id}`,
              severity: "warning",
              kind: "element",
              elementId: el.id,
              messageKey: "二维码尺寸小于 18 mm，打印后可能难以扫码。",
              detail: elementLabel(el),
              meta: `${Math.round(minSide * 10) / 10} mm`,
            });
          }
        }
      }
      if (el.type === "text" || (el.type === "field" && el.field !== "qr_code")) {
        const fontSize = Number(el.font_size);
        if (Number.isFinite(fontSize) && fontSize > 0 && fontSize < 6) {
          issues.push({
            id: `element-font:${el.id}`,
            severity: "warning",
            kind: "element",
            elementId: el.id,
            messageKey: "El tamaño de letra es muy pequeño para imprimir",
            detail: elementLabel(el),
            meta: `${fontSize} pt`,
          });
        }
      }
    }
    for (const group of enabledElements.filter((el) => el.type === "group")) {
      const layout = group.group_layout || "free";
      if (layout !== "row" && layout !== "column") continue;
      const children = enabledElements.filter((child) => child.parent_id === group.id);
      if (children.length < 2) continue;
      const sizes = children.map((child) => Number(layout === "row" ? child.w_mm : child.h_mm) || 0);
      if (!sizes.every((size) => size > 0)) continue;
      const inset = elementPaddingMm(group) + elementBorderMm(group);
      const innerW = Math.max(1, (Number(group.w_mm) || 0) - inset * 2);
      const innerH = Math.max(0.5, (Number(group.h_mm) || 0) - inset * 2);
      const gap = Math.max(0, Math.min(20, Number(group.gap_mm) || 0));
      const total = sizes.reduce((sum, size) => sum + size, 0) + gap * (children.length - 1);
      const limit = layout === "row" ? innerW : innerH;
      if (total > limit + 0.25) {
        issues.push({
          id: `group-overflow:${group.id}`,
          severity: "warning",
          kind: "element",
          elementId: group.id,
          messageKey: "El contenido del contenedor supera su tamaño",
          detail: elementLabel(group),
        });
      }
    }
  }
  const hasVisibleBlock = (draft.value.blocks || []).some((block) => block && block.enabled !== false);
  if (!hasVisibleBlock && !enabledElements.length) {
    issues.push({
      id: "template-empty",
      severity: "warning",
      kind: "template",
      messageKey: "La plantilla no tiene contenido visible",
      detail: "",
    });
  }
  issues.sort((a, b) => (a.severity === "error" ? 0 : 1) - (b.severity === "error" ? 0 : 1));
  return issues;
});
const preflightErrorCount = computed(() => preflightIssues.value.filter((issue) => issue.severity === "error").length);
const preflightWarningCount = computed(() => preflightIssues.value.filter((issue) => issue.severity === "warning").length);
function focusPreflightIssue(issue) {
  if (!issue) return;
  if (issue.kind === "element" && issue.elementId) {
    selectElement(issue.elementId);
    return;
  }
  if (issue.kind === "block" && issue.blockType) {
    activateElementLayout();
    selectLayoutBlock(issue.blockType);
    focusBlock(issue.blockType);
  }
}
const {
  deleteSnippet,
  exportElementSnippets,
  importElementContext,
  insertSnippet,
  loadElementSnippets,
  onSnippetImportFile,
  persistElementSnippets,
  saveSelectionAsSnippet,
} = useElementSnippets({
  ELEMENT_FALLBACK_DEFAULTS,
  ELEMENT_SNIPPET_LIMIT,
  ELEMENT_SNIPPET_STORAGE_KEY,
  a4ContentSize,
  activateElementLayout,
  draft,
  elementFieldDefs,
  elementLimit,
  elementList,
  elementMeta,
  elementSnippets,
  elementTypeDefs,
  elementsAvailable,
  importReview,
  invalidatePreview,
  nextElementId,
  previewEditPage,
  previewPageCount,
  selectedElementId,
  selectedElementIds,
  selectedLayoutBlock,
  setElementSelection,
  showToast,
  snippetName,
});

const {
  alignSelectedElements,
  centerSelectedElement,
  distributeSelectedElements,
  duplicateSelectedElements,
  elementCanFreeMove,
  moveSelectedElementLayer,
  removeSelectedElements,
  resetSelectedElementPosition,
  setSelectedElementsLocked,
} = useElementActions({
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
  roundLayoutHalf: (...args) => roundLayoutHalf(...args),
  selectedElement,
  selectedElementIsRootOrFree,
  selectedElements,
  selectedLayoutBlock,
  setElementSelection,
  showToast,
});

function scheduleElementPreviewRefresh() {
  if (elementNudgeTimer) clearTimeout(elementNudgeTimer);
  elementNudgeTimer = setTimeout(() => {
    elementNudgeTimer = null;
    invalidatePreview();
  }, 260);
}
function flushElementNudgeTimer() {
  if (elementNudgeTimer) {
    clearTimeout(elementNudgeTimer);
    elementNudgeTimer = null;
  }
}
function nudgeSelectedElements(dx, dy) {
  if (!draft.value || !Array.isArray(draft.value.elements)) return false;
  const selected = selectedElements.value;
  if (!selected.length) return false;
  const selectedIds = new Set(selected.map((el) => el.id));
  const frozenHtmlBefore = frozenPreviewHtml.value === null ? previewHtml.value : frozenPreviewHtml.value;
  const moves = [];
  for (const el of selected) {
    if (!elementCanFreeMove(el)) continue;
    if (el.parent_id && selectedIds.has(el.parent_id)) continue;
    const bounds = elementBoundsFor(el);
    const w = Math.max(1, Number(el.w_mm) || 1);
    const h = Math.max(0.5, Number(el.h_mm) || 0.5);
    const maxX = Math.max(0, bounds.w - Math.min(w, bounds.w));
    const maxY = Math.max(0, bounds.h - Math.min(h, bounds.h));
    const oldX = Number(el.x_mm) || 0;
    const oldY = Number(el.y_mm) || 0;
    const nx = Math.round(Math.max(0, Math.min(maxX, oldX + dx)) * 10) / 10;
    const ny = Math.round(Math.max(0, Math.min(maxY, oldY + dy)) * 10) / 10;
    if (nx === oldX && ny === oldY) continue;
    el.x_mm = nx;
    el.y_mm = ny;
    moves.push({ el, x: nx, y: ny, w, h });
  }
  if (!moves.length) return false;
  // 连续方向键微调期间冻结 iframe 重载，先原位更新画布与选中框，停止按键后再统一刷新。
  frozenPreviewHtml.value = frozenHtmlBefore;
  if (applyElementNudgeDom) applyElementNudgeDom(moves);
  scheduleElementPreviewRefresh();
  return true;
}
function onShortcutsKeydown(e) {
  if (!editorOpen.value || importReview.value || isEditableTarget(e.target)) return;
  const key = String(e.key || "");
  const isQuestionMark = key === "?" || (e.code === "Slash" && e.shiftKey);
  if (isQuestionMark && !e.ctrlKey && !e.metaKey && !e.altKey) {
    e.preventDefault();
    if (!e.repeat) shortcutsOpen.value = !shortcutsOpen.value;
    return;
  }
  if (key === "Escape" && shortcutsOpen.value) {
    e.preventDefault();
    shortcutsOpen.value = false;
    return;
  }
  if (key === "Escape" && preflightOpen.value) {
    e.preventDefault();
    preflightOpen.value = false;
  }
}
function onElementKeydown(e) {
  if (!editorOpen.value || shortcutsOpen.value || importReview.value || !isLayoutActive.value || isLabelLayoutTarget.value) return;
  if (isEditableTarget(e.target)) return;
  const mod = Boolean(e.ctrlKey || e.metaKey);
  const key = String(e.key || "").toLowerCase();
  if (preflightOpen.value && key === "escape") return;
  if (mod && !e.altKey && key === "d") {
    if (!selectedElements.value.length) return;
    e.preventDefault();
    if (!e.repeat) duplicateSelectedElements();
    return;
  }
  if (mod || e.altKey) return;
  if (key === "escape") {
    if (!selectedElements.value.length && !selectedLayoutBlock.value) return;
    e.preventDefault();
    selectedLayoutBlock.value = "";
    clearElementSelection();
    syncLayoutSelection?.([]);
    return;
  }
  if (key === "delete" || key === "backspace") {
    if (!selectedElements.value.length) return;
    e.preventDefault();
    if (!e.repeat) removeSelectedElements();
    return;
  }
  const arrows = {
    arrowleft: [-1, 0],
    arrowright: [1, 0],
    arrowup: [0, -1],
    arrowdown: [0, 1],
  };
  const dir = arrows[key];
  if (!dir) return;
  if (!selectedElements.value.length) return;
  e.preventDefault();
  const step = e.shiftKey ? 2.5 : 0.5;
  nudgeSelectedElements(dir[0] * step, dir[1] * step);
}
function updateElement(id, key, value) {
  const el = elementList.value.find((item) => item && item.id === id);
  if (!el) return;
  if (key === "text") el.text = String(value ?? "").slice(0, 300);
  else if (key === "page_scope") {
    el.page_scope = ["first", "all", "last"].includes(value) ? value : "first";
    if (previewPageCount.value > 1) {
      const targetPage = editPageForElement(el);
      if (targetPage) previewEditPage.value = targetPage;
    }
  }
  else if (key === "field") {
    el.field = String(value || "");
    if (el.type === "field" && el.field === "qr_code") {
      const parent = el.parent_id ? elementList.value.find((item) => item && item.id === el.parent_id) : null;
      const autoLayout = Boolean(parent && ["row", "column"].includes(parent.group_layout));
      if (!autoLayout && Number(el.w_mm) <= 55 && Number(el.h_mm) <= 10) {
        const contentW = a4ContentSize.value.w;
        const contentH = a4ContentSize.value.h;
        const side = Math.min(24, contentW, contentH);
        el.w_mm = side;
        el.h_mm = side;
        if (!parent) {
          el.x_mm = Math.min(Math.max(0, Number(el.x_mm) || 0), Math.max(0, contentW - side));
          el.y_mm = Math.min(Math.max(0, Number(el.y_mm) || 0), Math.max(0, contentH - side));
        }
      }
    }
  }
  else if (key === "qr_content") el.qr_content = ["summary", "doc_no", "items", "company", "client", "totals", "payment", "custom"].includes(value) ? value : "summary";
  else if (key === "qr_ec") el.qr_ec = ELEMENT_QR_EC_OPTIONS.includes(value) ? value : "M";
  else if (key === "qr_text") el.qr_text = String(value ?? "").slice(0, 500);
  else if (key === "line_style") el.line_style = ELEMENT_LINE_STYLE_OPTIONS.includes(value) ? value : "solid";
  else if (key === "group_layout") el.group_layout = ["free", "row", "column"].includes(value) ? value : "free";
  else if (key === "shape") {
    const keys = elementShapeDefs.value.map((item) => item.key);
    const nextShape = keys.includes(value) ? value : "rectangle";
    el.shape = nextShape;
    if (ELEMENT_SYMBOL_SHAPES.includes(nextShape)) {
      el.background_color = "";
      el.border = false;
    } else if (!el.background_color && !el.border) {
      el.background_color = "#f1f5f9";
      el.border = true;
    }
  }
  else if (key === "font_weight") el.font_weight = value === "bold" ? "bold" : "normal";
  else if (key === "align") el.align = ELEMENT_ALIGN_OPTIONS.includes(value) ? value : "left";
  else if (key === "valign") el.valign = ELEMENT_VALIGN_OPTIONS.includes(value) ? value : "top";
  else if (["underline", "uppercase", "border", "enabled", "locked", "flip_h", "flip_v"].includes(key)) el[key] = Boolean(value);
  else if (key === "color" || key === "border_color") {
    if (/^#[0-9a-fA-F]{6}$/.test(String(value || ""))) el[key] = String(value).toLowerCase();
  } else if (key === "background_color") {
    if (value === "") el.background_color = "";
    else if (/^#[0-9a-fA-F]{6}$/.test(String(value))) el.background_color = String(value).toLowerCase();
  } else if (key === "font_size") el.font_size = clampElementNumber(value, 5, 40, 10);
  else if (key === "gap_mm") el.gap_mm = clampElementNumber(value, 0, 20, 2);
  else if (key === "corner_radius_mm") el.corner_radius_mm = clampElementNumber(value, 0, 20, 2);
  else if (key === "padding_mm") el.padding_mm = clampElementNumber(value, 0, 8, 0);
  else if (key === "border_width_mm") el.border_width_mm = clampElementNumber(value, 0.1, 2, 0.3);
  else return;
  invalidatePreview();
}
function updateElementGeometry(id, key, value) {
  const el = elementList.value.find((item) => item && item.id === id);
  if (!el || isElementLocked(el)) return;
  const parent = el.parent_id ? elementList.value.find((item) => item && item.id === el.parent_id) : null;
  const autoLayout = Boolean(parent && ["row", "column"].includes(parent.group_layout));
  const bounds = elementBoundsFor(el);
  const maxW = bounds.w;
  const maxH = bounds.h;
  if (autoLayout) {
    if (key === "w_mm") el.w_mm = clampElementNumber(value, 0, maxW, 0);
    else if (key === "h_mm") el.h_mm = clampElementNumber(value, 0, maxH, 0);
    else return;
    invalidatePreview();
    return;
  }
  const box = {
    x_mm: Math.max(0, Number(el.x_mm) || 0),
    y_mm: Math.max(0, Number(el.y_mm) || 0),
    w_mm: Math.max(1, Number(el.w_mm) || 1),
    h_mm: Math.max(0.5, Number(el.h_mm) || 0.5),
  };
  if (key === "x_mm") {
    box.x_mm = Math.max(0, Math.min(maxW - 1, Number(value) || 0));
    box.w_mm = Math.min(box.w_mm, maxW - box.x_mm);
  } else if (key === "y_mm") {
    box.y_mm = Math.max(0, Math.min(maxH - 0.5, Number(value) || 0));
    box.h_mm = Math.min(box.h_mm, maxH - box.y_mm);
  } else if (key === "w_mm") {
    box.w_mm = Math.max(1, Math.min(maxW - box.x_mm, Number(value) || 1));
  } else if (key === "h_mm") {
    box.h_mm = Math.max(0.5, Math.min(maxH - box.y_mm, Number(value) || 0.5));
  } else return;
  el.x_mm = Math.round(box.x_mm * 10) / 10;
  el.y_mm = Math.round(box.y_mm * 10) / 10;
  el.w_mm = Math.round(box.w_mm * 10) / 10;
  el.h_mm = Math.round(box.h_mm * 10) / 10;
  invalidatePreview();
}

  const setApplyElementNudgeDom = (fn) => {
    applyElementNudgeDom = fn;
  };
  const setSyncLayoutSelection = (fn) => {
    syncLayoutSelection = fn;
  };

  return {
    ELEMENT_FALLBACK_DEFAULTS,
    ELEMENT_FALLBACK_TYPES,
    ELEMENT_SHAPE_FALLBACKS,
    ELEMENT_SYMBOL_SHAPES,
    ELEMENT_QR_CONTENT_FALLBACKS,
    ELEMENT_QR_EC_OPTIONS,
    ELEMENT_PAGE_SCOPE_FALLBACKS,
    ELEMENT_LAYOUT_FALLBACKS,
    ELEMENT_ALIGN_OPTIONS,
    ELEMENT_VALIGN_OPTIONS,
    ELEMENT_LINE_STYLE_OPTIONS,
    ELEMENT_SNIPPET_STORAGE_KEY,
    ELEMENT_SNIPPET_LIMIT,
    elementSnippets,
    snippetName,
    elementMeta,
    elementTypeDefs,
    elementShapeDefs,
    elementFieldDefs,
    elementQrContentDefs,
    elementPageScopeDefs,
    elementLayoutDefs,
    elementLimit,
    copyLayoutTargets,
    elementList,
    elementsAvailable,
    orderedElementRows,
    selectedElement,
    selectedElementParent,
    isElementLocked,
    selectedElementLocked,
    selectedElementAutoLayout,
    selectedElementIsRootOrFree,
    selectedElementLayerInfo,
    selectedElementBox,
    elementTypeLabel,
    elementShapeLabel,
    elementFieldLabel,
    elementQrContentLabel,
    isSymbolShape,
    selectedQrTooSmall,
    selectedQrTextTooLong,
    elementLayoutLabel,
    elementChoiceLabel,
    elementLabel,
    nextElementId,
    createElementRecord,
    addElement,
    duplicateElement,
    toggleElementLock,
    removeElement,
    moveElement,
    setElementSelection,
    clearElementSelection,
    toggleElementSelection,
    selectElement,
    selectLayoutBlock,
    selectedElements,
    hasUnlockedSelected,
    hasLockedSelected,
    elementPaddingMm,
    elementBorderMm,
    elementBoundsFor,
    selectedElementBounds,
    preflightIssues,
    preflightErrorCount,
    preflightWarningCount,
    focusPreflightIssue,
    deleteSnippet,
    exportElementSnippets,
    importElementContext,
    insertSnippet,
    loadElementSnippets,
    onSnippetImportFile,
    persistElementSnippets,
    saveSelectionAsSnippet,
    alignSelectedElements,
    centerSelectedElement,
    distributeSelectedElements,
    duplicateSelectedElements,
    elementCanFreeMove,
    moveSelectedElementLayer,
    removeSelectedElements,
    resetSelectedElementPosition,
    setSelectedElementsLocked,
    scheduleElementPreviewRefresh,
    flushElementNudgeTimer,
    nudgeSelectedElements,
    onShortcutsKeydown,
    onElementKeydown,
    updateElement,
    updateElementGeometry,
    setApplyElementNudgeDom,
    setSyncLayoutSelection,
  };
}
