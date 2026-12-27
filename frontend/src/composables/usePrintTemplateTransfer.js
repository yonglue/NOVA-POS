import { printTemplatesApi } from "../api/printTemplates";
import { localize, localizeTemplate } from "./useI18n";
import { clearPrintTemplateCache } from "./usePrintTemplate";
import { normalizeImportedBody as normalizeTemplateBody } from "../utils/print/templateImport";
import { diffBodies as diffTemplateBodies } from "../utils/print/templateDiff";
import { PACKAGE_ACTION_KEYS, downloadJsonPayload } from "../utils/print/templatePackage";

/**
 * 打印模板传输能力：单模板 JSON 导入导出、模板包导入导出与复核、
 * 以及版本差异对比。所有状态由面板注入，便于与版本工作流解耦。
 */
export function usePrintTemplateTransfer({
  blockDefs,
  clearElementSelection,
  combos,
  commitPendingHistory,
  current,
  diffOpen,
  diffRows,
  diffVersion,
  docTypeLabel,
  draft,
  elementLimit,
  elementSnippets,
  elementsAvailable,
  ensureBodyColumns,
  exportingPackage,
  family,
  importInput,
  importElementContext,
  importReview,
  importReviewBusy,
  invalidatePreview,
  labelLayoutOptions,
  loadList,
  meta,
  nameInput,
  noteInput,
  orientationDefault,
  orientationSupported,
  pendingPackage,
  persistElementSnippets,
  previewEditPage,
  previewingPackage,
  selectedLayoutBlock,
  selectCombo,
  comboKey,
  showToast,
  templateSettingsOptions,
  ELEMENT_SNIPPET_LIMIT,
}) {
const TEMPLATE_EXPORT_FORMAT = "nova-pos-print-template";
function exportJson() {
  if (!draft.value || !current.value) return;
  const payload = {
    format: TEMPLATE_EXPORT_FORMAT,
    format_version: 1,
    exported_at: new Date().toISOString(),
    doc_type: current.value.doc_type,
    paper: current.value.paper,
    renderer: current.value.renderer,
    name: nameInput.value.trim(),
    note: noteInput.value.trim(),
    ...JSON.parse(JSON.stringify(draft.value)),
  };
  const blob = new Blob([JSON.stringify(payload, null, 2)], { type: "application/json" });
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = `print-${current.value.doc_type}-${current.value.paper}-${current.value.renderer}.json`;
  document.body.appendChild(link);
  link.click();
  link.remove();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}

function pickImportFile() {
  importInput.value?.click();
}

function normalizeImportedBody(raw) {
  return normalizeTemplateBody(raw, {
    blockDefs: blockDefs.value || {},
    settingsDefaults: meta.value?.template_settings?.defaults || { copies: 1, hide_empty_blocks: false },
    layoutDefaults: meta.value?.label_layout?.defaults || {},
    family: family.value,
    orientationSupported: orientationSupported.value,
    orientationDefault: orientationDefault.value,
    elementsAvailable: elementsAvailable.value,
    elementLimit: elementLimit.value,
    elementCtx: importElementContext(),
    ensureBodyColumns: (body) => ensureBodyColumns(body, current.value?.doc_type),
  });
}

async function onImportFile(event) {
  const file = event?.target?.files?.[0];
  if (!file) return;
  try {
    const parsed = JSON.parse(await file.text());
    if (parsed && typeof parsed === "object" && !Array.isArray(parsed) && parsed.format && parsed.format !== TEMPLATE_EXPORT_FORMAT) {
      showToast(localize("Archivo JSON inválido: formato de plantilla no reconocido."), "error");
      return;
    }
    const result = normalizeImportedBody(parsed);
    if (result.errorKey) {
      const detail = result.errorDetail ? ` (${result.errorDetail})` : "";
      showToast(`${localize(result.errorKey)}${detail}`, "error");
      return;
    }
    const name = typeof parsed?.name === "string" ? parsed.name.slice(0, 120) : null;
    const note = typeof parsed?.note === "string" ? parsed.note.slice(0, 200) : null;
    const stats = [{ key: "Bloques", value: result.body.blocks.length }];
    if (elementsAvailable.value) stats.push({ key: "Elementos libres", value: result.body.elements?.length || 0 });
    importReview.value = {
      kind: "template",
      fileName: file.name || "",
      title: (name || current.value?.name || "").trim() || localize("Plantilla sin nombre"),
      subtitleKey: "Revise el resumen antes de aplicar los cambios al borrador.",
      stats,
      fixes: result.fixes,
      warnings: [],
      pendingTemplate: { body: result.body, name, note },
    };
  } catch {
    showToast(localize("No se pudo importar el archivo JSON"), "error");
  } finally {
    if (event?.target) event.target.value = "";
  }
}

const TEMPLATE_PACKAGE_FORMAT = "nova-pos-print-template-pack";
const TEMPLATE_PACKAGE_FORMAT_VERSION = 1;
function paperLabel(paper) {
  return localize(meta.value?.papers?.[paper]?.label || paper || "");
}

function packageItemLabel(item) {
  if (!item || typeof item !== "object") return "";
  const doc = docTypeLabel(item.doc_type);
  const paper = paperLabel(item.paper);
  const status = item.status === "draft" ? localize("Borrador") : localize("Publicado");
  return `${doc} · ${paper} · ${status}`;
}

function packageActionLabel(action) {
  return localize(PACKAGE_ACTION_KEYS[action] || action || "");
}

async function exportTemplatePackage() {
  if (exportingPackage.value || previewingPackage.value) return;
  exportingPackage.value = true;
  try {
    const data = await printTemplatesApi.exportPackage();
    const total = Number(data?.summary?.total || 0);
    if (!total) {
      showToast(localize("No hay formatos personalizados guardados para exportar"));
      return;
    }
    const stamp = String(data?.exported_at || new Date().toISOString()).replace(/[^0-9]/g, "").slice(0, 12);
    downloadJsonPayload(data, `nova-pos-print-templates-${stamp || "paquete"}.json`);
    showToast(localizeTemplate("Paquete exportado: {count} formatos", { count: total }), "success");
  } catch (err) {
    showToast(err?.message || localize("No se pudo exportar el paquete de plantillas"), "error");
  } finally {
    exportingPackage.value = false;
  }
}

async function onPackageImportFile(event) {
  const file = event?.target?.files?.[0];
  if (!file) return;
  previewingPackage.value = true;
  try {
    let parsed = null;
    try {
      parsed = JSON.parse(await file.text());
    } catch {
      showToast(localize("No se pudo importar el archivo JSON"), "error");
      return;
    }
    if (!parsed || typeof parsed !== "object" || Array.isArray(parsed) || parsed.format !== TEMPLATE_PACKAGE_FORMAT) {
      showToast(localize("Archivo inválido: no es un paquete de plantillas de NOVA POS."), "error");
      return;
    }
    if (parsed.format_version !== TEMPLATE_PACKAGE_FORMAT_VERSION) {
      showToast(localize("Versión de paquete no compatible"), "error");
      return;
    }
    const preview = await printTemplatesApi.previewPackage(parsed);
    const total = Number(preview?.total || 0);
    if (!total) {
      showToast(localize("El paquete no contiene formatos personalizados"));
      return;
    }
    pendingPackage.value = parsed;
    importReview.value = {
      kind: "package",
      fileName: file.name || "",
      title: localize("Importar paquete de plantillas"),
      subtitleKey: "Revise el resumen antes de importar: los formatos nuevos o modificados se guardarán como versiones nuevas y se publicarán los activos.",
      stats: [
        { key: "Total en el paquete", value: total },
        { key: "Nuevos", value: Number(preview.create || 0) },
        { key: "Se actualizarán", value: Number(preview.update || 0) },
        { key: "Sin cambios", value: Number(preview.skip || 0) },
      ],
      fixes: [],
      warnings: [],
      items: Array.isArray(preview.items) ? preview.items : [],
    };
  } catch (err) {
    showToast(err?.message || localize("No se pudo importar el paquete de plantillas"), "error");
  } finally {
    previewingPackage.value = false;
    if (event?.target) event.target.value = "";
  }
}

function cancelImportReview() {
  importReview.value = null;
  pendingPackage.value = null;
}

async function confirmImportReview() {
  const review = importReview.value;
  if (!review) return;
  if (review.kind === "package") {
    const payload = pendingPackage.value;
    if (!payload) {
      importReview.value = null;
      return;
    }
    if (importReviewBusy.value) return;
    importReviewBusy.value = true;
    try {
      const result = await printTemplatesApi.importPackage(payload);
      importReview.value = null;
      pendingPackage.value = null;
      clearPrintTemplateCache();
      await loadList();
      if (current.value) {
        const key = comboKey(current.value);
        const fresh = combos.value.find((c) => comboKey(c) === key) || current.value;
        await selectCombo(fresh);
      }
      showToast(localizeTemplate("Paquete importado: {count} formatos actualizados", { count: Number(result?.imported || 0) }), "success");
    } catch (err) {
      showToast(err?.message || localize("No se pudo importar el paquete de plantillas"), "error");
    } finally {
      importReviewBusy.value = false;
    }
    return;
  }
  if (review.kind === "template") {
    const pending = review.pendingTemplate || {};
    if (!pending.body) {
      importReview.value = null;
      return;
    }
    if (pending.name !== null && pending.name !== undefined) nameInput.value = pending.name;
    if (pending.note !== null && pending.note !== undefined) noteInput.value = pending.note;
    commitPendingHistory();
    previewEditPage.value = 1;
    selectedLayoutBlock.value = "";
    clearElementSelection();
    diffOpen.value = false;
    draft.value = pending.body;
    invalidatePreview();
    importReview.value = null;
    showToast(localize("Plantilla importada. Revise y guarde para aplicar."), "success");
    return;
  }
  if (review.kind === "snippets") {
    const accepted = Array.isArray(review.pendingSnippets) ? review.pendingSnippets : [];
    if (accepted.length) {
      elementSnippets.value = [...elementSnippets.value, ...accepted].slice(0, ELEMENT_SNIPPET_LIMIT);
      persistElementSnippets();
    }
    importReview.value = null;
    if (accepted.length) showToast(`${localize("Fragmentos importados")}: ${accepted.length}`, "success");
    return;
  }
  importReview.value = null;
}

function diffBodies(baseBody, nextBody) {
  return diffTemplateBodies(baseBody, nextBody, {
    templateSettingsOptions: templateSettingsOptions.value,
    labelLayoutOptions: labelLayoutOptions.value,
  });
}

async function diffWithVersion(version) {
  if (!current.value) return;
  try {
    const detail = await printTemplatesApi.get(
      current.value.doc_type,
      current.value.paper,
      current.value.renderer,
      version,
    );
    diffRows.value = diffBodies(detail.body || {}, draft.value || {});
    diffVersion.value = version;
    diffOpen.value = true;
  } catch (err) {
    showToast(err?.message || localize("No se pudo cargar la versión"), "error");
  }
}

  return {
    exportJson,
    pickImportFile,
    onImportFile,
    paperLabel,
    packageItemLabel,
    packageActionLabel,
    exportTemplatePackage,
    onPackageImportFile,
    cancelImportReview,
    confirmImportReview,
    diffWithVersion,
  };
}
