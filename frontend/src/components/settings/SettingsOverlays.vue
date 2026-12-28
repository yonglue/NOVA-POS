<template>
<!-- 上传恢复全屏遮罩（阻断一切操作，防止 AdminShutdown） -->
<div v-if="isUploading || isRestoring" class="fixed inset-0 z-[99999] erp-modal-overlay flex flex-col items-center justify-center text-white">
  <Loader2 class="w-12 h-12 animate-spin text-accent mb-4" />
  <h2 class="text-xl font-bold">{{ $tv('Restaurando base de datos...') }}</h2>
  <p class="text-sm text-white/75 mt-2">{{ $tv("Por favor, no cierre ni actualice la página.") }}</p>
  <p v-if="restoreStage" class="text-xs text-white/60 mt-3">{{ restoreStage }}</p>
</div>

<!-- 导入进度遮罩 -->
<div v-if="isImporting" class="fixed inset-0 erp-modal-overlay z-50 flex flex-col items-center justify-center">
  <div class="bg-surface p-8 rounded-xl shadow-2xl w-96 text-center space-y-4">
    <Rocket class="w-12 h-12 text-accent animate-bounce mx-auto" />
    <h3 class="font-bold text-lg text-primary">{{ $tv('Subiendo y analizando datos') }}</h3>
    <div class="w-full bg-surface-muted rounded-full h-4 overflow-hidden">
      <div class="bg-accent h-4 rounded-full transition-all duration-300" :style="{ width: importProgress + '%' }"></div>
    </div>
    <p class="text-sm text-muted">{{ importProgress }}% {{ tExt.uploadProgressSuffix }}</p>
  </div>
</div>

<!-- 导入结果报告弹窗 -->
<BaseModal
  :visible="showImportReport"
  :title="$tv('Reporte de importación')"
  size="md"
  body-class="p-6 space-y-4"
  @update:visible="(v) => { if (!v) { showImportReport = false; $emit('close-report'); } }"
>
    <div class="grid grid-cols-2 gap-4">
      <div class="bg-success/10 p-4 rounded-xl text-center">
        <p class="text-xs text-success font-bold">{{ $tv("Importado con éxito") }}</p>
        <p class="text-2xl font-black text-success mt-1">{{ importStats.imported }}</p>
      </div>
      <div class="bg-danger/10 p-4 rounded-xl text-center">
        <p class="text-xs text-danger font-bold">{{ $tv("Omitidos / Fallidos") }}</p>
        <p class="text-2xl font-black text-danger mt-1">{{ importStats.skipped }}</p>
      </div>
    </div>
    <div v-if="importErrorDetails.length > 0" class="space-y-2">
      <p class="text-xs font-bold text-muted">{{ $tv("Detalles del error (máx. 5):") }}</p>
      <ul class="text-xs text-danger bg-danger/5 p-3 rounded-xl max-h-32 overflow-y-auto custom-scrollbar">
        <li v-for="(err, i) in importErrorDetails" :key="i" class="mb-1">{{ err }}</li>
      </ul>
    </div>
  <template #footer>
    <div class="flex justify-end">
      <AppButton variant="primary" size="md" @click="emit('close-report')">{{ $tv('Entendido') }}</AppButton>
    </div>
  </template>
</BaseModal>

<!-- 应用内更新安装遮罩 -->
<div v-if="isInstallingUpdate" class="fixed inset-0 z-[99999] erp-modal-overlay flex flex-col items-center justify-center text-white" data-testid="system-update-overlay">
  <Loader2 class="w-12 h-12 animate-spin text-accent mb-4" />
  <h2 class="text-xl font-bold">{{ $tv("Instalando actualización...") }}</h2>
  <p class="text-sm text-white/75 mt-2">{{ $tv("No apague ni reinicie esta computadora. La ventana se recargará automáticamente al terminar.") }}</p>
</div>
</template>

<script setup>
import { Loader2, Rocket } from "lucide-vue-next";
import BaseModal from "../ui/BaseModal.vue";
import AppButton from "../ui/AppButton.vue";

const showImportReport = defineModel("showImportReport", { type: Boolean, default: false });

defineProps({
  isUploading: { type: Boolean, default: false },
  isRestoring: { type: Boolean, default: false },
  restoreStage: { type: String, default: "" },
  isImporting: { type: Boolean, default: false },
  importProgress: { type: Number, default: 0 },
  tExt: { type: Object, required: true },
  importStats: { type: Object, default: () => ({}) },
  importErrorDetails: { type: Array, default: () => [] },
  isInstallingUpdate: { type: Boolean, default: false },
});

const emit = defineEmits(["close-report"]);
</script>
