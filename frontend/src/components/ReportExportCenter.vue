<!-- src/components/ReportExportCenter.vue -->
<template>
  <BaseModal
    :visible="visible"
    :title="labels.title"
    size="lg"
    body-class="p-0"
    @close="$emit('cancel')"
  >
    <div class="space-y-5 p-6">
      <div class="flex items-start justify-between gap-4">
        <div>
          <p class="text-sm font-bold text-primary">{{ labels.scope }}</p>
          <p class="mt-1 text-[11px] leading-relaxed text-muted">{{ labels.scopeHint }}</p>
        </div>
        <div class="flex shrink-0 items-center gap-2">
          <button
            type="button"
            class="rounded-md border border-line px-2.5 py-1.5 text-[11px] font-bold text-secondary transition-colors hover:border-line-strong hover:text-primary"
            @click="selectAll"
          >
            {{ labels.selectAll }}
          </button>
          <button
            type="button"
            class="rounded-md border border-line px-2.5 py-1.5 text-[11px] font-bold text-secondary transition-colors hover:border-line-strong hover:text-primary"
            @click="clearAll"
          >
            {{ labels.clear }}
          </button>
        </div>
      </div>

      <div class="max-h-[42vh] space-y-2 overflow-y-auto pr-1">
        <div
          v-for="section in sections"
          :key="section.key"
          class="overflow-hidden rounded-xl border border-line/80 bg-surface-raised/20"
        >
          <label
            class="flex cursor-pointer items-center gap-3 border-b border-line/60 bg-surface px-3 py-2.5"
          >
            <input
              type="checkbox"
              class="h-4 w-4 shrink-0 accent-accent"
              :checked="isGroupSelected(section)"
              @change="toggleGroup(section)"
            />
            <span class="text-xs font-bold text-primary">{{ section.label }}</span>
            <span class="ml-auto text-[10px] text-muted">
              {{ selectedCountForSection(section) }}/{{ sectionTokenCount(section) }}
            </span>
          </label>

          <div v-if="section.reports.length" class="grid grid-cols-1 gap-1 p-2 sm:grid-cols-2">
            <label
              v-for="report in section.reports"
              :key="targetToken(section.key, report.key)"
              class="flex cursor-pointer items-center gap-2 rounded-lg px-2.5 py-2 transition-colors hover:bg-surface-raised"
            >
              <input
                type="checkbox"
                class="h-4 w-4 shrink-0 accent-accent"
                :checked="isSelected(targetToken(section.key, report.key))"
                @change="toggleTarget(targetToken(section.key, report.key))"
              />
              <span class="truncate text-xs text-secondary">{{ report.label }}</span>
            </label>
          </div>
        </div>
      </div>

      <div class="grid grid-cols-1 gap-4 border-t border-line/60 pt-4 sm:grid-cols-2">
        <div class="sm:col-span-2">
          <label class="mb-2 block text-xs font-medium text-muted">{{ labels.period }}</label>
          <BaseDateRange
            :start-date="start"
            :end-date="end"
            :include-all="false"
            :clearable="false"
            :disabled="!periodAffectsSelection"
            size="md"
            fluid
            test-id="report-export-date-range"
            :panel-z="210"
            @update:startDate="start = $event"
            @update:endDate="end = $event"
          />
        </div>
        <div>
          <label class="mb-2 block text-xs font-medium text-muted">{{ labels.langLabel }}</label>
          <BaseSelect v-model="selectedLang" :options="langOptions" />
        </div>
        <div v-if="hasProductsSelected">
          <label class="mb-2 block text-xs font-medium text-muted">{{ labels.productMode }}</label>
          <BaseSelect v-model="mode" :options="modeOptions" />
        </div>
      </div>

      <div class="rounded-lg border border-line/60 bg-surface-raised/40 px-3 py-2.5">
        <p class="text-[11px] leading-relaxed text-muted">
          {{ labels.formatHint }}
        </p>
        <p class="mt-1 font-mono text-[11px] font-bold text-primary">
          {{ labels.selected }}: {{ selected.length }}
        </p>
      </div>
    </div>

    <template #footer>
      <div class="flex items-center justify-between gap-3">
        <p class="text-[11px] text-muted">{{ labels.footerHint }}</p>
        <div class="flex items-center gap-3">
          <AppButton variant="ghost" size="md" @click="$emit('cancel')">{{ labels.cancel }}</AppButton>
          <AppButton
            variant="primary"
            size="md"
            :icon="Download"
            :disabled="!selected.length"
            @click="confirm"
          >
            {{ labels.confirm }}
          </AppButton>
        </div>
      </div>
    </template>
  </BaseModal>
