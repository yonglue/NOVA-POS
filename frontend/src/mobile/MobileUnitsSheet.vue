<template>
  <MobileDetailSheet
    :open="open"
    :title="labels.title"
    body-class="p-4"
    :before-close="requestClose"
    @close="$emit('close')"
  >
    <div class="space-y-3">
      <p
        v-if="!isMobileOnline"
        class="flex items-start gap-2 rounded-xl border border-warning/30 bg-warning/10 px-3 py-2.5 text-[11px] font-semibold leading-relaxed text-warning-dark"
      >
        <WifiOff :size="15" class="mt-0.5 shrink-0" />
        <span>{{ labels.offlineNote }}</span>
      </p>

      <section
        v-if="canManage"
        class="space-y-3 rounded-2xl border border-line bg-surface p-3 shadow-sm"
      >
        <MobileSectionTitle :title="labels.newUnitTitle" />
        <div>
          <label for="mobile-unit-new-name" class="block text-[10px] font-bold uppercase tracking-wider text-muted">{{ labels.nameLabel }}</label>
          <input
            id="mobile-unit-new-name"
            v-model="newName"
            type="text"
            maxlength="60"
            autocomplete="off"
            :placeholder="labels.newPlaceholder"
            class="mt-1 h-11 w-full rounded-xl border bg-surface px-3 text-sm font-semibold text-primary outline-none focus:border-accent"
            :class="newNameError ? 'border-danger' : 'border-line'"
            data-testid="mobile-unit-new-name"
            @keyup.enter="createUnit"
          />
          <p v-if="newNameError" class="mt-1 text-[11px] font-semibold text-danger">{{ newNameError }}</p>
        </div>

        <button
          type="button"
          role="switch"
          :aria-checked="newAllowsDecimal"
          :aria-label="labels.allowsDecimal"
          class="flex w-full items-center justify-between gap-3 rounded-xl border border-line bg-surface-raised px-3 py-2.5 text-left"
          data-testid="mobile-unit-new-decimal"
          @click="newAllowsDecimal = !newAllowsDecimal"
        >
          <span class="min-w-0">
            <span class="block text-sm font-semibold text-primary">{{ labels.allowsDecimal }}</span>
            <span class="mt-0.5 block text-[10px] leading-relaxed text-muted">{{ labels.allowsDecimalHint }}</span>
          </span>
          <span
            class="relative inline-flex h-6 w-11 shrink-0 items-center rounded-full transition-colors"
            :class="newAllowsDecimal ? 'bg-accent' : 'bg-surface-muted'"
          >
            <span data-ui-allow-bg-white class="inline-block h-5 w-5 rounded-full bg-white shadow-sm ring-1 ring-black/5 transition-transform"
              :class="newAllowsDecimal ? 'translate-x-[22px]' : 'translate-x-[2px]'"
            ></span>
          </span>
        </button>

        <MobileButton
          block
          :disabled="creating || !isMobileOnline"
          data-testid="mobile-unit-create"
          @click="createUnit"
        >
          <Loader2 v-if="creating" :size="16" class="animate-spin" />
          <Plus v-else :size="16" />
          {{ creating ? labels.saving : labels.add }}
        </MobileButton>
      </section>

      <div class="flex items-center justify-between gap-2 px-0.5">
        <MobileSectionTitle :title="labels.listTitle" />
        <span class="font-mono text-[11px] font-bold text-muted">{{ labels.total }}: {{ units.length }}</span>
      </div>

      <div v-if="loading && units.length === 0" class="flex flex-col items-center gap-2 py-10 text-muted">
        <Loader2 :size="20" class="animate-spin" />
        <span class="text-xs font-semibold">{{ labels.loading }}</span>
      </div>

      <div
        v-else-if="errorMessage && units.length === 0"
        class="rounded-xl border border-danger/30 bg-danger/10 px-3 py-3 text-center"
      >
        <p class="text-xs font-semibold text-danger">{{ errorMessage }}</p>
        <MobileButton variant="secondary" size="sm" class="mt-2" @click="loadUnits()">
          <RotateCcw :size="14" />
          {{ labels.retry }}
        </MobileButton>
      </div>

      <MobileEmpty v-else-if="units.length === 0" :text="labels.empty" />

      <template v-else>
        <article
          v-for="unit in units"
          :key="unit.id"
          class="rounded-xl border border-line bg-surface p-3 shadow-sm"
          data-testid="mobile-unit-row"
        >
          <div v-if="editingId === unit.id" class="space-y-2.5">
            <div>
              <label :for="`mobile-unit-edit-name-${unit.id}`" class="block text-[10px] font-bold uppercase tracking-wider text-muted">{{ labels.nameLabel }}</label>
              <input
                :id="`mobile-unit-edit-name-${unit.id}`"
                v-model="editName"
                type="text"
                maxlength="60"
                autocomplete="off"
                class="mt-1 h-11 w-full rounded-xl border bg-surface px-3 text-sm font-semibold text-primary outline-none focus:border-accent"
                :class="editNameError ? 'border-danger' : 'border-line'"
                data-testid="mobile-unit-edit-name"
                @keyup.enter="saveUnitName(unit)"
              />
              <p v-if="editNameError" class="mt-1 text-[11px] font-semibold text-danger">{{ editNameError }}</p>
            </div>
            <div class="grid grid-cols-2 gap-2">
              <MobileButton variant="secondary" size="sm" block :disabled="saving" @click="cancelEdit">
                {{ labels.cancel }}
              </MobileButton>
              <MobileButton
                size="sm"
                block
                :disabled="saving || !isMobileOnline"
                data-testid="mobile-unit-save"
                @click="saveUnitName(unit)"
              >
                <Check :size="15" />
                {{ labels.save }}
              </MobileButton>
            </div>
          </div>

          <template v-else>
            <div class="flex items-start justify-between gap-3">
              <p class="min-w-0 flex-1 break-words text-sm font-bold text-primary">{{ unit.name }}</p>
              <MobileBadge :tone="unit.allows_decimal ? 'accent' : 'neutral'" class="shrink-0">
                {{ unit.allows_decimal ? labels.decimalBadge : labels.integerBadge }}
              </MobileBadge>
            </div>

            <div v-if="canManage" class="mt-2.5 space-y-2 border-t border-line/60 pt-2.5">
              <button
                type="button"
                role="switch"
                :aria-checked="Boolean(unit.allows_decimal)"
                :aria-label="labels.allowsDecimal"
                :disabled="busyUnitId === unit.id || saving || !isMobileOnline"
                class="flex w-full items-center justify-between gap-3 rounded-lg bg-surface-raised px-2.5 py-2 text-left disabled:opacity-50"
                data-testid="mobile-unit-decimal"
                @click="toggleDecimal(unit)"
              >
                <span class="text-[11px] font-semibold text-secondary">{{ labels.allowsDecimal }}</span>
                <span
                  class="relative inline-flex h-6 w-11 shrink-0 items-center rounded-full transition-colors"
                  :class="unit.allows_decimal ? 'bg-accent' : 'bg-surface-muted'"
                >
                  <span data-ui-allow-bg-white class="inline-block h-5 w-5 rounded-full bg-white shadow-sm ring-1 ring-black/5 transition-transform"
                    :class="unit.allows_decimal ? 'translate-x-[22px]' : 'translate-x-[2px]'"
                  ></span>
                </span>
              </button>

              <div class="grid grid-cols-2 gap-2">
                <MobileButton
                  variant="secondary"
                  size="sm"
                  block
                  :disabled="saving || !isMobileOnline"
                  data-testid="mobile-unit-edit"
                  @click="startEdit(unit)"
                >
                  <Pencil :size="14" />
                  {{ labels.edit }}
                </MobileButton>
                <MobileButton
                  variant="danger"
                  size="sm"
                  block
                  :disabled="saving || !isMobileOnline"
                  data-testid="mobile-unit-delete"
                  @click="askDelete(unit)"
                >
                  <Trash2 :size="14" />
                  {{ labels.delete }}
                </MobileButton>
              </div>
            </div>
          </template>
        </article>
      </template>
    </div>

    <MobileConfirmDialog
      :visible="!!deleteTarget"
      :title="labels.deleteTitle"
      :message="deleteMessage"
      :cancel-text="labels.cancel"
      :confirm-text="labels.delete"
      danger
      @cancel="deleteTarget = null"
      @confirm="confirmDelete"
    />

    <MobileConfirmDialog
      :visible="confirmDiscard"
      :title="labels.discardTitle"
      :message="labels.discardMessage"
      :cancel-text="labels.cancel"
      :confirm-text="labels.discardConfirm"
      danger
      @cancel="confirmDiscard = false"
      @confirm="confirmDiscardClose"
    />
  </MobileDetailSheet>
