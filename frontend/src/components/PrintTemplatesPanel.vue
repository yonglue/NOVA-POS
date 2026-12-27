<!-- 设置 → Formatos de impresión：单据 × 纸张 × 渲染器的版式编辑器（税控发票不在内） -->
<template>
  <div class="space-y-5" data-testid="print-templates-panel">
    <div class="grid grid-cols-1 items-start gap-6 xl:grid-cols-[minmax(0,1.25fr)_minmax(0,0.75fr)]">
      <!-- 左栏：纸张偏好 + 单据列表 -->
      <TemplateListSidebar
        :loading-list="loadingList"
        :combo-groups="comboGroups"
        :pdf-paper="pdfPaper"
        :pdf-paper-options="pdfPaperOptions"
        :thermal-paper="thermalPaper"
        :thermal-paper-options="thermalPaperOptions"
        :exporting-package="exportingPackage"
        :previewing-package="previewingPackage"
        :doc-icon="docIcon"
        @export-package="exportTemplatePackage"
        @import-package-file="onPackageImportFile"
        @choose-pdf-paper="choosePdfPaper"
        @choose-thermal-paper="chooseThermalPaper"
        @select-doc="selectDoc"
      />

      <!-- 右栏：教程提示（卡片尺寸与系统设置其他页签保持一致） -->
      <TemplateQuickGuide />
    </div>

    <!-- 大弹窗编辑器 -->
    <BaseModal :visible="editorOpen" :title="$tv('Formatos de impresión')" size="3xl" hide-header body-class="p-0" panel-class="print-editor-modal" @update:visible="onEditorVisible">
      <div v-if="current" class="relative flex h-[94vh] max-h-[1100px] min-h-[360px] flex-col overflow-hidden">
        <TemplateEditorWindowBar
          :focus-canvas="focusCanvas"
          :can-undo="canUndo"
          :can-redo="canRedo"
          :saving="saving"
          :dirty="dirty"
          :preflight-open="preflightOpen"
          :preflight-issues="preflightIssues"
          :preflight-error-count="preflightErrorCount"
          :shortcuts-open="shortcutsOpen"
          @toggle-focus="toggleFocusCanvas"
          @undo="undoDraft"
          @redo="redoDraft"
          @toggle-preflight="preflightOpen = !preflightOpen"
          @toggle-shortcuts="shortcutsOpen = !shortcutsOpen"
          @close="closeEditor"
        />

        <div
          class="grid min-h-0 flex-1 overflow-y-auto xl:overflow-hidden"
          :class="focusCanvas ? 'xl:grid-cols-[minmax(0,1fr)]' : 'xl:grid-cols-[264px_minmax(0,1fr)_304px]'"
        >
          <TemplateEditorLeftPanel
            :focus-canvas="focusCanvas"
            :loading-detail="loadingDetail"
            :draft="draft"
            :presets="presets"
            :active-preset="activePreset"
            :active-preset-id="activePresetId"
            :open-presets="openPresets"
            :preset-preview-lines="presetPreviewLines"
            :name-input="nameInput"
            :note-input="noteInput"
            :open-basic="openBasic"
            :orientation-supported="orientationSupported"
            :family="family"
            :orientation-choices="orientationChoices"
            :label-orientation="labelOrientation"
            :label-limits="labelLimits"
            :label-layout-options="labelLayoutOptions"
            :template-settings-options="templateSettingsOptions"
            :layout-choice-name="layoutChoiceName"
            :any-block-open="anyBlockOpen"
            :open-blocks="openBlocks"
            :block-menu-type="blockMenuType"
            :drag-over-index="dragOverIndex"
            :flash-block="flashBlock"
            :column-drag-key="columnDragKey"
            :column-drop-key="columnDropKey"
            :table-column-defs="tableColumnDefs"
            :block-api="blockEditorApi"
            @toggle-presets="openPresets = !openPresets"
            @apply-preset="applyPreset"
            @update-name="nameInput = $event"
            @update-note="noteInput = $event"
            @toggle-basic="openBasic = !openBasic"
            @set-orientation="setTemplateOrientation"
            @set-label-orientation="setLabelOrientation"
            @block-menu-change="blockMenuType = $event"
          >
            <template #elements>
              <!-- A4 原子元素 / 自由模块 -->
              <TemplateElementsSection
                v-if="elementsAvailable"
                v-model:snippet-name="snippetName"
                :element-list="elementList"
                :element-limit="elementLimit"
                :element-type-defs="elementTypeDefs"
                :selected-element-ids="selectedElementIds"
                :has-unlocked-selected="hasUnlockedSelected"
                :has-locked-selected="hasLockedSelected"
                :element-snippets="elementSnippets"
                :ordered-element-rows="orderedElementRows"
                :element-label="elementLabel"
                :is-element-locked="isElementLocked"
                @add-element="addElement"
                @clear-selection="clearElementSelection"
                @align-selected="alignSelectedElements"
                @distribute-selected="distributeSelectedElements"
                @set-selected-locked="setSelectedElementsLocked"
                @remove-selected="removeSelectedElements"
                @save-snippet="saveSelectionAsSnippet"
                @export-snippets="exportElementSnippets"
                @import-snippets-file="onSnippetImportFile"
                @insert-snippet="insertSnippet"
                @delete-snippet="deleteSnippet"
                @update-element="updateElement"
                @select-element="selectElement"
                @toggle-element-lock="toggleElementLock"
                @move-element="moveElement"
                @duplicate-element="duplicateElement"
                @remove-element="removeElement"
              />
            </template>
            <template #versions>
              <!-- 版本历史（可折叠） -->
              <TemplateVersionHistory
                v-model:open-versions="openVersions"
                v-model:diff-open="diffOpen"
                :versions="versions"
                :activating="activating"
                :deleting-draft-version="deletingDraftVersion"
                :diff-version="diffVersion"
                :diff-rows="diffRows"
                :status-class="statusClass"
                :status-label="statusLabel"
                @load="loadVersion"
                @diff="diffWithVersion"
                @activate="activateVersion"
                @delete-draft="requestDeleteDraft"
              />
            </template>
          </TemplateEditorLeftPanel>

          <TemplatePreviewWorkspace
            :current="current"
            :combo-menu-open="comboMenuOpen"
            :preview-switcher="previewSwitcher"
            :combo-key="comboKey"
            :is-selected="isSelected"
            :paper-short="paperShort"
            :pick-combo="pickCombo"
            :renderer-kind-label="rendererKindLabel"
            :is-layout-active="isLayoutActive"
            :is-label-layout-target="isLabelLayoutTarget"
            :preview-overflow="previewOverflow"
            :preview-html="previewHtml"
            :set-preview-frame-element="setPreviewFrameElement"
            :on-preview-load="onPreviewLoad"
            :is-pdf-sample="isPdfSample"
            :is-calibration-active="isCalibrationActive"
            :calibration-x="calibrationX"
            :calibration-y="calibrationY"
            :format-calibration="formatCalibration"
            :nudge-calibration="nudgeCalibration"
            :reset-calibration="resetCalibration"
            :pan-mode="panMode"
            :toggle-pan-mode="togglePanMode"
            :preview-zoom="previewZoom"
            :zoom-menu-open="zoomMenuOpen"
            :step-zoom="stepZoom"
            :zoom-presets="ZOOM_PRESETS"
            :fit-mode="fitMode"
            :pick-zoom-preset="pickZoomPreset"
            :pick-fit-width="pickFitWidth"
            :pick-fit-page="pickFitPage"
            :preview-page-count="previewPageCount"
            :preview-edit-page="previewEditPage"
            :is-a4-layout-target="isA4LayoutTarget"
            :step-preview-edit-page="stepPreviewEditPage"
            :is-layout-target="isLayoutTarget"
            :toggle-layout="toggleLayout"
            :is-calibration-target="isCalibrationTarget"
            :toggle-calibration="toggleCalibration"
            :sample-pdf-busy="samplePdfBusy"
            :print-pdf-sample="printPdfSample"
            :print-sample="printSample"
            @combo-menu-change="comboMenuOpen = $event"
            @zoom-menu-change="zoomMenuOpen = $event"
          />

          <!-- 右侧属性面板：当前单据信息，或自由排版时的区块与样式设置 -->
          <TemplateInspectorPanel
            v-model:copy-layout-menu-open="copyLayoutMenuOpen"
            :focus-canvas="focusCanvas"
            :loading-detail="loadingDetail"
            :draft="draft"
            :current="current"
            :active-preset="activePreset"
            :is-layout-active="isLayoutActive"
            :is-layout-target="isLayoutTarget"
            :is-label-layout-target="isLabelLayoutTarget"
            :elements-available="elementsAvailable"
            :copy-layout-targets="copyLayoutTargets"
            :copying-layout="copyingLayout"
            :layout-overlap="layoutOverlap"
            :a4-content-size="a4ContentSize"
            :visible-layout-blocks="visibleLayoutBlocks"
            :selected-layout-block="selectedLayoutBlock"
            :selected-layout-box="selectedLayoutBox"
            :selected-layout-style="selectedLayoutStyle"
            :selected-layout-style-block="selectedLayoutStyleBlock"
            :selected-element="selectedElement"
            :selected-element-parent="selectedElementParent"
            :selected-element-locked="selectedElementLocked"
            :selected-element-auto-layout="selectedElementAutoLayout"
            :selected-element-is-root-or-free="selectedElementIsRootOrFree"
            :selected-element-bounds="selectedElementBounds"
            :selected-element-box="selectedElementBox"
            :selected-element-layer-info="selectedElementLayerInfo"
            :selected-qr-too-small="selectedQrTooSmall"
            :selected-qr-text-too-long="selectedQrTextTooLong"
            :element-field-defs="elementFieldDefs"
            :element-qr-content-defs="elementQrContentDefs"
            :element-layout-defs="elementLayoutDefs"
            :element-page-scope-defs="elementPageScopeDefs"
            :element-shape-defs="elementShapeDefs"
            :paper-short="paperShort"
            :renderer-kind-label="rendererKindLabel"
            :doc-type-label="docTypeLabel"
            :block-label="blockLabel"
            :element-label="elementLabel"
            :element-type-label="elementTypeLabel"
            :element-choice-label="elementChoiceLabel"
            :is-symbol-shape="isSymbolShape"
            @clear-layout-positions="clearLayoutPositions"
            @copy-layout-to="copyLayoutTo"
            @update-element="updateElement"
            @add-element="addElement"
            @update-element-geometry="updateElementGeometry"
            @center-selected-element="centerSelectedElement"
            @reset-selected-element-position="resetSelectedElementPosition"
            @move-selected-element-layer="moveSelectedElementLayer"
            @select-layout-block="selectLayoutBlock"
            @set-layout-geometry="setLayoutGeometry"
            @reset-layout-style="resetLayoutStyle"
            @set-layout-style="setLayoutStyle"
            @toggle-layout="toggleLayout"
          />
        </div>

        <TemplateEditorFooter
          :draft="draft"
          :more-menu-open="moreMenuOpen"
          :draft-versions="draftVersions"
          :current="current"
          :saving="saving"
          :resetting="resetting"
          :deleting-draft="deletingDraft"
          :set-import-input-element="setImportInputElement"
          @more-menu-change="moreMenuOpen = $event"
          @export-json="exportJson"
          @import-json="pickImportFile"
          @import-file="onImportFile"
          @delete-draft="requestDeleteDraft"
          @reset-default="resetToDefault"
          @save="save"
        />
        <TemplateShortcutsModal
          :visible="shortcutsOpen"
          @close="shortcutsOpen = false"
        />
        <TemplatePreflightPanel
          :visible="preflightOpen"
          :issues="preflightIssues"
          :error-count="preflightErrorCount"
          :warning-count="preflightWarningCount"
          @close="preflightOpen = false"
          @focus-issue="focusPreflightIssue"
        />
      </div>
    </BaseModal>

    <TemplateImportReviewModal
      :review="importReview"
      :busy="importReviewBusy"
      :item-label="packageItemLabel"
      :action-label="packageActionLabel"
      :action-class="packageActionClass"
      @cancel="cancelImportReview"
      @confirm="confirmImportReview"
    />

    <!-- 删除草稿确认：统一使用项目确认弹窗规范 -->
    <ConfirmDialog
      write-action
      :visible="deleteDraftDialogVisible"
      :title="deleteDraftTargetVersion ? $tv('Eliminar borrador') : $tv('Eliminar borradores')"
      :message="
        deleteDraftTargetVersion
          ? $tv('¿Eliminar este borrador? Los cambios sin guardar se descartarán; esta acción no se puede deshacer.')
          : $tv('¿Eliminar los borradores guardados? Los cambios sin guardar se descartarán; esta acción no se puede deshacer.')
      "
      :cancel-text="$tv('Cancelar')"
      :confirm-text="$tv('Eliminar')"
      @cancel="cancelDeleteDraft"
      @confirm="confirmDeleteDraft"
    />

    <!-- 切换组合放弃未保存修改确认 -->
    <ConfirmDialog
      :visible="discardDialogVisible"
      :title="$tv('Descartar cambios')"
      :message="$tv('Hay cambios sin guardar. ¿Descartar?')"
      :cancel-text="$tv('Cancelar')"
      :confirm-text="$tv('Descartar')"
      @cancel="cancelDiscardCombo"
      @confirm="confirmDiscardCombo"
    />
  </div>
