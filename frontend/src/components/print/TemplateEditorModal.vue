<template>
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
        @patch-draft="patchDraft"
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
</template>

<script setup>
import BaseModal from "../ui/BaseModal.vue";
import ConfirmDialog from "../ConfirmDialog.vue";
import { rendererKindLabel } from "../../utils/print/previewSwitcher";
import { packageActionClass } from "../../utils/print/templatePackage";
import { ZOOM_PRESETS } from "../../composables/usePreviewViewport";
import TemplateImportReviewModal from "./TemplateImportReviewModal.vue";
import TemplateEditorWindowBar from "./TemplateEditorWindowBar.vue";
import TemplateEditorLeftPanel from "./TemplateEditorLeftPanel.vue";
import TemplatePreviewWorkspace from "./TemplatePreviewWorkspace.vue";
import TemplateEditorFooter from "./TemplateEditorFooter.vue";
import TemplateVersionHistory from "./TemplateVersionHistory.vue";
import TemplateShortcutsModal from "./TemplateShortcutsModal.vue";
import TemplatePreflightPanel from "./TemplatePreflightPanel.vue";
import TemplateElementsSection from "./TemplateElementsSection.vue";
import TemplateInspectorPanel from "./TemplateInspectorPanel.vue";

const props = defineProps({
  editor: { type: Object, required: true },
});

const {
  current, loadingDetail, draft, nameInput, noteInput, versions, saving, resetting,
  deletingDraft, deletingDraftVersion, copyLayoutMenuOpen, copyingLayout, deleteDraftDialogVisible, deleteDraftTargetVersion, discardDialogVisible, activating,
  importReviewBusy, shortcutsOpen, preflightOpen, importReview, diffOpen, diffVersion, diffRows, editorOpen,
  openBasic, openPresets, openBlocks, openVersions, blockMenuType, moreMenuOpen, dragOverIndex, selectedLayoutBlock,
  previewEditPage, previewPageCount, layoutOverlap, previewOverflow, selectedElementIds, dirty, statusLabel, statusClass,
  onPreviewLoad, flashBlock, a4ContentSize, activePreset, activePresetId, applyPreset, columnDragKey, columnDropKey,
  comboKey, docTypeLabel, draftVersions, family, isSelected, labelLayoutOptions, labelLimits, labelOrientation,
  layoutChoiceName, orientationChoices, orientationSupported, paperShort, patchDraft, presetPreviewLines, presets, previewSwitcher, setLabelOrientation,
  setTemplateOrientation, tableColumnDefs, templateSettingsOptions, calibrationX, calibrationY, nudgeCalibration, resetCalibration, formatCalibration,
  toggleCalibration, comboMenuOpen, isCalibrationActive, isCalibrationTarget, isPdfSample, previewHtml, printPdfSample, printSample,
  samplePdfBusy, stepPreviewEditPage, isLabelLayoutTarget, isA4LayoutTarget, isLayoutTarget, isLayoutActive, previewZoom, fitMode,
  zoomMenuOpen, focusCanvas, panMode, stepZoom, pickZoomPreset, pickFitWidth, pickFitPage, togglePanMode,
  anyBlockOpen, blockLabel, elementSnippets, snippetName, elementTypeDefs, elementShapeDefs, elementFieldDefs, elementQrContentDefs,
  elementPageScopeDefs, elementLayoutDefs, elementLimit, copyLayoutTargets, elementList, elementsAvailable, orderedElementRows, selectedElement,
  selectedElementParent, isElementLocked, selectedElementLocked, selectedElementAutoLayout, selectedElementIsRootOrFree, selectedElementLayerInfo, selectedElementBox, elementTypeLabel,
  isSymbolShape, selectedQrTooSmall, selectedQrTextTooLong, elementChoiceLabel, elementLabel, addElement, duplicateElement, toggleElementLock,
  removeElement, moveElement, clearElementSelection, selectElement, selectLayoutBlock, hasUnlockedSelected, hasLockedSelected, selectedElementBounds,
  preflightIssues, preflightErrorCount, preflightWarningCount, focusPreflightIssue, deleteSnippet, exportElementSnippets, insertSnippet, onSnippetImportFile,
  saveSelectionAsSnippet, alignSelectedElements, centerSelectedElement, distributeSelectedElements, moveSelectedElementLayer, removeSelectedElements, resetSelectedElementPosition, setSelectedElementsLocked,
  updateElement, updateElementGeometry, clearLayoutPositions, resetLayoutStyle, selectedLayoutBox, selectedLayoutStyle, selectedLayoutStyleBlock, setLayoutGeometry,
  setLayoutStyle, toggleLayout, visibleLayoutBlocks, canUndo, canRedo, undoDraft, redoDraft, cancelDiscardCombo,
  confirmDiscardCombo, copyLayoutTo, save, requestDeleteDraft, cancelDeleteDraft, confirmDeleteDraft, resetToDefault, activateVersion,
  loadVersion, pickCombo, toggleFocusCanvas, closeEditor, onEditorVisible, exportJson, pickImportFile, onImportFile,
  packageItemLabel, packageActionLabel, cancelImportReview, confirmImportReview, diffWithVersion, blockEditorApi, setImportInputElement, setPreviewFrameElement,
} = props.editor;
</script>