</template>

<script setup>
import { computed, onDeactivated, ref, watch } from "vue";
import { useQueryClient } from "@tanstack/vue-query";
import { Check, Loader2, Pencil, Plus, RotateCcw, Trash2, WifiOff } from "lucide-vue-next";
import MobileDetailSheet from "./ui/MobileDetailSheet.vue";
import MobileSectionTitle from "./ui/MobileSectionTitle.vue";
import MobileButton from "./ui/MobileButton.vue";
import MobileBadge from "./ui/MobileBadge.vue";
import MobileEmpty from "./ui/MobileEmpty.vue";
import MobileConfirmDialog from "./ui/MobileConfirmDialog.vue";
import { localize, localizeReactive, localizeTemplate } from "../composables/useI18n";
import { useNotifications } from "../composables/useNotifications";
import { usePermissions } from "../composables/usePermissions";
import { apiFetch, readApiError } from "../utils/api";
import { fetchMobileCached, isMobileOnline } from "./offline";
import { MOBILE_UNITS_QUERY_KEY } from "./useMobileCatalogMeta";

const props = defineProps({
  open: { type: Boolean, default: false },
});
const emit = defineEmits(["close"]);

const queryClient = useQueryClient();
const { showToast } = useNotifications();
const { hasPermission } = usePermissions();
const canManage = computed(() => hasPermission("parts:manage"));

