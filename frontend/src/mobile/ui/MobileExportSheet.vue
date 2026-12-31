<template>
  <MobileBottomSheet
    :open="open"
    :title="title || labels.title"
    body-class="px-4 py-4"
    @close="$emit('cancel')"
  >
    <div class="space-y-3">
      <section v-if="showScope && scopeOptions.length > 1">
        <p class="mb-2 text-[10px] font-bold uppercase tracking-wider text-muted">{{ labels.scopeLabel }}</p>
        <MobileSegment
          :model-value="scope"
          :options="scopeOptions"
          @update:model-value="scope = $event"
        />
      </section>

      <section>
        <p class="mb-2 text-[10px] font-bold uppercase tracking-wider text-muted">{{ labels.langLabel }}</p>
        <MobileSegment
          :model-value="lang"
          :options="langOptions"
          @update:model-value="lang = $event"
        />
      </section>

      <section>
        <p class="mb-2 text-[10px] font-bold uppercase tracking-wider text-muted">{{ labels.formatLabel }}</p>
        <MobileSegment
          :model-value="format"
          :options="formatOptions"
          @update:model-value="format = $event"
        />
        <p class="mt-2.5 flex items-start gap-1.5 rounded-xl bg-surface-muted px-3 py-2 text-[11px] leading-relaxed text-secondary">
          <Info :size="14" class="mt-0.5 shrink-0 text-accent" />
          <span>{{ formatHint }}</span>
        </p>
      </section>
    </div>

    <template #footer>
      <div class="grid grid-cols-2 gap-2">
        <MobileButton variant="secondary" block data-testid="mobile-export-cancel" @click="$emit('cancel')">
          {{ labels.cancel }}
        </MobileButton>
        <MobileButton variant="primary" block data-testid="mobile-export-confirm" @click="confirm">
          <Download :size="16" />
          {{ labels.confirm }}
        </MobileButton>
      </div>
    </template>
  </MobileBottomSheet>
</template>

<script setup>
import { computed, ref, watch } from "vue";
import { Download, Info } from "lucide-vue-next";
import MobileBottomSheet from "./MobileBottomSheet.vue";
import MobileSegment from "./MobileSegment.vue";
import MobileButton from "./MobileButton.vue";
import { localizeReactive } from "../../composables/useI18n";

const props = defineProps({
  open: { type: Boolean, default: false },
  title: { type: String, default: "" },
  defaultLang: { type: String, default: "es" },
  defaultFormat: { type: String, default: "xlsx" },
  allowedFormats: { type: Array, default: () => ["xlsx", "csv", "pdf"] },
  showScope: { type: Boolean, default: false },
  scopeOptions: { type: Array, default: () => [] },
  defaultScope: { type: String, default: "all" },
});
const emit = defineEmits(["cancel", "confirm"]);

const lang = ref(props.defaultLang);
const format = ref(props.defaultFormat);
const scope = ref(props.defaultScope);

const labels = localizeReactive({
  title: "Exportar datos",
  scopeLabel: "Alcance del archivo",
  langLabel: "Idioma del archivo",
  formatLabel: "Formato",
  cancel: "Cancelar",
  confirm: "Exportar",
  xlsxHint: "Excel (.xlsx) para revisar, compartir y conservar varias hojas.",
  csvHint: "CSV (.csv) para reimportar o intercambiar datos.",
  pdfHint: "PDF listo para imprimir o enviar.",
});

const langOptions = [
  { key: "es", label: "Español" },
  { key: "zh", label: "中文" },
  { key: "en", label: "English" },
];

const formatOptions = computed(() => {
  const allowed = props.allowedFormats || [];
  const list = [];
  if (allowed.includes("xlsx")) list.push({ key: "xlsx", label: "Excel" });
  if (allowed.includes("csv")) list.push({ key: "csv", label: "CSV" });
  if (allowed.includes("pdf")) list.push({ key: "pdf", label: "PDF" });
  return list;
});

const formatHint = computed(() => {
  if (format.value === "pdf") return labels.pdfHint;
  if (format.value === "csv") return labels.csvHint;
  return labels.xlsxHint;
});

const EXPORT_LANG_KEY = "nova_mobile_export_lang";
const EXPORT_FORMAT_KEY = "nova_mobile_export_format";

function readStorage(key) {
  try {
    return localStorage.getItem(key) || "";
  } catch {
    return "";
  }
}

function writeStorage(key, value) {
  try {
    localStorage.setItem(key, value);
  } catch {
    // localStorage 不可用时仅本次选择生效。
  }
}

watch(
  () => props.open,
  (open) => {
    if (!open) return;
    const savedLang = readStorage(EXPORT_LANG_KEY);
    lang.value = langOptions.some((option) => option.key === savedLang) ? savedLang : props.defaultLang;
    const allowed = props.allowedFormats || [];
    const savedFormat = readStorage(EXPORT_FORMAT_KEY);
    format.value = allowed.includes(savedFormat) ? savedFormat : props.defaultFormat;
    scope.value = props.defaultScope;
  },
  { immediate: true },
);

function confirm() {
  writeStorage(EXPORT_LANG_KEY, lang.value);
  writeStorage(EXPORT_FORMAT_KEY, format.value);
  emit("confirm", { lang: lang.value, format: format.value, scope: scope.value });
}
</script>