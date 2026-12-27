<template>
<div v-if="activeTab === 'exportar'" class="grid grid-cols-1 items-start gap-4 xl:grid-cols-[minmax(0,1fr)_340px]">
  <div class="min-w-0 space-y-4">
    <div class="bg-surface p-6 rounded-xl border border-line shadow-sm space-y-5 flex flex-col">
      <div class="flex items-center gap-3 border-b border-line pb-4">
        <div class="w-10 h-10 rounded-xl bg-accent/10 text-accent flex items-center justify-center font-bold text-lg shadow-sm">
          <FileSpreadsheet :size="20" />
        </div>
        <div>
          <h3 class="font-bold text-primary text-base">{{ tExt.exportTitle }}</h3>
          <p class="text-xs text-muted mt-0.5">{{ tExt.exportSub }}</p>
        </div>
      </div>
      <div class="grid grid-cols-1 sm:grid-cols-2 gap-3">
        <AppButton variant="secondary" size="lg" block :icon="FileSpreadsheet" @click="$emit('export-parts')">
          {{ tExt.btnExportParts }}
        </AppButton>
        <AppButton variant="secondary" size="lg" block :icon="FileSpreadsheet" @click="$emit('export-clients')">
          {{ tExt.btnExportClients }}
        </AppButton>
      </div>
      <AppButton variant="secondary" size="lg" block class="mt-auto" :icon="Database" @click="$emit('download-db')">
        {{ tExt.btnDownloadDb }}
      </AppButton>
    </div>

    <div class="bg-surface p-6 rounded-xl border border-line shadow-sm space-y-4">
      <div class="flex items-center gap-3 border-b border-line pb-4">
        <div class="w-10 h-10 rounded-xl bg-accent/10 text-accent flex items-center justify-center font-bold text-lg shadow-sm">
          <UploadCloud :size="20" />
        </div>
        <div>
          <h3 class="font-bold text-primary text-base">{{ tExt.importTitle }}</h3>
          <p class="text-xs text-muted mt-0.5">{{ tExt.importSub }}</p>
        </div>
      </div>
      <div class="flex gap-2">
        <AppButton variant="ghost" size="md" class="flex-1 text-success bg-success/10 hover:bg-success/15 ring-1 ring-success/25" :icon="Download" @click="$emit('download-template')">
          {{ tExt.btnDownloadTemplate }}
        </AppButton>
      </div>
      <div class="border-2 border-dashed border-line rounded-xl p-6 text-center hover:bg-surface-raised transition-colors flex-1 flex flex-col justify-center">
        <input type="file" ref="fileInputRef" accept=".csv, .xlsx, .xls" @change="$emit('file-select', $event)" class="w-full text-xs text-muted file:mr-4 file:py-2 file:px-4 file:rounded-lg file:border-0 file:text-xs file:font-semibold file:bg-accent/10 file:text-accent hover:file:bg-accent/20 cursor-pointer" />
        <p class="text-[11px] text-muted mt-3">{{ tExt.fileHint }}</p>
      </div>
      <label v-if="selectedFile" class="mt-3 flex items-start gap-2 text-xs text-muted cursor-pointer">
        <input type="checkbox" v-model="syncStock" class="mt-0.5 accent-accent" />
        <span>{{ tExt.stockSyncLabel }}</span>
      </label>
      <div v-if="selectedFile" class="mt-2 flex gap-2">
        <AppButton variant="secondary" size="md" block :icon="Eye" @click="$emit('preview-import')">
          {{ tExt.btnPreviewImport }}
        </AppButton>
        <AppButton variant="primary" size="md" block :icon="UploadCloud" write-action @click="$emit('confirm-import')">
          {{ tExt.btnConfirmImport }}
        </AppButton>
      </div>
      <div v-if="previewResult" class="mt-2 rounded-lg border border-line bg-surface-raised p-3 text-xs text-muted space-y-1">
        <p class="font-semibold text-primary">{{ tExt.previewTitle }}</p>
        <p>{{ tExt.previewCreate }}: {{ previewResult.created_count }} · {{ tExt.previewUpdate }}: {{ previewResult.updated_count }} · {{ tExt.previewSkip }}: {{ previewResult.skipped_count }} · {{ tExt.previewStock }}: {{ previewResult.stock_adjusted_count }}</p>
      </div>
    </div>
  </div>

  <aside class="min-w-0 space-y-4" data-testid="export-guide">
    <div class="rounded-xl border border-line bg-surface p-5 shadow-sm">
      <h3 class="text-base font-bold text-primary">{{ $tv("Guía rápida") }}</h3>
      <ol class="mt-4 space-y-3 text-xs leading-relaxed text-muted">
        <li class="flex gap-3"><span class="flex h-6 w-6 shrink-0 items-center justify-center rounded-full bg-accent/10 font-black text-accent">1</span><span>{{ $tv("Descargue primero una copia de seguridad antes de importar en masa.") }}</span></li>
        <li class="flex gap-3"><span class="flex h-6 w-6 shrink-0 items-center justify-center rounded-full bg-accent/10 font-black text-accent">2</span><span>{{ $tv("Use la plantilla y revise que las columnas coincidan antes de subir el archivo.") }}</span></li>
        <li class="flex gap-3"><span class="flex h-6 w-6 shrink-0 items-center justify-center rounded-full bg-accent/10 font-black text-accent">3</span><span>{{ $tv("Ejecute Vista previa y confirme solo si los conteos son correctos.") }}</span></li>
      </ol>
    </div>
    <div class="rounded-xl border border-line bg-surface p-5 text-xs leading-relaxed text-muted shadow-sm">
      <p class="font-bold text-primary">{{ $tv("Buenas prácticas") }}</p>
      <ul class="mt-2 space-y-2">
        <li class="flex gap-2"><span class="text-accent">•</span><span>{{ $tv("Exportar productos y clientes no modifica datos.") }}</span></li>
        <li class="flex gap-2"><span class="text-accent">•</span><span>{{ $tv("La importación actualiza por código/marca; no borra los productos que no aparecen en el archivo.") }}</span></li>
        <li class="flex gap-2"><span class="text-accent">•</span><span>{{ $tv("Si activa sincronizar stock, se generarán movimientos de ajuste.") }}</span></li>
      </ul>
    </div>
    <div class="rounded-xl border border-warning/20 bg-warning/10 p-4 text-xs leading-relaxed text-warning">
      {{ $tv("No cierre la pestaña durante una importación. Si algo falla, restaure el respaldo descargado.") }}
    </div>
  </aside>
</div>
</template>

<script setup>
import { FileSpreadsheet, Database, UploadCloud, Download, Eye } from "lucide-vue-next";
import AppButton from "../ui/AppButton.vue";

defineProps({
  tExt: { type: Object, required: true },
  selectedFile: { type: [Object, File], default: null },
  previewResult: { type: Object, default: null },
});

const syncStock = defineModel("syncStock", { type: Boolean, default: false });

defineEmits([
  "export-parts",
  "export-clients",
  "download-db",
  "download-template",
  "file-select",
  "preview-import",
  "confirm-import",
]);
</script>