const labels = localizeReactive({
  title: "Unidades",
  newUnitTitle: "Nueva unidad",
  nameLabel: "Nombre de Unidad",
  newPlaceholder: "Nueva unidad...",
  allowsDecimal: "Permite decimales",
  allowsDecimalHint: "Permite stock con decimales (ej. litros, kilos).",
  decimalBadge: "Decimales",
  integerBadge: "Solo enteros",
  listTitle: "Unidades registradas",
  total: "Total",
  add: "Agregar",
  saving: "Guardando...",
  save: "Guardar",
  cancel: "Cancelar",
  edit: "Editar",
  delete: "Eliminar",
  deleteTitle: "Eliminar unidad",
  retry: "Reintentar",
  loading: "Cargando...",
  empty: "No hay unidades registradas",
  offlineNote: "Sin conexión: las unidades son de solo lectura.",
  loadError: "No se pudieron cargar los datos.",
  required: "Obligatorio",
  discardTitle: "Cambios sin guardar",
  discardMessage: "Hay cambios sin guardar. ¿Descartar?",
  discardConfirm: "Descartar",
});

const units = ref([]);
const loading = ref(false);
const errorMessage = ref("");
const newName = ref("");
const newAllowsDecimal = ref(false);
const newNameError = ref("");
const creating = ref(false);
const editingId = ref(null);
const editName = ref("");
const editNameError = ref("");
const saving = ref(false);
const busyUnitId = ref(null);
const deleteTarget = ref(null);
const confirmDiscard = ref(false);

const hasUnsavedChanges = computed(() => {
  if (newName.value.trim() !== "") return true;
  if (editingId.value === null) return false;
  const current = units.value.find((row) => row.id === editingId.value);
  return Boolean(current) && editName.value.trim() !== String(current.name || "").trim();
});

function requestClose() {
  if (saving.value || creating.value) return false;
  if (hasUnsavedChanges.value) {
    confirmDiscard.value = true;
    return false;
  }
  return true;
}

function confirmDiscardClose() {
  confirmDiscard.value = false;
  cancelEdit();
  newName.value = "";
  newAllowsDecimal.value = false;
  newNameError.value = "";
  emit("close");
}

const deleteMessage = computed(() =>
  localizeTemplate('¿Eliminar la unidad "{name}"? Esta acción no se puede deshacer.', {
    name: deleteTarget.value?.name || "",
  }),
);

watch(newName, () => {
  if (newNameError.value) newNameError.value = "";
});
watch(editName, () => {
  if (editNameError.value) editNameError.value = "";
});

async function loadUnits(showLoading = true) {
  if (showLoading) loading.value = true;
  errorMessage.value = "";
  try {
    const res = await fetchMobileCached("/api/units", { timeoutMs: 8000 });
    if (!res.ok) {
      throw new Error(res.response ? await readApiError(res.response) : "");
    }
    units.value = Array.isArray(res.data) ? res.data : [];
  } catch (error) {
    errorMessage.value = typeof error?.message === "string" && error.message
      ? error.message
      : localize("No se pudieron cargar los datos.");
  } finally {
    loading.value = false;
  }
}

function cancelEdit() {
  editingId.value = null;
  editName.value = "";
  editNameError.value = "";
}

function startEdit(unit) {
  editingId.value = unit.id;
  editName.value = unit.name || "";
  editNameError.value = "";
}

