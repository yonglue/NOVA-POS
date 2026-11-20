<!-- src/components/ui/ExportDialog.vue -->
<template>
  <BaseModal :visible="visible" :title="title || labels.title" size="sm" @close="$emit('cancel')">
    <div class="space-y-5">
      <div>
        <label class="block text-xs font-medium text-muted mb-2">{{ labels.langLabel }}</label>
        <BaseSelect v-model="lang" :options="langOptions" />
      </div>
      <div>
        <label class="block text-xs font-medium text-muted mb-2">{{ labels.formatLabel }}</label>
        <BaseSelect v-model="format" :options="formatOptions" />
        <p class="mt-2 text-[11px] leading-relaxed text-muted">{{ labels.formatHint }}</p>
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
import { Download } from "lucide-vue-next";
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
  allowedFormats: { type: Array, default: () => ["xlsx", "csv"] },
});
const emit = defineEmits(["cancel", "confirm"]);

const lang = ref(props.defaultLang);
const format = ref(props.defaultFormat);

watch(
  () => props.visible,
  (v) => {
    if (v) {
      lang.value = props.defaultLang;
      format.value = props.defaultFormat;
    }
  },
);

const formatOptions = computed(() => {
  const allowed = props.allowedFormats || [];
  const list = [];
  if (allowed.includes("xlsx")) list.push({ label: "Excel (.xlsx)", value: "xlsx" });
  if (allowed.includes("csv") && props.allowCsv) list.push({ label: "CSV (.csv)", value: "csv" });
  if (allowed.includes("pdf")) list.push({ label: "PDF (.pdf)", value: "pdf" });
  return list;
});

const isCsvOnly = computed(
  () => formatOptions.value.length === 1 && formatOptions.value[0].value === "csv",
);

const formatHint = computed(() => {
  if (format.value === "pdf") {
    return localize("PDF para imprimir o enviar el resumen ejecutivo.");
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
  emit("confirm", { lang: lang.value, format: format.value });
}
</script>
