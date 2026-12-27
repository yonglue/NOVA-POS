import { onBeforeUnmount, onMounted } from "vue";
import { printTemplatesApi } from "../api/printTemplates";
import { localize } from "./useI18n";
import { useNotifications } from "./useNotifications";
import { usePrintAgent } from "./usePrintAgent";
import { useDraftHistory } from "./useDraftHistory";
import { usePreviewViewport } from "./usePreviewViewport";
import { useCalibration } from "./useCalibration";
import { useBlockLayout } from "./useBlockLayout";
import { useFreeLayout } from "./useFreeLayout";
import { usePrintTemplateElements } from "./usePrintTemplateElements";
import { usePrintTemplateWorkflow } from "./usePrintTemplateWorkflow";
import { usePrintTemplateTransfer } from "./usePrintTemplateTransfer";
import { usePrintTemplatePreview } from "./usePrintTemplatePreview";
import { usePrintTemplatePreviewBridge } from "./usePrintTemplatePreviewBridge";
import { usePrintTemplateOptions } from "./usePrintTemplateOptions";
import { usePrintTemplatePanelState } from "./usePrintTemplatePanelState";
import {
  A4_LAYOUT_BLOCKS,
  A4_POSITION_DOCS,
  LABEL_LAYOUT_BLOCKS,
  LAYOUT_STYLE_DEFAULTS,
  LAYOUT_STYLE_KEYS,
  PDF_FREE_LAYOUT_PAPERS,
  usePrintTemplateLayoutTargets,
} from "./usePrintTemplateLayoutTargets";
import { usePrintTemplatePanelFlow } from "./usePrintTemplatePanelFlow";

/**
 * 打印格式面板控制器：装配状态、选项、预览、布局、元素、历史、保存与导入导出流程。
 * 返回对象中的 refs 由调用方在 setup/模板中按需解构。
 */
