<!-- src/components/LicenseActivationModal.vue -->
<template>
  <BaseModal
    :visible="visible"
    :title="$tv('Activar Licencia')"
    size="md"
    body-class="p-6 space-y-5"
    @update:visible="visible = $event"
  >
    <template #header>
      <div>
        <h3 class="text-lg font-bold text-primary">{{ $tv("Activar Licencia") }}</h3>
        <p class="text-xs text-muted mt-0.5">
          {{ $tv("Pega o carga el archivo de licencia emitido para esta máquina.") }}
        </p>
      </div>
    </template>

    <div class="rounded-xl border border-line bg-surface-raised/60 p-4">
      <div class="flex items-center justify-between gap-3 mb-2">
        <label class="text-[11px] font-bold uppercase tracking-wider text-muted">
          {{ $tv("Código de máquina") }}
        </label>
        <button
          type="button"
          class="inline-flex items-center gap-1 text-[11px] font-bold text-accent hover:text-accent-hover disabled:opacity-50"
          :disabled="!machineId"
          @click="copyMachineId"
        >
          <Copy :size="13" />
          {{ $tv("Copiar") }}
        </button>
      </div>
      <div class="flex items-center gap-2 rounded-lg border border-line bg-surface px-3 py-2">
        <Monitor :size="16" class="shrink-0 text-accent" />
        <code class="min-w-0 flex-1 truncate font-mono text-sm font-bold text-primary">
          {{ machineId || $tv("Consultando...") }}
        </code>
      </div>
      <p v-if="machineSources.length" class="mt-2 text-[10px] text-muted">
        {{ $tv("Fuentes") }}: {{ machineSources.join(", ") }}
      </p>
      <p class="mt-2 text-[11px] leading-relaxed text-muted">
        {{ $tv("Envía este código al proveedor para recibir el archivo de licencia.") }}
      </p>
    </div>

    <div>
      <div class="mb-2 flex items-center justify-between gap-3">
        <label class="text-[11px] font-bold uppercase tracking-wider text-muted">
          {{ $tv("Contenido de la licencia") }}
        </label>
        <button
          type="button"
          class="inline-flex items-center gap-1 rounded-lg border border-line bg-surface px-2.5 py-1.5 text-[11px] font-bold text-secondary hover:border-accent hover:text-accent active:scale-95"
          @click="fileInput?.click()"
        >
          <Upload :size="13" />
          {{ $tv("Cargar archivo") }}
        </button>
        <input
          ref="fileInput"
          type="file"
          accept=".json,application/json"
          class="hidden"
          @change="loadFile"
        />
      </div>
      <textarea
        v-model="documentText"
        rows="7"
        spellcheck="false"
        :placeholder="$tv('Pega aquí el JSON de licencia...')"
        class="w-full resize-y rounded-xl border border-line bg-surface px-4 py-3 font-mono text-xs text-primary outline-none focus:border-accent"
      />
      <p v-if="fileName" class="mt-1.5 text-[10px] text-muted">
        {{ $tv("Archivo cargado") }}: {{ fileName }}
      </p>
    </div>

    <div v-if="errorMessage" class="flex items-start gap-2 rounded-xl border border-danger/30 bg-danger/10 px-3 py-2.5 text-xs text-danger">
      <AlertCircle :size="15" class="mt-0.5 shrink-0" />
      <span>{{ errorMessage }}</span>
    </div>

    <template #footer>
      <div class="flex items-center justify-end gap-3">
        <AppButton type="button" variant="secondary" size="md" @click="visible = false">
          {{ $tv("Cancelar") }}
        </AppButton>
        <AppButton
          type="button"
          variant="primary"
          size="md"
          :loading="isSubmitting"
          :disabled="!documentText.trim()"
          @click="submit"
        >
          {{ $tv("Activar") }}
        </AppButton>
      </div>
    </template>
  </BaseModal>
</template>

<script setup>
import { computed, ref, watch } from "vue";
import { AlertCircle, Copy, Monitor, Upload } from "lucide-vue-next";
import BaseModal from "./ui/BaseModal.vue";
import AppButton from "./ui/AppButton.vue";
import { useLicense } from "../composables/useLicense";
import { localize } from "../composables/useI18n";
import { useNotifications } from "../composables/useNotifications";

const props = defineProps({ modelValue: Boolean });
const emit = defineEmits(["update:modelValue"]);

const { machineId, machineSources, fetchMachineId, activate } = useLicense();
const { showToast } = useNotifications();

const visible = computed({
  get: () => props.modelValue,
  set: (value) => emit("update:modelValue", value),
});

const documentText = ref("");
const fileName = ref("");
const errorMessage = ref("");
const isSubmitting = ref(false);
const fileInput = ref(null);

watch(
  () => props.modelValue,
  (open) => {
    if (open) {
      errorMessage.value = "";
      fetchMachineId();
    }
  },
  { immediate: true },
);

const loadFile = async (event) => {
  const file = event.target.files?.[0];
  if (!file) return;
  errorMessage.value = "";
  fileName.value = file.name;
  try {
    documentText.value = await file.text();
  } catch {
    errorMessage.value = localize("No se pudo leer el archivo.");
  } finally {
    event.target.value = "";
  }
};

const copyMachineId = async () => {
  if (!machineId.value) return;
  try {
    await navigator.clipboard.writeText(machineId.value);
    showToast(localize("Copiado"), "success");
  } catch {
    showToast(localize("No se pudo copiar. Selecciona el código manualmente."), "error");
  }
};

const submit = async () => {
  if (isSubmitting.value) return;
  errorMessage.value = "";

  let document;
  try {
    document = JSON.parse(documentText.value);
  } catch {
    errorMessage.value = localize("El archivo no contiene un JSON válido.");
    return;
  }

  if (!document?.payload || !document?.signature) {
    errorMessage.value = localize("El archivo no contiene una licencia válida.");
    return;
  }

  isSubmitting.value = true;
  try {
    await activate(document);
    showToast(localize("Licencia activada correctamente."), "success");
    visible.value = false;
    documentText.value = "";
    fileName.value = "";
    setTimeout(() => window.location.reload(), 900);
  } catch (error) {
    errorMessage.value = error?.message || localize("No se pudo activar la licencia.");
  } finally {
    isSubmitting.value = false;
  }
};
</script>
