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
    <TemplateEditorModal :editor="editor" />
  </div>
</template>

<script setup>
import { defineAsyncComponent } from "vue";
import TemplateListSidebar from "./print/TemplateListSidebar.vue";
import TemplateQuickGuide from "./print/TemplateQuickGuide.vue";
const TemplateEditorModal = defineAsyncComponent(() => import("./print/TemplateEditorModal.vue"));
import { usePrintTemplateEditor } from "../composables/usePrintTemplateEditor";

const editor = usePrintTemplateEditor();
const {
  loadingList, comboGroups, pdfPaper, pdfPaperOptions, thermalPaper, thermalPaperOptions,
  exportingPackage, previewingPackage, docIcon,
  exportTemplatePackage, onPackageImportFile, choosePdfPaper, chooseThermalPaper, selectDoc,
} = editor;
</script>