async function createUnit() {
  if (creating.value) return;
  const name = newName.value.trim();
  if (!name) {
    newNameError.value = localize("Obligatorio");
    return;
  }
  if (!isMobileOnline.value) return;
  creating.value = true;
  try {
    const res = await apiFetch("/api/units", {
      method: "POST",
      body: JSON.stringify({ name, allows_decimal: newAllowsDecimal.value }),
      silent: true,
    });
    if (!res.ok) {
      const message = await readApiError(res);
      newNameError.value = message;
      showToast(message, "error");
      return;
    }
    const created = await res.json().catch(() => ({}));
    if (created?.id) units.value = [...units.value, created];
    newName.value = "";
    newAllowsDecimal.value = false;
    showToast(localize("Unidad creada"), "success");
    queryClient.invalidateQueries({ queryKey: MOBILE_UNITS_QUERY_KEY });
    loadUnits(false);
  } catch {
    showToast(localize("Error de red"), "error");
  } finally {
    creating.value = false;
  }
}

async function saveUnitName(unit) {
  if (saving.value) return;
  const name = editName.value.trim();
  if (!name) {
    editNameError.value = localize("Obligatorio");
    return;
  }
  if (!isMobileOnline.value) return;
  saving.value = true;
  try {
    const res = await apiFetch(`/api/units/${unit.id}`, {
      method: "PUT",
      body: JSON.stringify({ name, allows_decimal: unit.allows_decimal }),
      silent: true,
    });
    if (!res.ok) {
      const message = await readApiError(res);
      editNameError.value = message;
      showToast(message, "error");
      return;
    }
    const updated = await res.json().catch(() => ({}));
    const idx = units.value.findIndex((row) => row.id === unit.id);
    if (idx !== -1) {
      units.value[idx] = updated?.id ? updated : { ...unit, name };
    }
    cancelEdit();
    showToast(localize("Unidad actualizada"), "success");
    queryClient.invalidateQueries({ queryKey: MOBILE_UNITS_QUERY_KEY });
    loadUnits(false);
  } catch {
    showToast(localize("Error de red"), "error");
  } finally {
    saving.value = false;
  }
}

async function toggleDecimal(unit) {
  if (busyUnitId.value || saving.value || !isMobileOnline.value) return;
  const target = !unit.allows_decimal;
  busyUnitId.value = unit.id;
  try {
    const res = await apiFetch(`/api/units/${unit.id}`, {
      method: "PUT",
      body: JSON.stringify({ name: unit.name, allows_decimal: target }),
      silent: true,
    });
    if (!res.ok) {
      showToast(await readApiError(res), "error");
      return;
    }
    const updated = await res.json().catch(() => ({}));
    const idx = units.value.findIndex((row) => row.id === unit.id);
    if (idx !== -1) {
      units.value[idx] = updated?.id ? updated : { ...unit, allows_decimal: target };
    }
    showToast(localize("Unidad actualizada"), "success");
    queryClient.invalidateQueries({ queryKey: MOBILE_UNITS_QUERY_KEY });
  } catch {
    showToast(localize("Error de red"), "error");
  } finally {
    busyUnitId.value = null;
  }
}

function askDelete(unit) {
  if (!isMobileOnline.value) return;
  deleteTarget.value = unit;
}

async function confirmDelete() {
  const unit = deleteTarget.value;
  deleteTarget.value = null;
  if (!unit || saving.value || !isMobileOnline.value) return;
  saving.value = true;
  try {
    const res = await apiFetch(`/api/units/${unit.id}`, { method: "DELETE", silent: true });
    if (!res.ok) {
      showToast(await readApiError(res), "error");
      return;
    }
    units.value = units.value.filter((row) => row.id !== unit.id);
    if (editingId.value === unit.id) cancelEdit();
    showToast(localize("Unidad eliminada"), "success");
    queryClient.invalidateQueries({ queryKey: MOBILE_UNITS_QUERY_KEY });
    loadUnits(false);
  } catch {
    showToast(localize("Error de red"), "error");
  } finally {
    saving.value = false;
  }
}

watch(
  () => props.open,
  (open) => {
    if (!open) {
      cancelEdit();
      deleteTarget.value = null;
      confirmDiscard.value = false;
      newNameError.value = "";
      return;
    }
    newName.value = "";
    newAllowsDecimal.value = false;
    newNameError.value = "";
    loadUnits();
  },
  { immediate: true },
);

onDeactivated(() => {
  confirmDiscard.value = false;
  if (!saving.value && !creating.value) emit("close");
});
</script>