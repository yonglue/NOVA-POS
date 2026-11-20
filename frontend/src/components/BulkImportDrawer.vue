<template>
  <SideDrawer
    :visible="visible"
    :title="isClients ? labels.titleClients : labels.titleSuppliers"
    :icon="UploadCloud"
    widthClass="max-w-[620px]"
    @close="close"
  >
    <div class="p-6 space-y-5">
      <div class="rounded-xl border border-line bg-surface-raised p-4 flex items-start justify-between gap-4">
        <div class="min-w-0">
          <p class="text-sm font-bold text-primary">{{ labels.secureTitle }}</p>
          <p class="mt-1 text-xs text-muted">{{ labels.subtitle }}</p>
          <p class="mt-2 text-[11px] text-muted">{{ labels.balanceHint }}</p>
        </div>
        <AppButton variant="secondary" size="sm" :icon="Download" class="shrink-0" @click="downloadTemplate">
          {{ labels.template }}
        </AppButton>
      </div>

      <div class="rounded-xl border-2 border-dashed border-line p-6 text-center hover:bg-surface-raised transition-colors">
        <input
          ref="fileInput"
          type="file"
          accept=".csv,.xlsx"
          class="hidden"
          @change="onFileChange"
        />
        <AppButton variant="secondary" size="sm" :icon="Upload" @click="fileInput?.click()">
          {{ labels.selectFile }}
        </AppButton>
        <p class="mt-3 text-xs font-semibold" :class="selectedFile ? 'text-primary' : 'text-muted'">
          {{ selectedFile ? selectedFile.name : labels.fileHint }}
        </p>
      </div>

      <div class="space-y-3 rounded-xl border border-line bg-surface p-4">
        <label class="flex items-start gap-3 text-xs text-secondary cursor-pointer">
          <input v-model="updateExisting" type="checkbox" class="mt-0.5 accent-accent" />
          <span>{{ labels.updateExisting }}</span>
        </label>
        <label class="flex items-start gap-3 text-xs text-secondary cursor-pointer">
          <input v-model="overwriteBalances" type="checkbox" class="mt-0.5 accent-accent" />
          <span>{{ labels.overwriteBalances }}</span>
        </label>
      </div>

      <div class="grid grid-cols-2 gap-3">
        <AppButton variant="secondary" size="md" block :icon="Eye" :loading="previewing" :disabled="importing" @click="preview">
          {{ labels.preview }}
        </AppButton>
        <AppButton variant="primary" size="md" block :icon="UploadCloud" write-action :loading="importing" :disabled="previewing" @click="confirmImport">
          {{ labels.confirm }}
        </AppButton>
      </div>

      <div v-if="previewData" class="rounded-xl border border-line bg-surface-raised p-4 space-y-3">
        <div class="flex items-center justify-between gap-2">
          <p class="text-sm font-black text-primary">{{ labels.previewTitle }}</p>
          <span class="rounded-full bg-accent/10 px-2 py-1 text-[10px] font-bold text-accent">{{ labels.totalRows }}: {{ previewData.total_rows }}</span>
        </div>
        <div class="grid grid-cols-4 gap-2">
          <div v-for="item in summaryItems" :key="item.key" class="rounded-lg border border-line bg-surface p-2 text-center">
            <div class="font-mono text-base font-black text-primary">{{ item.value }}</div>
            <div class="text-[9px] font-bold uppercase tracking-wider text-muted">{{ item.label }}</div>
          </div>
        </div>
        <p v-if="previewData.opening_count" class="text-[11px] font-semibold text-accent">
          {{ labels.openingDocs }}: {{ previewData.opening_count }}
        </p>
        <div v-if="previewData.preview?.length" class="divide-y divide-line/60 rounded-lg border border-line bg-surface overflow-hidden">
          <div v-for="row in previewData.preview" :key="`${row.row}-${row.name}`" class="flex items-center justify-between gap-2 px-3 py-2 text-[11px]">
            <span class="truncate font-semibold text-primary">{{ row.name }}</span>
            <span class="shrink-0 rounded px-1.5 py-0.5 font-bold" :class="actionClass(row.action)">{{ actionLabel(row.action) }}</span>
          </div>
        </div>
        <div v-if="previewData.errors?.length" class="space-y-1">
          <div v-for="error in previewData.errors.slice(0, 5)" :key="`${error.row}-${error.error}`" class="flex items-start gap-2 text-[11px] text-danger">
            <AlertTriangle :size="14" class="mt-0.5 shrink-0" />
            <span>{{ labels.row }} {{ error.row }}: {{ error.error }}</span>
          </div>
          <p v-if="previewData.error_count > 5" class="text-[11px] text-muted">+{{ previewData.error_count - 5 }} {{ labels.moreErrors }}</p>
        </div>
      </div>

      <div v-if="result" class="rounded-xl border border-success/25 bg-success/10 p-4 space-y-2">
        <p class="flex items-center gap-2 text-sm font-black text-success">
          <CheckCircle2 :size="18" /> {{ labels.done }}
        </p>
        <div class="grid grid-cols-4 gap-2 text-center text-[10px]">
          <div><div class="font-mono text-base font-black text-primary">{{ result.created_count }}</div>{{ labels.created }}</div>
          <div><div class="font-mono text-base font-black text-primary">{{ result.updated_count }}</div>{{ labels.updated }}</div>
          <div><div class="font-mono text-base font-black text-primary">{{ result.skipped_count }}</div>{{ labels.skipped }}</div>
          <div><div class="font-mono text-base font-black text-danger">{{ result.error_count }}</div>{{ labels.errors }}</div>
        </div>
        <p v-if="result.opening_count" class="text-[11px] font-semibold text-accent">
          {{ labels.openingDocs }}: {{ result.opening_count }}
        </p>
      </div>
    </div>

    <template #footer>
      <div class="flex items-center justify-end gap-3 border-t border-line px-6 py-4">
        <AppButton variant="ghost" size="md" @click="close">{{ labels.close }}</AppButton>
      </div>
    </template>
  </SideDrawer>
