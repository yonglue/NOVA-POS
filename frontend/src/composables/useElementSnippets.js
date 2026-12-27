import { localize } from "./useI18n";
import { normalizeImportedSnippets as normalizeSnippetList } from "../utils/print/templateImport";

/**
 * Manages saved element snippets (localStorage persistence, import/export,
 * insertion into the active draft).
 */
export function useElementSnippets(ctx) {
  const {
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
    snippetImportInput,
    snippetName,
  } = ctx;

function loadElementSnippets() {
  try {
    const raw = window.localStorage.getItem(ELEMENT_SNIPPET_STORAGE_KEY);
    const parsed = raw ? JSON.parse(raw) : [];
    if (!Array.isArray(parsed)) {
      elementSnippets.value = [];
      return;
    }
    elementSnippets.value = parsed
      .filter((item) => item && typeof item.name === "string" && Array.isArray(item.elements) && item.elements.length)
      .slice(0, ELEMENT_SNIPPET_LIMIT);
  } catch {
    elementSnippets.value = [];
  }
}
function persistElementSnippets() {
  try {
    window.localStorage.setItem(ELEMENT_SNIPPET_STORAGE_KEY, JSON.stringify(elementSnippets.value.slice(0, ELEMENT_SNIPPET_LIMIT)));
  } catch {
    // 本地存储不可用时片段仅在当前会话保留。
  }
}
function saveSelectionAsSnippet() {
  if (!draft.value || !Array.isArray(draft.value.elements)) return;
  const name = String(snippetName.value || "").trim().slice(0, 30);
  if (!name) {
    showToast(localize("Escriba un nombre para el fragmento"), "error");
    return;
  }
  const selectedIds = new Set(selectedElementIds.value.length ? selectedElementIds.value : selectedElementId.value ? [selectedElementId.value] : []);
  const selected = elementList.value.filter((el) => el && selectedIds.has(el.id));
  if (!selected.length) {
    showToast(localize("Seleccione al menos un elemento"), "error");
    return;
  }
  const include = new Set();
  const collectWithDescendants = (el) => {
    if (!el || include.has(el.id)) return;
    include.add(el.id);
    if (el.type === "group") {
      for (const child of elementList.value) {
        if (child && child.parent_id === el.id) collectWithDescendants(child);
      }
    }
  };
  for (const el of selected) {
    // 父元素已选中时由父级闭包一并保存，避免重复。
    if (el.parent_id && selectedIds.has(el.parent_id)) continue;
    collectWithDescendants(el);
  }
  const includedIds = include;
  const snapshot = elementList.value
    .filter((el) => el && includedIds.has(el.id))
    .map((el) => {
      const copy = JSON.parse(JSON.stringify(el));
      // 仅选中的子元素若未包含父容器，保存为独立元素插回页面，避免父引用丢失。
      if (copy.parent_id && !includedIds.has(copy.parent_id)) copy.parent_id = "";
      return copy;
    });
  if (!snapshot.length) return;
  const snippet = {
    id: `sn_${Date.now().toString(36)}_${Math.floor(Math.random() * 1000)}`,
    name,
    elements: snapshot,
  };
  elementSnippets.value = [snippet, ...elementSnippets.value].slice(0, ELEMENT_SNIPPET_LIMIT);
  persistElementSnippets();
  snippetName.value = "";
  showToast(localize("Fragmento guardado"));
}
function deleteSnippet(id) {
  elementSnippets.value = elementSnippets.value.filter((item) => item && item.id !== id);
  persistElementSnippets();
}
const SNIPPET_EXPORT_FORMAT = "nova-print-element-snippets";
function exportElementSnippets() {
  if (!elementSnippets.value.length) return;
  const payload = {
    format: SNIPPET_EXPORT_FORMAT,
    version: 1,
    exported_at: new Date().toISOString(),
    snippets: elementSnippets.value,
  };
  const blob = new Blob([JSON.stringify(payload, null, 2)], { type: "application/json" });
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = "print-layout-snippets.json";
  document.body.appendChild(link);
  link.click();
  link.remove();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}
function pickSnippetImportFile() {
  snippetImportInput.value?.click();
}
function importElementContext() {
  const defaults = { ...ELEMENT_FALLBACK_DEFAULTS, ...(elementMeta.value?.defaults || {}) };
  return {
    defaults,
    typeKeys: new Set(elementTypeDefs.value.map((item) => item.key)),
    fieldKeys: new Set(elementFieldDefs.value.map((item) => item.key)),
    allowedKeys: new Set(["id", "type", "field", ...Object.keys(defaults)]),
    fallbackField: elementFieldDefs.value[0]?.key,
  };
}
function normalizeImportedSnippets(raw) {
  return normalizeSnippetList(raw, importElementContext());
}
async function onSnippetImportFile(event) {
  const file = event?.target?.files?.[0];
  if (!file) return;
  try {
    const parsed = JSON.parse(await file.text());
    if (parsed && typeof parsed === "object" && !Array.isArray(parsed) && parsed.format && parsed.format !== SNIPPET_EXPORT_FORMAT) {
      showToast(localize("Archivo de fragmentos inválido"), "error");
      return;
    }
    const inspected = normalizeImportedSnippets(parsed);
    if (inspected.errorKey) {
      showToast(localize(inspected.errorKey), "error");
      return;
    }
    const existingSignatures = new Set(
      elementSnippets.value.map((item) => `${item.name}::${JSON.stringify(item.elements || [])}`),
    );
    let duplicateCount = 0;
    const fresh = [];
    for (const item of inspected.items) {
      const signature = `${item.name}::${JSON.stringify(item.elements)}`;
      if (existingSignatures.has(signature)) {
        duplicateCount += 1;
        continue;
      }
      existingSignatures.add(signature);
      fresh.push(item);
    }
    const capacity = Math.max(0, ELEMENT_SNIPPET_LIMIT - elementSnippets.value.length);
    const accepted = fresh.slice(0, capacity);
    const overflowCount = fresh.length - accepted.length;
    if (!accepted.length) {
      if (duplicateCount === inspected.items.length && !overflowCount) {
        showToast(localize("No hay fragmentos nuevos para importar"));
        return;
      }
      if (overflowCount > 0) {
        showToast(localize("La biblioteca de fragmentos está completa"), "error");
        return;
      }
      showToast(localize("Archivo de fragmentos inválido"), "error");
      return;
    }
    const fixes = [...inspected.fixes];
    if (duplicateCount) fixes.push({ key: "Se omitieron fragmentos duplicados", count: duplicateCount });
    if (overflowCount) fixes.push({ key: "Fragmentos omitidos por límite", count: overflowCount });
    importReview.value = {
      kind: "snippets",
      fileName: file.name || "",
      title: localize("Importar fragmentos"),
      subtitleKey: "Revise el resumen antes de agregar los fragmentos a su biblioteca local.",
      stats: [
        { key: "Fragmentos nuevos", value: accepted.length },
        { key: "Fragmentos omitidos", value: inspected.items.length - accepted.length },
      ],
      fixes,
      warnings: [],
      pendingSnippets: accepted,
    };
  } catch {
    showToast(localize("Archivo de fragmentos inválido"), "error");
  } finally {
    if (event?.target) event.target.value = "";
  }
}
function insertSnippet(snippetId) {
  if (!draft.value || !Array.isArray(draft.value.elements)) return;
  if (!elementsAvailable.value) return;
  const snippet = elementSnippets.value.find((item) => item && item.id === snippetId);
  if (!snippet || !Array.isArray(snippet.elements) || !snippet.elements.length) return;
  if (elementList.value.length + snippet.elements.length > elementLimit.value) {
    showToast(`${localize("Máximo de elementos")}: ${elementLimit.value}`, "error");
    return;
  }
  const idMap = new Map();
  for (const saved of snippet.elements) {
    if (!saved || !saved.id || !saved.type) continue;
    idMap.set(saved.id, nextElementId(saved.type));
  }
  const created = [];
  const content = a4ContentSize.value;
  for (const saved of snippet.elements) {
    if (!saved || !idMap.has(saved.id)) continue;
    const copy = JSON.parse(JSON.stringify(saved));
    copy.id = idMap.get(saved.id);
    const savedParent = saved.parent_id && idMap.has(saved.parent_id) ? idMap.get(saved.parent_id) : "";
    copy.parent_id = savedParent;
    copy.locked = false;
    if (!savedParent && previewPageCount.value > 1 && previewEditPage.value > 1) {
      copy.page_scope = previewEditPage.value >= previewPageCount.value ? "last" : "all";
    }
    if (!savedParent) {
      const w = Math.max(1, Number(copy.w_mm) || 1);
      const h = Math.max(0.5, Number(copy.h_mm) || 0.5);
      copy.x_mm = Math.max(0, Math.min(Math.max(0, content.w - w), (Number(copy.x_mm) || 0) + 6));
      copy.y_mm = Math.max(0, Math.min(Math.max(0, content.h - h), (Number(copy.y_mm) || 0) + 6));
    }
    created.push(copy);
  }
  if (!created.length) return;
  draft.value.elements.push(...created);
  const roots = created.filter((el) => !el.parent_id);
  selectedLayoutBlock.value = "";
  setElementSelection(roots.map((el) => el.id), roots[0]?.id || created[0].id);
  activateElementLayout();
  invalidatePreview();
  showToast(localize("Fragmento insertado"));
}

  return {
    deleteSnippet,
    exportElementSnippets,
    importElementContext,
    insertSnippet,
    loadElementSnippets,
    normalizeImportedSnippets,
    onSnippetImportFile,
    persistElementSnippets,
    pickSnippetImportFile,
    saveSelectionAsSnippet,
  };
}
