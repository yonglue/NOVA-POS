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
        <MobileSectionTitle :title="labels.newCategoryTitle" />
        <div>
          <label for="mobile-category-new-name" class="block text-[10px] font-bold uppercase tracking-wider text-muted">{{ labels.nameLabel }}</label>
          <input
            id="mobile-category-new-name"
            v-model="newName"
            type="text"
            maxlength="100"
            autocomplete="off"
            :placeholder="labels.newPlaceholder"
            class="mt-1 h-11 w-full rounded-xl border bg-surface px-3 text-sm font-semibold text-primary outline-none focus:border-accent"
            :class="newNameError ? 'border-danger' : 'border-line'"
            data-testid="mobile-category-new-name"
            @keyup.enter="createCategory"
          />
          <p v-if="newNameError" class="mt-1 text-[11px] font-semibold text-danger">{{ newNameError }}</p>
        </div>

        <MobileButton
          block
          :disabled="creating || !isMobileOnline"
          data-testid="mobile-category-create"
          @click="createCategory"
        >
          <Loader2 v-if="creating" :size="16" class="animate-spin" />
          <Plus v-else :size="16" />
          {{ creating ? labels.saving : labels.add }}
        </MobileButton>
      </section>

      <div class="flex items-center justify-between gap-2 px-0.5">
        <MobileSectionTitle :title="labels.listTitle" />
        <span class="font-mono text-[11px] font-bold text-muted">{{ labels.total }}: {{ categories.length }}</span>
      </div>

      <div v-if="loading && categories.length === 0" class="flex flex-col items-center gap-2 py-10 text-muted">
        <Loader2 :size="20" class="animate-spin" />
        <span class="text-xs font-semibold">{{ labels.loading }}</span>
      </div>

      <div
        v-else-if="errorMessage && categories.length === 0"
        class="rounded-xl border border-danger/30 bg-danger/10 px-3 py-3 text-center"
      >
        <p class="text-xs font-semibold text-danger">{{ errorMessage }}</p>
        <MobileButton variant="secondary" size="sm" class="mt-2" @click="loadCategories()">
          <RotateCcw :size="14" />
          {{ labels.retry }}
        </MobileButton>
      </div>

      <MobileEmpty v-else-if="categories.length === 0" :text="labels.empty" />

      <template v-else>
        <article
          v-for="category in categories"
          :key="category.id"
          class="rounded-xl border border-line bg-surface p-3 shadow-sm"
          data-testid="mobile-category-row"
        >
          <div v-if="editingId === category.id" class="space-y-2.5">
            <div>
              <label :for="`mobile-category-edit-name-${category.id}`" class="block text-[10px] font-bold uppercase tracking-wider text-muted">{{ labels.nameLabel }}</label>
              <input
                :id="`mobile-category-edit-name-${category.id}`"
                v-model="editName"
                type="text"
                maxlength="100"
                autocomplete="off"
                class="mt-1 h-11 w-full rounded-xl border bg-surface px-3 text-sm font-semibold text-primary outline-none focus:border-accent"
                :class="editNameError ? 'border-danger' : 'border-line'"
                data-testid="mobile-category-edit-name"
                @keyup.enter="saveCategoryName(category)"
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
                data-testid="mobile-category-save"
                @click="saveCategoryName(category)"
              >
                <Check :size="15" />
                {{ labels.save }}
              </MobileButton>
            </div>
          </div>

          <template v-else>
            <div class="flex items-start justify-between gap-3">
              <div class="flex min-w-0 flex-1 flex-wrap items-center gap-1.5">
                <p class="min-w-0 break-words text-sm font-bold text-primary">{{ category.name }}</p>
                <MobileBadge v-if="category.name === DEFAULT_CATEGORY" tone="neutral" class="shrink-0">
                  {{ labels.defaultBadge }}
                </MobileBadge>
              </div>
            </div>

            <p class="mt-1 text-[11px] font-semibold text-muted">
              {{ productCountText(category) }}
            </p>

            <div
              v-if="canManage && category.name !== DEFAULT_CATEGORY"
              class="mt-2.5 grid grid-cols-2 gap-2 border-t border-line/60 pt-2.5"
            >
              <MobileButton
                variant="secondary"
                size="sm"
                block
                :disabled="saving || !isMobileOnline"
                data-testid="mobile-category-edit"
                @click="startEdit(category)"
              >
                <Pencil :size="14" />
                {{ labels.edit }}
              </MobileButton>
              <MobileButton
                variant="danger"
                size="sm"
                block
                :disabled="saving || !isMobileOnline"
                data-testid="mobile-category-delete"
                @click="askDelete(category)"
              >
                <Trash2 :size="14" />
                {{ labels.delete }}
              </MobileButton>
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
import { MOBILE_CATEGORIES_QUERY_KEY } from "./useMobileCatalogMeta";

const DEFAULT_CATEGORY = "General";

const props = defineProps({
  open: { type: Boolean, default: false },
});
const emit = defineEmits(["close"]);

const queryClient = useQueryClient();
const { showToast } = useNotifications();
const { hasPermission } = usePermissions();
const canManage = computed(() => hasPermission("parts:manage"));

