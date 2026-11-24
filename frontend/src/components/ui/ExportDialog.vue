<!-- src/components/ui/ExportDialog.vue -->
<template>
  <BaseModal :visible="visible" :title="title || labels.title" size="md" @close="$emit('cancel')">
    <div class="space-y-5">
      <div v-if="showScope && scopeOptions.length">
        <label class="block text-xs font-medium text-muted mb-2">{{ labels.scopeLabel }}</label>
        <BaseSelect v-model="scope" :options="scopeOptions" />
      </div>
      <div>
        <label class="block text-xs font-medium text-muted mb-2">{{ labels.langLabel }}</label>
        <BaseSelect v-model="lang" :options="langOptions" />
      </div>
      <div>
        <label class="block text-xs font-medium text-muted mb-2">{{ labels.formatLabel }}</label>
        <div class="grid gap-2" :class="formatOptions.length === 3 ? 'grid-cols-3' : 'grid-cols-2'">
          <button
            v-for="opt in formatOptions"
            :key="opt.value"
            type="button"
            class="flex flex-col items-start gap-1.5 rounded-lg border px-3 py-3 text-left transition-colors"
            :class="format === opt.value
              ? 'border-accent bg-accent/5 text-primary'
              : 'border-line bg-surface text-secondary hover:border-accent/40 hover:bg-surface-raised'"
            :aria-pressed="format === opt.value"
            @click="format = opt.value"
          >
            <component :is="opt.icon" :size="20" :class="format === opt.value ? 'text-accent' : 'text-muted'" />
            <span class="text-sm font-bold">{{ opt.label }}</span>
            <span class="text-[10px] leading-snug text-muted">{{ opt.hint }}</span>
          </button>
        </div>
        <p class="mt-3 text-[11px] leading-relaxed text-muted">{{ labels.formatHint }}</p>
      </div>
    </div>

    <template #footer>
      <div class="flex items-center justify-end gap-3">
        <AppButton variant="ghost" size="md" @click="$emit('cancel')">{{ labels.cancel }}</AppButton>
        <AppButton variant="primary" size="md" :icon="Download" @click="confirm">{{ labels.confirm }}</AppButton>
      </div>
    </template>
  </BaseModal>
</template>

<script setup>
import { computed, ref, watch } from "vue";
import { Download, FileSpreadsheet, FileText, FileType2 } from "lucide-vue-next";
import BaseModal from "./BaseModal.vue";
import BaseSelect from "./BaseSelect.vue";
import AppButton from "./AppButton.vue";
import { localize } from "../../composables/useI18n";

const props = defineProps({
  visible: { type: Boolean, default: false },
  title: { type: String, default: "" },
  defaultLang: { type: String, default: "es" },
  defaultFormat: { type: String, default: "xlsx" },
  allowCsv: { type: Boolean, default: true },
  allowedFormats: { type: Array, default: () => ["xlsx", "csv", "pdf"] },
  showScope: { type: Boolean, default: false },
  scopeOptions: { type: Array, default: () => [] },
  defaultScope: { type: String, default: "all" },
});
const emit = defineEmits(["cancel", "confirm"]);

const lang = ref(props.defaultLang);
const format = ref(props.defaultFormat);
const scope = ref(props.defaultScope);

watch(
  () => props.visible,
  (v) => {
    if (v) {
      lang.value = props.defaultLang;
      format.value = props.defaultFormat;
      scope.value = props.defaultScope;
    }
  },
);

const formatOptions = computed(() => {
  const allowed = props.allowedFormats || [];
  const list = [];
  if (allowed.includes("xlsx")) list.push({ label: "Excel", value: "xlsx", hint: localize(".xlsx · varias hojas"), icon: FileSpreadsheet });
  if (allowed.includes("csv") && props.allowCsv) list.push({ label: "CSV", value: "csv", hint: localize(".csv · texto plano"), icon: FileText });
  if (allowed.includes("pdf")) list.push({ label: "PDF", value: "pdf", hint: localize(".pdf · listo para imprimir"), icon: FileType2 });
  return list;
});

const isCsvOnly = computed(
  () => formatOptions.value.length === 1 && formatOptions.value[0].value === "csv",
);

const formatHint = computed(() => {
  if (format.value === "pdf") {
    return localize("PDF listo para imprimir o enviar.");
  }
  if (isCsvOnly.value) {
    return localize("CSV (.csv) para intercambiar datos y abrir en Excel.");
  }
  if (format.value === "csv") {
    return localize("CSV (.csv) para reimportar o intercambiar datos.");
  }
  return localize("Excel (.xlsx) para revisar, compartir y conservar varias hojas.");
});

const labels = computed(() =>
  localize({
    title: "Exportar datos",
    scopeLabel: "Alcance del archivo",
    langLabel: "Idioma del archivo",
    formatLabel: "Formato",
    formatHint: formatHint.value,
    cancel: "Cancelar",
    confirm: "Exportar",
  }),
);

const langOptions = [
  { label: "Español", value: "es" },
  { label: "中文", value: "zh" },
  { label: "English", value: "en" },
];

function confirm() {
  emit("confirm", { lang: lang.value, format: format.value, scope: scope.value });
}
</script>