</template>

<script setup>
import { computed, ref, watch } from "vue";
import { AlertTriangle, CheckCircle2, Download, Eye, UploadCloud } from "lucide-vue-next";
import AppButton from "./ui/AppButton.vue";
import SideDrawer from "./SideDrawer.vue";
import { apiDownload } from "../utils/download";
import { apiFetch, formatApiError, readApiError } from "../utils/api";
import { localizeReactive } from "../composables/useI18n";
import { useNotifications } from "../composables/useNotifications";

const props = defineProps({
  visible: { type: Boolean, default: false },
  kind: { type: String, default: "clients" }, // clients | suppliers
});
const emit = defineEmits(["close", "imported"]);
const { showToast } = useNotifications();

const labels = localizeReactive({
  titleClients: "Importar Clientes",
  titleSuppliers: "Importar Proveedores",
  secureTitle: "Carga segura",
  subtitle: "Carga masiva de datos maestros y saldos iniciales.",
  template: "Descargar plantilla CSV",
  selectFile: "Seleccionar archivo",
  fileHint: "Archivo CSV o Excel (.xlsx). La primera fila debe contener los encabezados.",
  updateExisting: "Actualizar registros existentes",
  overwriteBalances: "Sobrescribir saldo inicial de registros existentes",
  balanceHint: "El saldo inicial se registra como documento de apertura y entra en la antigüedad. Solo se sobrescribe si marca la segunda casilla; clientes o proveedores con operaciones no se pueden resetear.",
  preview: "Vista previa",
  confirm: "Confirmar importación",
  previewTitle: "Vista previa de importación",
  totalRows: "Filas leídas",
  openingDocs: "Documentos iniciales",
  created: "Nuevas",
  updated: "Actualizadas",
  skipped: "Omitidas",
  errors: "Errores",
  close: "Cerrar",
  done: "Importación completada",
  row: "Fila",
  moreErrors: "errores adicionales",
  noFile: "Seleccione un archivo primero.",
  previewFirst: "Ejecute primero la vista previa.",
  importFailed: "Importación fallida",
});

const isClients = computed(() => props.kind === "clients");
const endpoint = computed(() => isClients.value ? "/api/import/clients" : "/api/import/suppliers");
const templateEndpoint = computed(() => isClients.value ? "/api/import/template/clients" : "/api/import/template/suppliers");

const fileInput = ref(null);
const selectedFile = ref(null);
const updateExisting = ref(false);
const overwriteBalances = ref(false);
const previewing = ref(false);
const importing = ref(false);
const previewData = ref(null);
const result = ref(null);

const summaryItems = computed(() => previewData.value ? [
  { key: "created", label: labels.created, value: previewData.value.created_count },
  { key: "updated", label: labels.updated, value: previewData.value.updated_count },
  { key: "skipped", label: labels.skipped, value: previewData.value.skipped_count },
  { key: "errors", label: labels.errors, value: previewData.value.error_count },
] : []);

watch(() => props.visible, (visible) => {
  if (visible) {
    selectedFile.value = null;
    previewData.value = null;
    result.value = null;
    updateExisting.value = false;
    overwriteBalances.value = false;
    if (fileInput.value) fileInput.value.value = "";
  }
});

const onFileChange = (event) => {
  selectedFile.value = event.target.files?.[0] || null;
  previewData.value = null;
  result.value = null;
};

const close = () => emit("close");

const downloadTemplate = () => {
  apiDownload(templateEndpoint.value, isClients.value ? "plantilla_clientes.csv" : "plantilla_proveedores.csv");
};

const request = async (dryRun) => {
  if (!selectedFile.value) {
    showToast(labels.noFile, "error");
    return null;
  }
  const params = new URLSearchParams({
    dry_run: dryRun ? "true" : "false",
    update_existing: String(updateExisting.value),
    overwrite_balances: String(overwriteBalances.value),
  });
  const fd = new FormData();
  fd.append("file", selectedFile.value);
  const res = await apiFetch(`${endpoint.value}?${params.toString()}`, { method: "POST", body: fd });
  if (!res.ok) {
    const err = await readApiError(res);
    showToast(`${labels.importFailed}: ${formatApiError(err, res.status)}`, "error");
    return null;
  }
  return res.json();
};

const preview = async () => {
  previewing.value = true;
  result.value = null;
  try {
    const data = await request(true);
    if (data) previewData.value = data;
  } finally {
    previewing.value = false;
  }
};

const confirmImport = async () => {
  if (!previewData.value) {
    showToast(labels.previewFirst, "error");
    return;
  }
  importing.value = true;
  try {
    const data = await request(false);
    if (!data) return;
    result.value = data;
    previewData.value = null;
    selectedFile.value = null;
    if (fileInput.value) fileInput.value.value = "";
    if ((data.created_count || 0) + (data.updated_count || 0) > 0) emit("imported");
  } finally {
    importing.value = false;
  }
};

const actionLabel = (action) => action === "create" ? labels.created : action === "update" ? labels.updated : labels.skipped;
const actionClass = (action) => action === "create" ? "bg-success/10 text-success" : action === "update" ? "bg-accent/10 text-accent" : "bg-surface-muted text-muted";
</script>