</template>

<script setup>
import { computed, ref, watch } from "vue";
import { Download } from "lucide-vue-next";
import BaseModal from "./ui/BaseModal.vue";
import BaseDateRange from "./ui/BaseDateRange.vue";
import BaseSelect from "./ui/BaseSelect.vue";
import AppButton from "./ui/AppButton.vue";
import { localize } from "../composables/useI18n";

const props = defineProps({
  visible: { type: Boolean, default: false },
  lang: { type: String, default: "es" },
  startDate: { type: String, default: "" },
  endDate: { type: String, default: "" },
  defaultTargets: { type: Array, default: () => [] },
  sections: { type: Array, default: () => [] },
});

const emit = defineEmits(["cancel", "confirm"]);

const selected = ref([]);
const start = ref("");
const end = ref("");
const selectedLang = ref("es");
const mode = ref("resumido");

watch(
  () => props.visible,
  (visible) => {
    if (!visible) return;
    selected.value = [...props.defaultTargets];
    start.value = props.startDate;
    end.value = props.endDate;
    selectedLang.value = props.lang;
    mode.value = "resumido";
  },
);

function targetToken(sectionKey, reportKey) {
  return reportKey ? `${sectionKey}:${reportKey}` : sectionKey;
}

function sectionReportTokens(section) {
  return section.reports.length
    ? section.reports.map((report) => targetToken(section.key, report.key))
    : [section.key];
}

function sectionTokenCount(section) {
  return sectionReportTokens(section).length;
}

function selectedCountForSection(section) {
  return sectionReportTokens(section).filter((token) => selected.value.includes(token)).length;
}

function isGroupSelected(section) {
  return selectedCountForSection(section) === sectionTokenCount(section);
}

function isSelected(token) {
  return selected.value.includes(token);
}

function toggleTarget(token) {
  if (isSelected(token)) {
    selected.value = selected.value.filter((item) => item !== token);
  } else {
    selected.value = [...selected.value, token];
  }
}

function toggleGroup(section) {
  const tokens = sectionReportTokens(section);
  if (isGroupSelected(section)) {
    selected.value = selected.value.filter((item) => !tokens.includes(item));
  } else {
    selected.value = [...new Set([...selected.value, ...tokens])];
  }
}

function selectAll() {
  selected.value = props.sections.flatMap((section) => sectionReportTokens(section));
}

function clearAll() {
  selected.value = [];
}

const hasProductsSelected = computed(() => selected.value.includes("sales:products"));

const SNAPSHOT_SECTIONS = new Set(["inventory", "clients", "suppliers"]);
const periodAffectsSelection = computed(() => {
  if (!selected.value.length) return true;
  return selected.value.some((token) => !SNAPSHOT_SECTIONS.has(token.split(":")[0]));
});

const langOptions = [
  { label: "Español", value: "es" },
  { label: "中文", value: "zh" },
  { label: "English", value: "en" },
];

const modeOptions = computed(() => [
  { label: localize("Resumido"), value: "resumido" },
  { label: localize("Detallado"), value: "detallado" },
]);

const labels = computed(() =>
  localize({
    title: "Exportar reportes",
    scope: "Reportes a incluir",
    scopeHint: "Elige uno o varios reportes. Se exportan en un solo Excel, con una hoja Índice.",
    selectAll: "Seleccionar todo (exporta por grupos)",
    clear: "Limpiar",
    period: "Período de los reportes",
    langLabel: "Idioma del archivo",
    productMode: "Modo de productos",
    formatHint: "Formato: Excel (.xlsx). Cada reporte seleccionado se genera como una hoja independiente; PDF queda reservado para el resumen.",
    selected: "Reportes seleccionados",
    footerHint: "La selección se valida contra tus permisos.",
    cancel: "Cancelar",
    confirm: "Exportar selección",
  }),
);

function confirm() {
  emit("confirm", {
    targets: selected.value.join(","),
    lang: selectedLang.value,
    format: "xlsx",
    startDate: start.value,
    endDate: end.value,
    mode: mode.value,
  });
}
</script>