</template>

<script setup>
import { onBeforeUnmount, onMounted } from "vue";
import BaseModal from "./ui/BaseModal.vue";
import ConfirmDialog from "./ConfirmDialog.vue";
import { printTemplatesApi } from "../api/printTemplates";
import { localize } from "../composables/useI18n";
import { useNotifications } from "../composables/useNotifications";
import { usePrintAgent } from "../composables/usePrintAgent";
import { rendererKindLabel } from "../utils/print/previewSwitcher";
import { packageActionClass } from "../utils/print/templatePackage";
import { useDraftHistory } from "../composables/useDraftHistory";
import { ZOOM_PRESETS, usePreviewViewport } from "../composables/usePreviewViewport";
import TemplateImportReviewModal from "./print/TemplateImportReviewModal.vue";
import TemplateListSidebar from "./print/TemplateListSidebar.vue";
import TemplateQuickGuide from "./print/TemplateQuickGuide.vue";
import TemplateEditorWindowBar from "./print/TemplateEditorWindowBar.vue";
import TemplateEditorLeftPanel from "./print/TemplateEditorLeftPanel.vue";
import TemplatePreviewWorkspace from "./print/TemplatePreviewWorkspace.vue";
import TemplateEditorFooter from "./print/TemplateEditorFooter.vue";
import TemplateVersionHistory from "./print/TemplateVersionHistory.vue";
import TemplateShortcutsModal from "./print/TemplateShortcutsModal.vue";
import TemplatePreflightPanel from "./print/TemplatePreflightPanel.vue";
import TemplateElementsSection from "./print/TemplateElementsSection.vue";
import TemplateInspectorPanel from "./print/TemplateInspectorPanel.vue";
import { useCalibration } from "../composables/useCalibration";
import { useBlockLayout } from "../composables/useBlockLayout";
import { useFreeLayout } from "../composables/useFreeLayout";
import { usePrintTemplateElements } from "../composables/usePrintTemplateElements";
import { usePrintTemplateWorkflow } from "../composables/usePrintTemplateWorkflow";
import { usePrintTemplateTransfer } from "../composables/usePrintTemplateTransfer";
import { usePrintTemplatePreview } from "../composables/usePrintTemplatePreview";
import { usePrintTemplatePreviewBridge } from "../composables/usePrintTemplatePreviewBridge";
import { usePrintTemplateOptions } from "../composables/usePrintTemplateOptions";
import { usePrintTemplatePanelState } from "../composables/usePrintTemplatePanelState";
import {
  A4_LAYOUT_BLOCKS,
  A4_POSITION_DOCS,
  LABEL_LAYOUT_BLOCKS,
  LAYOUT_STYLE_DEFAULTS,
  LAYOUT_STYLE_KEYS,
  PDF_FREE_LAYOUT_PAPERS,
  usePrintTemplateLayoutTargets,
} from "../composables/usePrintTemplateLayoutTargets";
import { usePrintTemplatePanelFlow } from "../composables/usePrintTemplatePanelFlow";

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
</script>