/* eslint-disable no-use-before-define -- 各子 composable 通过延迟回调互相引用（如 useFreeLayout 读取 history 的 resetHistory、usePrintTemplateOptions 读取校准/布局状态），实际调用都在 setup 完成之后 */
export function usePrintTemplateEditor() {
  const { showToast } = useNotifications();
  const { printReceipt } = usePrintAgent();

  const {
    meta, combos, loadingList, current, loadingDetail, draft, savedSnapshot,
    nameInput, noteInput, versions, saving, resetting, deletingDraft, deletingDraftVersion,
    copyLayoutMenuOpen, copyingLayout, deleteDraftDialogVisible, deleteDraftTargetVersion,
    discardDialogVisible, discardTargetCombo, activating, importInput, exportingPackage,
    previewingPackage, importReviewBusy, pendingPackage, shortcutsOpen, preflightOpen,
    importReview, diffOpen, diffVersion, diffRows, editorOpen, openBasic, openPresets,
    openBlocks, openVersions, blockMenuType, moreMenuOpen, dragIndex, dragOverIndex,
    selectedLayoutBlock, previewEditPage, previewPageCount, layoutMode, layoutBaseline,
    layoutEntryDraft, layoutEntryPositions, layoutCapturedPositions, layoutAutoCaptured,
    layoutOverlap, previewOverflow, previewOverflowBlockTypes, selectedElementId,
    selectedElementIds, dirty, statusLabel, statusClass, onPreviewLoad,
    setPreviewLoadHandler, flashBlock, focusBlock, cleanupFocusTimer,
  } = usePrintTemplatePanelState();

  const {
    a4ContentSize,
    activePreset,
    activePresetId,
    applyPreset,
    blockDefs,
    choosePdfPaper,
    chooseThermalPaper,
    columnDragKey,
    columnDropKey,
    comboGroups,
    comboKey,
    docIcon,
    docTypeLabel,
    draftVersions,
    family,
    isSelected,
    labelLayoutOptions,
    labelLimits,
    labelOrientation,
    layoutChoiceName,
    orientationChoices,
    orientationDefault,
    orientationSupported,
    paperShort,
    patchDraft,
    pdfPaper,
    pdfPaperOptions,
    presetPreviewLines,
    presets,
    previewSwitcher,
    setLabelOrientation,
    setTemplateOrientation,
    tableColumnDefs,
    templateSettingsOptions,
    thermalPaper,
    thermalPaperOptions,
  } = usePrintTemplateOptions({
    combos,
    commitPendingHistory: () => commitPendingHistory(),
    current,
    draft,
    getSaving: () => saving.value,
    invalidatePreview: () => invalidatePreview(),
    meta,
    resetLayoutAfterStructureChange: () => {
      layoutBaseline.value = {};
      clearLayoutEntryState();
      selectedLayoutBlock.value = "";
      clearElementSelection();
    },
    resetLayoutBeforePreset: () => {
      calibrationMode.value = false;
      layoutMode.value = false;
      layoutBaseline.value = {};
      clearLayoutEntryState();
    },
    resetOpenBlocks: () => {
      openBlocks.value = {};
    },
    showToast,
    syncHistoryFlags: () => syncHistoryFlags(),
    versions,
  });

  const calibrationApi = useCalibration(draft);
  const {
    calibrationMode,
    calibrationX,
    calibrationY,
    calibrationMetaBlock,
    ensureCalibrationMetaBlock,
    clampCalibration,
    snapCalibration,
    currentCalibration,
    setCalibrationOffsets,
    nudgeCalibration,
    resetCalibration,
    formatCalibration,
    toggleCalibration,
  } = calibrationApi;

  const previewApi = usePrintTemplatePreview({
    calibrationMode,
    clearElementSelection: (...args) => clearElementSelection(...args),
    current,
    draft,
    editorOpen,
    family,
    getA4LayoutTarget: () => isA4LayoutTarget.value,
    getElementList: () => elementList.value,
    getLayoutActive: () => isLayoutActive.value,
    onPreviewLoad,
    previewEditPage,
    previewPageCount,
    selectedLayoutBlock,
    showToast,
    printReceipt,
  });
  const {
    bindPreviewScroll,
    capturePreviewScroll,
    clampPreviewEditPage,
    cleanupPreviewScroll,
    comboMenuOpen,
    currentPreviewContext,
    editPageForElement,
    ensurePreviewPageForElement,
    frozenPreviewHtml,
    invalidatePreview,
    isCalibrationActive,
    isCalibrationTarget,
    isPdfSample,
    previewFrame,
    previewHtml,
    previewScrollMemory,
    previewScroller,
    printPdfSample,
    printSample,
    samplePdfBusy,
    samplePdfUrl,
    setPreviewEditPage,
    stepPreviewEditPage,
  } = previewApi;

  function setPreviewFrameElement(el) {
    previewFrame.value = el;
  }

  const { isLabelLayoutTarget, isA4LayoutTarget, isLayoutTarget, isLayoutActive } = usePrintTemplateLayoutTargets({
    current,
    draft,
    family,
    previewHtml,
    layoutMode,
  });

  const previewViewportApi = usePreviewViewport({
    previewFrame,
    current,
    editorOpen,
    shortcutsOpen,
    importReview,
    previewScroller,
    previewScrollMemory,
    currentPreviewContext,
  });
  const {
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
  } = previewViewportApi;

  const {
    onDragStart,
    onDragOver,
    resetDrag,
    onDrop,
    toggleBlock,
    anyBlockOpen,
    toggleAllBlocks,
    blockLabel,
    blockOptions,
    genericBlockOptions,
    columnDefFor,
    blockColumnEntries,
    columnVisible,
    setColumnVisible,
    setColumnLabel,
    defaultColumnsFor,
    ensureBodyColumns,
    onColumnDragStart,
    onColumnDragOver,
    onColumnDrop,
    resetColumnDrag,
    resetBlock,
    moveBlock,
  } = useBlockLayout({
    draft,
    current,
    meta,
    blockDefs,
    tableColumnDefs,
    dragIndex,
    dragOverIndex,
    openBlocks,
    columnDragKey,
    columnDropKey,
  });

  const blockEditorApi = {
    onDragStart,
    onDragOver,
    resetDrag,
    onDrop,
    toggleBlock,
    toggleAllBlocks,
    blockLabel,
    blockOptions,
    genericBlockOptions,
    layoutChoiceName,
    columnDefFor,
    blockColumnEntries,
    columnVisible,
    setColumnVisible,
    setColumnLabel,
    onColumnDragStart,
    onColumnDragOver,
    onColumnDrop,
    resetColumnDrag,
    resetBlock,
    moveBlock,
  };

  function setImportInputElement(el) {
    importInput.value = el;
  }

  function activateElementLayout() {
    if (!layoutMode.value && isLayoutTarget.value) toggleLayout();
    calibrationMode.value = false;
  }

  const elementsApi = usePrintTemplateElements({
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
    roundLayoutHalf: (...args) => roundLayoutHalf(...args),
    selectedElementId,
    selectedElementIds,
    selectedLayoutBlock,
    setPreviewEditPage,
    shortcutsOpen,
    showToast,
  });
  const {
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
  } = elementsApi;

  const freeLayoutApi = useFreeLayout({
    A4_LAYOUT_BLOCKS,
    LABEL_LAYOUT_BLOCKS,
    LAYOUT_STYLE_DEFAULTS,
    LAYOUT_STYLE_KEYS,
    a4ContentSize,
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
    previewEditPage,
    resetHistory: (...args) => resetHistory(...args),
    savedSnapshot,
    selectedLayoutBlock,
    stopHistoryTimer: (...args) => stopHistoryTimer(...args),
  });
  const {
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
  } = freeLayoutApi;

  const {
    canUndo,
    canRedo,
    stopHistoryTimer,
    syncHistoryFlags,
    resetHistory,
    commitPendingHistory,
    undoDraft,
    redoDraft,
    syncHistoryButtonsForDraft,
  } = useDraftHistory({
    draft,
    saving,
    onBeforeApply: invalidatePreview,
  });

  const {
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
  } = usePrintTemplateWorkflow({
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
  });

  const { pickCombo, toggleFocusCanvas, selectDoc, closeEditor, onEditorVisible, onHistoryKeydown } =
    usePrintTemplatePanelFlow({
      blockMenuType,
      calibrationMode,
      clearLayoutEntryState,
      comboMenuOpen,
      current,
      editorOpen,
      focusCanvas,
      importReview,
      invalidatePreview,
      layoutBaseline,
      layoutMode,
      moreMenuOpen,
      panMode,
      preflightOpen,
      redoDraft,
      refitIfFollowing,
      resetZoom,
      revertUnchangedLayoutOnExit,
      selectCombo,
      shortcutsOpen,
      spaceHeld,
      stepZoom,
      switchCombo,
      undoDraft,
      zoomMenuOpen,
    });

  const {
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
  } = usePrintTemplateTransfer({
    blockDefs,
    clearElementSelection,
    combos,
    commitPendingHistory,
    comboKey,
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
    showToast,
    templateSettingsOptions,
    ELEMENT_SNIPPET_LIMIT,
  });


  const { onPreviewLoad: runPreviewLoad } = usePrintTemplatePreviewBridge({
    ...previewViewportApi,
    ...calibrationApi,
    ...elementsApi,
    ...freeLayoutApi,
    ...previewApi,
    A4_LAYOUT_BLOCKS,
    LABEL_LAYOUT_BLOCKS,
    activateElementLayout,
    current,
    draft,
    focusBlock,
    isA4LayoutTarget,
    isLabelLayoutTarget,
    isLayoutActive,
    layoutOverlap,
    meta,
    onHistoryKeydown,
    previewEditPage,
    previewOverflow,
    previewOverflowBlockTypes,
    previewPageCount,
    selectedElementId,
    selectedElementIds,
    selectedLayoutBlock,
  });
  setPreviewLoadHandler(runPreviewLoad);

  onBeforeUnmount(() => {
    flushElementNudgeTimer();
    cleanupFocusTimer();
    stopHistoryTimer();
    cancelZoomResizeRaf();
    window.removeEventListener("keydown", onHistoryKeydown);
    window.removeEventListener("keydown", onElementKeydown);
    window.removeEventListener("keydown", onPanKeyDown);
    window.removeEventListener("keydown", onShortcutsKeydown);
    window.removeEventListener("keyup", onPanKeyUp);
    window.removeEventListener("blur", onPanWindowBlur);
    window.removeEventListener("resize", onEditorWindowResize);
  });

  onMounted(async () => {
    loadElementSnippets();
    window.addEventListener("keydown", onHistoryKeydown);
    window.addEventListener("keydown", onElementKeydown);
    window.addEventListener("keydown", onPanKeyDown);
    window.addEventListener("keydown", onShortcutsKeydown);
    window.addEventListener("keyup", onPanKeyUp);
    window.addEventListener("blur", onPanWindowBlur);
    window.addEventListener("resize", onEditorWindowResize);
    try {
      meta.value = await printTemplatesApi.meta();
    } catch (err) {
      showToast(err?.message || localize("No se pudo cargar la configuración de impresión"), "error");
    }
    await loadList();
    if (!current.value && combos.value.length) selectCombo(combos.value[0]);
  });

  return {
    meta, combos, loadingList, current, loadingDetail, draft, savedSnapshot, nameInput,
    noteInput, versions, saving, resetting, deletingDraft, deletingDraftVersion, copyLayoutMenuOpen, copyingLayout,
    deleteDraftDialogVisible, deleteDraftTargetVersion, discardDialogVisible, discardTargetCombo, activating, importInput, exportingPackage, previewingPackage,
    importReviewBusy, pendingPackage, shortcutsOpen, preflightOpen, importReview, diffOpen, diffVersion, diffRows,
    editorOpen, openBasic, openPresets, openBlocks, openVersions, blockMenuType, moreMenuOpen, dragIndex,
    dragOverIndex, selectedLayoutBlock, previewEditPage, previewPageCount, layoutMode, layoutBaseline, layoutEntryDraft, layoutEntryPositions,
    layoutCapturedPositions, layoutAutoCaptured, layoutOverlap, previewOverflow, previewOverflowBlockTypes, selectedElementId, selectedElementIds, dirty,
    statusLabel, statusClass, onPreviewLoad, setPreviewLoadHandler, flashBlock, focusBlock, cleanupFocusTimer, a4ContentSize,
    activePreset, activePresetId, applyPreset, blockDefs, choosePdfPaper, chooseThermalPaper, columnDragKey, columnDropKey,
    comboGroups, comboKey, docIcon, docTypeLabel, draftVersions, family, isSelected, labelLayoutOptions,
    labelLimits, labelOrientation, layoutChoiceName, orientationChoices, orientationDefault, orientationSupported, paperShort, patchDraft, pdfPaper,
    pdfPaperOptions, presetPreviewLines, presets, previewSwitcher, setLabelOrientation, setTemplateOrientation, tableColumnDefs, templateSettingsOptions,
    thermalPaper, thermalPaperOptions, calibrationMode, calibrationX, calibrationY, calibrationMetaBlock, ensureCalibrationMetaBlock, clampCalibration,
    snapCalibration, currentCalibration, setCalibrationOffsets, nudgeCalibration, resetCalibration, formatCalibration, toggleCalibration, bindPreviewScroll,
    capturePreviewScroll, clampPreviewEditPage, cleanupPreviewScroll, comboMenuOpen, currentPreviewContext, editPageForElement, ensurePreviewPageForElement, frozenPreviewHtml,
    invalidatePreview, isCalibrationActive, isCalibrationTarget, isPdfSample, previewFrame, previewHtml, previewScrollMemory, previewScroller,
    printPdfSample, printSample, samplePdfBusy, samplePdfUrl, setPreviewEditPage, stepPreviewEditPage, isLabelLayoutTarget, isA4LayoutTarget,
    isLayoutTarget, isLayoutActive, previewZoom, fitMode, zoomMenuOpen, autoFitAttempted, focusCanvas, panMode,
    spaceHeld, applyPreviewZoom, setPreviewZoom, stepZoom, resetZoom, pickZoomPreset, resetPreviewScroll, fitPreviewToWidth,
    fitPreviewToPage, pickFitWidth, pickFitPage, refitIfFollowing, onEditorWindowResize, cancelZoomResizeRaf, syncPanCursor, togglePanMode,
    onPanKeyDown, onPanKeyUp, onPanWindowBlur, onDragStart, onDragOver, resetDrag, onDrop, toggleBlock,
    anyBlockOpen, toggleAllBlocks, blockLabel, blockOptions, genericBlockOptions, columnDefFor, blockColumnEntries, columnVisible,
    setColumnVisible, setColumnLabel, defaultColumnsFor, ensureBodyColumns, onColumnDragStart, onColumnDragOver, onColumnDrop, resetColumnDrag,
    resetBlock, moveBlock, ELEMENT_FALLBACK_DEFAULTS, ELEMENT_FALLBACK_TYPES, ELEMENT_SHAPE_FALLBACKS, ELEMENT_SYMBOL_SHAPES, ELEMENT_QR_CONTENT_FALLBACKS, ELEMENT_QR_EC_OPTIONS,
    ELEMENT_PAGE_SCOPE_FALLBACKS, ELEMENT_LAYOUT_FALLBACKS, ELEMENT_ALIGN_OPTIONS, ELEMENT_VALIGN_OPTIONS, ELEMENT_LINE_STYLE_OPTIONS, ELEMENT_SNIPPET_STORAGE_KEY, ELEMENT_SNIPPET_LIMIT, elementSnippets,
    snippetName, elementMeta, elementTypeDefs, elementShapeDefs, elementFieldDefs, elementQrContentDefs, elementPageScopeDefs, elementLayoutDefs,
    elementLimit, copyLayoutTargets, elementList, elementsAvailable, orderedElementRows, selectedElement, selectedElementParent, isElementLocked,
    selectedElementLocked, selectedElementAutoLayout, selectedElementIsRootOrFree, selectedElementLayerInfo, selectedElementBox, elementTypeLabel, elementShapeLabel, elementFieldLabel,
    elementQrContentLabel, isSymbolShape, selectedQrTooSmall, selectedQrTextTooLong, elementLayoutLabel, elementChoiceLabel, elementLabel, nextElementId,
    createElementRecord, addElement, duplicateElement, toggleElementLock, removeElement, moveElement, setElementSelection, clearElementSelection,
    toggleElementSelection, selectElement, selectLayoutBlock, selectedElements, hasUnlockedSelected, hasLockedSelected, elementPaddingMm, elementBorderMm,
    elementBoundsFor, selectedElementBounds, preflightIssues, preflightErrorCount, preflightWarningCount, focusPreflightIssue, deleteSnippet, exportElementSnippets,
    importElementContext, insertSnippet, loadElementSnippets, onSnippetImportFile, persistElementSnippets, saveSelectionAsSnippet, alignSelectedElements, centerSelectedElement,
    distributeSelectedElements, duplicateSelectedElements, elementCanFreeMove, moveSelectedElementLayer, removeSelectedElements, resetSelectedElementPosition, setSelectedElementsLocked, scheduleElementPreviewRefresh,
    flushElementNudgeTimer, nudgeSelectedElements, onShortcutsKeydown, onElementKeydown, updateElement, updateElementGeometry, setApplyElementNudgeDom, setSyncLayoutSelection,
    captureA4LayoutPositions, captureLabelLayoutPositions, clearLayoutEntryState, clearLayoutPositions, layoutBox, layoutPositions, resetLayoutStyle, restoreLayoutBlock,
    revertUnchangedLayoutOnExit, roundLayoutHalf, saveA4LayoutBox, saveLabelLayoutBox, selectedLayoutBox, selectedLayoutStyle, selectedLayoutStyleBlock, setLayoutGeometry,
    setLayoutStyle, toggleLayout, visibleLayoutBlocks, canUndo, canRedo, stopHistoryTimer, syncHistoryFlags, resetHistory,
    commitPendingHistory, undoDraft, redoDraft, syncHistoryButtonsForDraft, loadList, loadVersions, applyDetail, switchCombo,
    cancelDiscardCombo, confirmDiscardCombo, selectCombo, afterWrite, copyLayoutTo, save, requestDeleteDraft, cancelDeleteDraft,
    confirmDeleteDraft, deleteDraft, resetToDefault, activateVersion, loadVersion, pickCombo, toggleFocusCanvas, selectDoc,
    closeEditor, onEditorVisible, onHistoryKeydown, exportJson, pickImportFile, onImportFile, paperLabel, packageItemLabel,
    packageActionLabel, exportTemplatePackage, onPackageImportFile, cancelImportReview, confirmImportReview, diffWithVersion, runPreviewLoad, blockEditorApi,
    setImportInputElement, setPreviewFrameElement,
  };
}
