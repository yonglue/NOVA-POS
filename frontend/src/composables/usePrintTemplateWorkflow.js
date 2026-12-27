import { printTemplatesApi } from "../api/printTemplates";
import { localize } from "./useI18n";
import { refreshPrintTemplate } from "./usePrintTemplate";

/**
 * 打印模板列表/版本工作流：加载列表与版本、切换模板、保存/复制版式、
 * 删除草稿、恢复默认、发布版本以及加载历史版本。
 */
export function usePrintTemplateWorkflow({
  activating,
  autoFitAttempted,
  blockMenuType,
  calibrationMode,
  clearElementSelection,
  clearLayoutEntryState,
  combos,
  comboKey,
  comboMenuOpen,
  copyLayoutMenuOpen,
  copyLayoutTargets,
  copyingLayout,
  current,
  deleteDraftDialogVisible,
  deleteDraftTargetVersion,
  deletingDraft,
  deletingDraftVersion,
  diffOpen,
  diffRows,
  discardDialogVisible,
  discardTargetCombo,
  docTypeLabel,
  draft,
  draftVersions,
  dirty,
  ensureBodyColumns,
  fitMode,
  invalidatePreview,
  isSelected,
  layoutBaseline,
  layoutMode,
  loadingDetail,
  loadingList,
  meta,
  moreMenuOpen,
  nameInput,
  noteInput,
  openBasic,
  openBlocks,
  openPresets,
  openVersions,
  orientationDefault,
  orientationSupported,
  presets,
  previewEditPage,
  previewPageCount,
  resetHistory,
  resetting,
  revertUnchangedLayoutOnExit,
  savedSnapshot,
  saving,
  selectedLayoutBlock,
  showToast,
  spaceHeld,
  versions,
  zoomMenuOpen,
}) {
  let comboRequestId = 0;

async function loadList() {
  loadingList.value = true;
  try {
    const res = await printTemplatesApi.list();
    combos.value = res.items || [];
  } catch (err) {
    showToast(err?.message || localize("No se pudieron cargar los formatos"), "error");
  } finally {
    loadingList.value = false;
  }
}

async function loadVersions(combo, requestId = null) {
  const expectedKey = combo ? comboKey(combo) : "";
  try {
    const res = await printTemplatesApi.versions(combo.doc_type, combo.paper, combo.renderer);
    if (requestId !== null && requestId !== comboRequestId) return;
    if (!current.value || comboKey(current.value) !== expectedKey) return;
    versions.value = res.items || [];
  } catch {
    if (requestId !== null && requestId !== comboRequestId) return;
    if (!current.value || comboKey(current.value) !== expectedKey) return;
    versions.value = [];
  }
}

function applyDetail(detail) {
  invalidatePreview();
  previewEditPage.value = 1;
  previewPageCount.value = 1;
  calibrationMode.value = false;
  layoutMode.value = false;
  layoutBaseline.value = {};
  clearLayoutEntryState();
  const body = JSON.parse(JSON.stringify(detail.body || detail.default_body || {}));
  if (!body.settings) {
    body.settings = { ...(meta.value?.template_settings?.defaults || { copies: 1, hide_empty_blocks: false }) };
  }
  if (current.value?.doc_type === "label" && !body.layout) {
    body.layout = { ...(meta.value?.label_layout?.defaults || {}) };
  }
  if (orientationSupported.value && body.orientation !== "portrait" && body.orientation !== "landscape") {
    body.orientation = orientationDefault.value;
  }
  ensureBodyColumns(body, current.value?.doc_type || detail.doc_type);
  draft.value = body;
  savedSnapshot.value = JSON.stringify(draft.value);
  resetHistory(draft.value);
  nameInput.value = detail.name || "";
  noteInput.value = detail.note || "";
  openBasic.value = false;
  openPresets.value = false;
  openBlocks.value = {};
  openVersions.value = false;
  blockMenuType.value = "";
  moreMenuOpen.value = false;
  clearElementSelection();
  selectedLayoutBlock.value = "";
}


function switchCombo(combo) {
  if (!combo || isSelected(combo)) return;
  revertUnchangedLayoutOnExit();
  if (dirty.value) {
    discardTargetCombo.value = combo;
    discardDialogVisible.value = true;
    return;
  }
  selectCombo(combo);
}

function cancelDiscardCombo() {
  discardDialogVisible.value = false;
  discardTargetCombo.value = null;
}

function confirmDiscardCombo() {
  const combo = discardTargetCombo.value;
  discardDialogVisible.value = false;
  discardTargetCombo.value = null;
  if (combo) selectCombo(combo);
}

async function selectCombo(combo) {
  const requestId = ++comboRequestId;
  autoFitAttempted.value = false;
  fitMode.value = null;
  clearLayoutEntryState();
  spaceHeld.value = false;
  comboMenuOpen.value = false;
  zoomMenuOpen.value = false;
  blockMenuType.value = "";
  moreMenuOpen.value = false;
  copyLayoutMenuOpen.value = false;
  current.value = { ...combo };
  loadingDetail.value = true;
  draft.value = null;
  presets.value = [];
  versions.value = [];
  diffOpen.value = false;
  diffRows.value = [];
  try {
    const [detail, presetPayload] = await Promise.all([
      printTemplatesApi.get(combo.doc_type, combo.paper, combo.renderer),
      printTemplatesApi
        .presets(combo.doc_type, combo.paper, combo.renderer)
        .catch(() => ({ items: [] })),
    ]);
    if (requestId !== comboRequestId) return;
    presets.value = presetPayload?.items || [];
    applyDetail(detail);
    current.value = {
      ...combo,
      source: detail.source || combo.source,
      version: detail.version || null,
      name: detail.name || "",
    };
    await loadVersions(combo, requestId);
  } catch (err) {
    if (requestId !== comboRequestId) return;
    showToast(err?.message || localize("No se pudo cargar el formato"), "error");
  } finally {
    if (requestId === comboRequestId) loadingDetail.value = false;
  }
}

async function afterWrite(preferVersion = null) {
  if (!current.value) return;
  const requestId = comboRequestId;
  const key = comboKey(current.value);
  const combo = { ...current.value };
  await loadList();
  refreshPrintTemplate(combo.doc_type, combo.paper, combo.renderer, { force: true }).catch(() => {});
  if (requestId !== comboRequestId || !current.value || comboKey(current.value) !== key) return;
  const fresh = combos.value.find((c) => comboKey(c) === key);
  if (fresh) Object.assign(combo, fresh);
  await loadVersions(combo, requestId);
  if (requestId !== comboRequestId || !current.value || comboKey(current.value) !== key) return;
  try {
    // 保存草稿后编辑区必须留在草稿内容上，否则会被当前生效版本覆盖回旧版式。
    const detail = await printTemplatesApi.get(
      combo.doc_type,
      combo.paper,
      combo.renderer,
      preferVersion || null,
    );
    if (requestId !== comboRequestId || !current.value || comboKey(current.value) !== key) return;
    applyDetail(detail);
    current.value = preferVersion
      ? { ...combo, version: preferVersion, name: detail.name || "", source: combo.source }
      : { ...combo, version: detail.version || null, name: detail.name || "", source: detail.source || combo.source };
  } catch (err) {
    if (requestId !== comboRequestId || !current.value || comboKey(current.value) !== key) return;
    showToast(err?.message || localize("No se pudo cargar el formato"), "error");
  }
}

async function copyLayoutTo(targetDocType) {
  if (!draft.value || !current.value || copyingLayout.value) return;
  if (!copyLayoutTargets.value.includes(targetDocType)) return;
  copyingLayout.value = true;
  try {
    const { paper, renderer, doc_type: sourceDocType } = current.value;
    const targetDetail = await printTemplatesApi.get(targetDocType, paper, renderer);
    const baseBody = JSON.parse(JSON.stringify(targetDetail.body || targetDetail.default_body || {}));
    const source = JSON.parse(JSON.stringify(draft.value));
    baseBody.blocks = source.blocks || [];
    if (source.orientation === "portrait" || source.orientation === "landscape") {
      baseBody.orientation = source.orientation;
    }
    if (source.positions && typeof source.positions === "object" && !Array.isArray(source.positions)) {
      baseBody.positions = source.positions;
    } else {
      delete baseBody.positions;
    }
    if (Array.isArray(source.elements)) baseBody.elements = source.elements;
    else delete baseBody.elements;
    await printTemplatesApi.save(targetDocType, paper, renderer, {
      body: baseBody,
      name: nameInput.value.trim() || targetDetail.name || "",
      note: `${localize("Diseño copiado desde")} ${docTypeLabel(sourceDocType)}`,
      activate: false,
    });
    showToast(`${localize("Diseño copiado a")} ${docTypeLabel(targetDocType)} · ${localize("Borrador guardado")}`, "success");
    copyLayoutMenuOpen.value = false;
    await loadList();
    refreshPrintTemplate(targetDocType, paper, renderer, { force: true }).catch(() => {});
  } catch (err) {
    showToast(err?.message || localize("No se pudo copiar el diseño"), "error");
  } finally {
    copyingLayout.value = false;
  }
}

async function save(activate) {
  if (!current.value || !draft.value || saving.value) return;
  saving.value = true;
  try {
    const saved = await printTemplatesApi.save(
      current.value.doc_type,
      current.value.paper,
      current.value.renderer,
      { body: draft.value, name: nameInput.value.trim(), note: noteInput.value.trim(), activate },
    );
    showToast(activate ? localize("Plantilla publicada") : localize("Borrador guardado"), "success");
    await afterWrite(activate ? null : saved?.version || null);
  } catch (err) {
    showToast(err?.message || localize("No se pudo guardar la plantilla"), "error");
  } finally {
    saving.value = false;
  }
}

function requestDeleteDraft(version = null) {
  if (!current.value || saving.value || resetting.value || deletingDraft.value) return;
  if (version && deletingDraftVersion.value) return;
  const targets = version
    ? draftVersions.value.filter((ver) => ver.version === version)
    : draftVersions.value;
  if (!targets.length) return;
  deleteDraftTargetVersion.value = version || null;
  deleteDraftDialogVisible.value = true;
}

function cancelDeleteDraft() {
  deleteDraftDialogVisible.value = false;
  deleteDraftTargetVersion.value = null;
}

async function confirmDeleteDraft() {
  const version = deleteDraftTargetVersion.value;
  deleteDraftDialogVisible.value = false;
  deleteDraftTargetVersion.value = null;
  await deleteDraft(version);
}

async function deleteDraft(version = null) {
  if (!current.value || saving.value || resetting.value || deletingDraft.value) return;
  if (version && deletingDraftVersion.value) return;
  const targets = version
    ? draftVersions.value.filter((ver) => ver.version === version)
    : draftVersions.value;
  if (!targets.length) return;
  if (version) deletingDraftVersion.value = version;
  else deletingDraft.value = true;
  try {
    const res = await printTemplatesApi.deleteDraft(
      current.value.doc_type,
      current.value.paper,
      current.value.renderer,
      version,
    );
    const count = Array.isArray(res?.deleted_versions) ? res.deleted_versions.length : targets.length;
    showToast(localize(count > 1 ? "Borradores eliminados" : "Borrador eliminado"), "success");
    await afterWrite();
  } catch (err) {
    showToast(err?.message || localize("No se pudo eliminar el borrador"), "error");
  } finally {
    deletingDraftVersion.value = 0;
    deletingDraft.value = false;
  }
}

async function resetToDefault() {
  if (!current.value || resetting.value) return;
  resetting.value = true;
  try {
    await printTemplatesApi.reset(current.value.doc_type, current.value.paper, current.value.renderer);
    showToast(localize("Plantilla restablecida al valor predeterminado"), "success");
    await afterWrite();
  } catch (err) {
    showToast(err?.message || localize("No se pudo restablecer la plantilla"), "error");
  } finally {
    resetting.value = false;
  }
}

async function activateVersion(version) {
  if (!current.value || activating.value) return;
  activating.value = version;
  try {
    await printTemplatesApi.activate(current.value.doc_type, current.value.paper, current.value.renderer, version);
    showToast(localize("Plantilla publicada"), "success");
    await afterWrite();
  } catch (err) {
    showToast(err?.message || localize("No se pudo publicar la versión"), "error");
  } finally {
    activating.value = 0;
  }
}

async function loadVersion(version) {
  if (!current.value) return;
  try {
    const detail = await printTemplatesApi.get(
      current.value.doc_type,
      current.value.paper,
      current.value.renderer,
      version,
    );
    applyDetail(detail);
    showToast(localize("Versión cargada en el editor"), "success");
  } catch (err) {
    showToast(err?.message || localize("No se pudo cargar la versión"), "error");
  }
}

  return {
    loadList,
    loadVersions,
    applyDetail,
    switchCombo,
    cancelDiscardCombo,
    confirmDiscardCombo,
    selectCombo,
    afterWrite,
    copyLayoutTo,
    save,
    requestDeleteDraft,
    cancelDeleteDraft,
    confirmDeleteDraft,
    deleteDraft,
    resetToDefault,
    activateVersion,
    loadVersion,
  };
}