const labels = localizeReactive({
  title: "Categorías",
  newCategoryTitle: "Nueva categoría",
  nameLabel: "Nombre de Categoría",
  newPlaceholder: "Nueva categoría...",
  defaultBadge: "Default",
  listTitle: "Categorías registradas",
  total: "Total",
  add: "Agregar",
  saving: "Guardando...",
  save: "Guardar",
  cancel: "Cancelar",
  edit: "Editar",
  delete: "Eliminar",
  deleteTitle: "Eliminar categoría",
  retry: "Reintentar",
  loading: "Cargando...",
  empty: "No hay categorías registradas",
  offlineNote: "Sin conexión: las categorías son de solo lectura.",
  loadError: "No se pudieron cargar los datos.",
  required: "Obligatorio",
  discardTitle: "Cambios sin guardar",
  discardMessage: "Hay cambios sin guardar. ¿Descartar?",
  discardConfirm: "Descartar",
});

const categories = ref([]);
const loading = ref(false);
const errorMessage = ref("");
const newName = ref("");
const newNameError = ref("");
const creating = ref(false);
const editingId = ref(null);
const editName = ref("");
const editNameError = ref("");
const saving = ref(false);
const deleteTarget = ref(null);
const confirmDiscard = ref(false);

const hasUnsavedChanges = computed(() => {
  if (newName.value.trim() !== "") return true;
  if (editingId.value === null) return false;
  const current = categories.value.find((row) => row.id === editingId.value);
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
  newNameError.value = "";
  emit("close");
}

const deleteMessage = computed(() =>
  localizeTemplate('¿Eliminar la categoría "{name}"? Esta acción no se puede deshacer.', {
    name: deleteTarget.value?.name || "",
  }),
);

function productCountText(category) {
  return localizeTemplate("{count} productos registrados", {
    count: Number(category?.product_count || 0),
  });
}

watch(newName, () => {
  if (newNameError.value) newNameError.value = "";
});
watch(editName, () => {
  if (editNameError.value) editNameError.value = "";
});

async function loadCategories(showLoading = true) {
  if (showLoading) loading.value = true;
  errorMessage.value = "";
  try {
    const res = await fetchMobileCached("/api/categories", { timeoutMs: 8000 });
    if (!res.ok) {
      throw new Error(res.response ? await readApiError(res.response) : "");
    }
    categories.value = Array.isArray(res.data) ? res.data : [];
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

function startEdit(category) {
  if (category.name === DEFAULT_CATEGORY) return;
  editingId.value = category.id;
  editName.value = category.name || "";
  editNameError.value = "";
}

async function createCategory() {
  if (creating.value) return;
  const name = newName.value.trim();
  if (!name) {
    newNameError.value = localize("Obligatorio");
    return;
  }
  if (!isMobileOnline.value) return;
  creating.value = true;
  try {
    const res = await apiFetch("/api/categories", {
      method: "POST",
      body: JSON.stringify({ name }),
      silent: true,
    });
    if (!res.ok) {
      const message = await readApiError(res);
      newNameError.value = message;
      showToast(message, "error");
      return;
    }
    const created = await res.json().catch(() => ({}));
    if (created?.id) {
      categories.value = [...categories.value, { ...created, product_count: created.product_count ?? 0 }];
    }
    newName.value = "";
    showToast(localize("Categoría creada"), "success");
    queryClient.invalidateQueries({ queryKey: MOBILE_CATEGORIES_QUERY_KEY });
    loadCategories(false);
  } catch {
    showToast(localize("Error de red"), "error");
  } finally {
    creating.value = false;
  }
}

async function saveCategoryName(category) {
  if (saving.value) return;
  if (category.name === DEFAULT_CATEGORY) return;
  const name = editName.value.trim();
  if (!name) {
    editNameError.value = localize("Obligatorio");
    return;
  }
  if (!isMobileOnline.value) return;
  saving.value = true;
  try {
    const res = await apiFetch(`/api/categories/${category.id}`, {
      method: "PUT",
      body: JSON.stringify({ name }),
      silent: true,
    });
    if (!res.ok) {
      const message = await readApiError(res);
      editNameError.value = message;
      showToast(message, "error");
      return;
    }
    const updated = await res.json().catch(() => ({}));
    const idx = categories.value.findIndex((row) => row.id === category.id);
    if (idx !== -1) {
      categories.value[idx] = {
        ...categories.value[idx],
        ...(updated?.id ? updated : {}),
        name,
        product_count: categories.value[idx].product_count ?? 0,
      };
    }
    cancelEdit();
    showToast(localize("Categoría actualizada"), "success");
    queryClient.invalidateQueries({ queryKey: MOBILE_CATEGORIES_QUERY_KEY });
    loadCategories(false);
  } catch {
    showToast(localize("Error de red"), "error");
  } finally {
    saving.value = false;
  }
}

function askDelete(category) {
  if (category.name === DEFAULT_CATEGORY) return;
  if (!isMobileOnline.value) return;
  deleteTarget.value = category;
}

async function confirmDelete() {
  const category = deleteTarget.value;
  deleteTarget.value = null;
  if (!category || category.name === DEFAULT_CATEGORY || saving.value || !isMobileOnline.value) return;
  saving.value = true;
  try {
    const res = await apiFetch(`/api/categories/${category.id}`, { method: "DELETE", silent: true });
    if (!res.ok) {
      showToast(await readApiError(res), "error");
      return;
    }
    categories.value = categories.value.filter((row) => row.id !== category.id);
    if (editingId.value === category.id) cancelEdit();
    showToast(localize("Categoría eliminada"), "success");
    queryClient.invalidateQueries({ queryKey: MOBILE_CATEGORIES_QUERY_KEY });
    loadCategories(false);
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
    newNameError.value = "";
    loadCategories();
  },
  { immediate: true },
);

onDeactivated(() => {
  confirmDiscard.value = false;
  if (!saving.value && !creating.value) emit("close");
});
</script>