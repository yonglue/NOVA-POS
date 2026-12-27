<template>
  <div class="min-w-0 space-y-5">
    <!-- 页头 + 默认纸张 -->
    <section class="rounded-xl border border-line bg-surface p-6 shadow-sm">
      <div class="flex flex-wrap items-start gap-3">
        <div class="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-accent/10 text-accent">
          <Printer :size="20" />
        </div>
        <div class="min-w-0 flex-1">
          <h3 class="text-base font-bold text-primary">{{ $tv("Formatos de impresión") }}</h3>
          <p class="mt-1 max-w-2xl text-xs leading-relaxed text-muted">
            {{ $tv("Elija qué bloques y opciones salen en cada documento, por papel y tipo de impresión. La factura fiscal no se configura aquí.") }}
          </p>
        </div>
        <div class="flex flex-wrap items-center gap-2" data-testid="print-package-actions">
          <AppButton
            variant="secondary"
            size="sm"
            :icon="Download"
            :loading="exportingPackage"
            :disabled="exportingPackage || previewingPackage"
            data-testid="print-package-export"
            @click="$emit('export-package')"
          >{{ $tv("Exportar paquete") }}</AppButton>
          <AppButton
            variant="secondary"
            size="sm"
            :icon="Upload"
            :loading="previewingPackage"
            :disabled="exportingPackage || previewingPackage"
            data-testid="print-package-import"
            @click="triggerImport"
          >{{ $tv("Importar paquete") }}</AppButton>
          <input
            ref="fileInput"
            type="file"
            accept=".json,application/json"
            class="hidden"
            data-testid="print-package-import-input"
            @change="$emit('import-package-file', $event)"
          />
        </div>
      </div>
      <div class="mt-5 flex flex-wrap items-center gap-x-6 gap-y-3 border-t border-line pt-4">
        <div class="flex items-center gap-2" data-testid="pdf-paper-picker">
          <span class="text-xs font-semibold text-muted">{{ $tv("Papel PDF") }}</span>
          <div class="inline-flex overflow-hidden rounded-lg border border-line bg-surface-raised p-0.5">
            <button
              v-for="opt in pdfPaperOptions"
              :key="opt.value"
              type="button"
              class="rounded-md px-3 py-1.5 text-xs font-bold transition-colors"
              :class="pdfPaper === opt.value ? 'bg-accent text-white shadow-sm' : 'text-muted hover:bg-surface hover:text-primary'"
              :data-testid="`pdf-paper-${opt.value}`"
              @click="$emit('choose-pdf-paper', opt.value)"
            >
              {{ $tv(opt.label) }}
            </button>
          </div>
        </div>
        <div class="flex items-center gap-2" data-testid="thermal-paper-picker">
          <span class="text-xs font-semibold text-muted">{{ $tv("Papel térmico") }}</span>
          <div class="inline-flex overflow-hidden rounded-lg border border-line bg-surface-raised p-0.5">
            <button
              v-for="opt in thermalPaperOptions"
              :key="opt.value"
              type="button"
              class="rounded-md px-3 py-1.5 text-xs font-bold transition-colors"
              :class="thermalPaper === opt.value ? 'bg-accent text-white shadow-sm' : 'text-muted hover:bg-surface hover:text-primary'"
              :data-testid="`thermal-paper-${opt.value}`"
              @click="$emit('choose-thermal-paper', opt.value)"
            >
              {{ $tv(opt.label) }}
            </button>
          </div>
        </div>
      </div>
    </section>

    <!-- 单据卡片：点击打开大窗口编辑 -->
    <section class="rounded-xl border border-line bg-surface p-6 shadow-sm">
      <div class="flex flex-wrap items-center justify-between gap-2 pb-4">
        <h4 class="text-sm font-bold text-primary">{{ $tv("Documento") }}</h4>
        <p class="text-xs text-muted">{{ $tv("Haga clic en un documento para editarlo") }}</p>
      </div>
      <div v-if="loadingList" class="py-10 text-center text-sm text-muted">{{ $tv("Cargando...") }}</div>
      <div v-else class="grid gap-3 sm:grid-cols-2" data-testid="print-doc-groups">
        <button
          v-for="group in comboGroups"
          :key="group.doc_type"
          type="button"
          class="group flex w-full items-center justify-between gap-3 rounded-xl border border-line bg-surface-raised px-4 py-3.5 text-left transition-all hover:border-accent hover:bg-accent/5 hover:shadow-sm"
          :data-testid="`print-doc-group-${group.doc_type}`"
          @click="$emit('select-doc', group)"
        >
          <span class="min-w-0 flex-1">
            <span class="flex min-w-0 items-center gap-3">
              <span class="flex h-9 w-9 shrink-0 items-center justify-center rounded-lg border border-line bg-surface text-muted transition-colors group-hover:border-accent/40 group-hover:bg-accent/10 group-hover:text-accent">
                <component :is="docIcon(group.doc_type)" :size="18" />
              </span>
              <span class="block min-w-0 flex-1 truncate text-sm font-semibold text-primary" :title="$tv(group.label)">
                {{ $tv(group.label) }}
              </span>
            </span>
            <span class="mt-2 flex flex-wrap items-center gap-1.5 pl-12">
              <span class="inline-flex items-center rounded-md border border-line bg-surface px-2 py-0.5 text-[10px] font-semibold text-muted">{{ group.summary }}</span>
              <span v-if="group.customCount" class="rounded-full bg-accent/15 px-1.5 py-0.5 text-[10px] font-bold text-accent">{{ group.customCount }}</span>
              <span v-if="group.hasDraft" class="h-1.5 w-1.5 rounded-full bg-warning" :title="$tv('Borrador')"></span>
            </span>
          </span>
          <ChevronRight :size="16" class="shrink-0 text-muted transition-transform group-hover:translate-x-0.5 group-hover:text-accent" />
        </button>
      </div>
    </section>
  </div>
</template>

<script setup>
import { ref } from "vue";
import { ChevronRight, Download, Printer, Upload } from "lucide-vue-next";
import AppButton from "../ui/AppButton.vue";

const props = defineProps({
  loadingList: { type: Boolean, default: false },
  comboGroups: { type: Array, default: () => [] },
  pdfPaper: { type: String, default: "" },
  pdfPaperOptions: { type: Array, default: () => [] },
  thermalPaper: { type: String, default: "" },
  thermalPaperOptions: { type: Array, default: () => [] },
  exportingPackage: { type: Boolean, default: false },
  previewingPackage: { type: Boolean, default: false },
  docIcon: { type: Function, required: true },
});

defineEmits([
  "export-package",
  "import-package-file",
  "choose-pdf-paper",
  "choose-thermal-paper",
  "select-doc",
]);

const fileInput = ref(null);

function triggerImport() {
  if (props.exportingPackage || props.previewingPackage) return;
  fileInput.value?.click();
}
</script>
