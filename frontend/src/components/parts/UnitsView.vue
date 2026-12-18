<template>
  <div class="w-full min-w-0" :class="embedded ? '' : 'space-y-5'">
    <div
      class="flex flex-wrap items-center"
      :class="embedded ? 'border-b border-line px-4 py-3' : 'bg-surface p-4 rounded-xl border border-line shadow-xs'"
    >
      
      
      <div class="flex flex-wrap gap-2 items-center">
        <div class="w-72 shrink-0">
          <BaseInput v-model="newUnitName" :placeholder="$tv('Nueva unidad...')" @keyup.enter="handleCreate" />
        </div>
        <label class="inline-flex h-[34px] items-center gap-2 rounded-lg border border-line bg-surface-raised px-3 text-xs font-semibold text-secondary">
          <input v-model="newUnitAllowsDecimal" type="checkbox" class="h-4 w-4 rounded border-line accent-accent" />
          {{ $tv('Permite decimales') }}
        </label>
        <AppButton variant="primary" write-action :loading="isProcessing" @click="handleCreate">{{ $tv('Agregar') }}</AppButton>
      </div>
    </div>

    <div :class="embedded ? '' : 'bg-surface rounded-xl border border-line shadow-xs overflow-hidden'">
      <BaseTable
        :columns="unitColumns"
        :data="units"
        embedded
        min-width="min-w-[520px]"
        :empty-text="$tv('No hay unidades registradas')"
        :empty-icon="Ruler"
      >
        <template #cell-name="{ row: unit }">
          <template v-if="editingId === unit.id">
            <BaseInput
              v-model="editUnitName"
              class="w-full max-w-xs"
              @keyup.enter="handleUpdate(unit.id)"
            />
</template>
          <span v-else class="font-bold text-primary">{{ unit.name }}</span>
        </template>

        <template #cell-allows_decimal="{ row: unit }">
          <label class="inline-flex items-center gap-2 text-xs font-semibold text-secondary">
            <input
              type="checkbox"
              class="h-4 w-4 rounded border-line accent-accent"
              :checked="Boolean(unit.allows_decimal)"
              :disabled="isProcessing"
              :data-testid="'unit-decimal-' + unit.id"
              @change="toggleDecimal(unit, $event.target.checked)"
            />
            <span :class="unit.allows_decimal ? 'text-accent' : 'text-muted'">
              {{ unit.allows_decimal ? $tv('Permite decimales') : $tv('Solo enteros') }}
            </span>
          </label>
        </template>

        <template #cell-actions="{ row: unit }">
          <div class="flex justify-end gap-1.5">
            <template v-if="editingId === unit.id">
              <AppButton size="xs" variant="success" write-action @click.stop="handleUpdate(unit.id)">
                {{ $tv('Guardar') }}
              </AppButton>
              <AppButton size="xs" variant="ghost" @click.stop="editingId = null">
                {{ $tv('Cancelar') }}
              </AppButton>
            </template>
            <template v-else>
              <AppButton
                size="xs"
                variant="ghost"
                :icon="Edit3"
                icon-only
                :tooltip="$tv('Editar')"
                @click.stop="startEdit(unit)"
              />
              <AppButton
                size="xs"
                variant="danger-soft"
                :icon="Trash2"
                icon-only
                write-action
                :tooltip="$tv('Eliminar')"
                @click.stop="handleDelete(unit)"
              />
            </template>
          </div>
        </template>
      </BaseTable>
    </div>
  </div>


    <ConfirmDialog
      write-action
      :visible="confirmState.visible"
      :title="confirmState.title"
      :message="confirmState.message"
      :cancel-text="$tv('Cancelar')"
      :confirm-text="$tv('Eliminar')"
      @cancel="confirmState.visible = false"
      @confirm="runConfirm"
    />
</template>

<script setup>

defineProps({ embedded: { type: Boolean, default: false } });
import { computed, ref, onMounted } from "vue";
import { localize, localizeTemplate } from "../../composables/useI18n";

import { Edit3, Trash2, Ruler } from "lucide-vue-next";
import ConfirmDialog from "../ConfirmDialog.vue"
import BaseInput from "../ui/BaseInput.vue";
import BaseTable from "../ui/BaseTable.vue";
import AppButton from "../ui/AppButton.vue";
import { apiFetch, readApiError } from "../../utils/api";
import { useNotifications } from "../../composables/useNotifications";

const { showToast } = useNotifications();

const units = ref([]);
const newUnitName = ref("");
const newUnitAllowsDecimal = ref(false);
const editingId = ref(null);
const editUnitName = ref("");
const isProcessing = ref(false);
const confirmState = ref({ visible: false, title: "", message: "", onConfirm: null });
const askConfirm = (title, message, onConfirm) => {
  confirmState.value = { visible: true, title, message, onConfirm };
};
const runConfirm = async () => {
  const action = confirmState.value.onConfirm;
  confirmState.value.visible = false;
  if (action) await action();
};

const unitColumns = computed(() => [
  { key: "name", label: localizeTemplate("Nombre de Unidad") },
  { key: "allows_decimal", label: localizeTemplate("Decimales"), align: "center" },
  { stickyRight: true, key: "actions", label: localizeTemplate("Acciones"), align: "right" },
]);

const fetchUnits = async () => {
  try {
    const res = await apiFetch("/api/units");
    if (res.ok) {
      units.value = await res.json();
    }
  } catch (e) {
    console.error(e);
  }
};

const handleCreate = async () => {
  if (!newUnitName.value.trim()) return;
  isProcessing.value = true;
  try {
    const res = await apiFetch("/api/units", {
      method: "POST",
      body: JSON.stringify({
        name: newUnitName.value.trim(),
        allows_decimal: newUnitAllowsDecimal.value,
      })
    });
    if (res.ok) {
      showToast(localize("Unidad creada"), "success");
      newUnitName.value = "";
      newUnitAllowsDecimal.value = false;
      fetchUnits();
    } else {
      showToast(await readApiError(res), "error");
    }
  } catch (e) {
    showToast(localize("Error de red"), "error");
  } finally {
    isProcessing.value = false;
  }
};

const startEdit = (unit) => {
  editingId.value = unit.id;
  editUnitName.value = unit.name;
};

const handleUpdate = async (id) => {
  if (!editUnitName.value.trim()) return;
  isProcessing.value = true;
  try {
    const res = await apiFetch(`/api/units/${id}`, {
      method: "PUT",
      body: JSON.stringify({
        name: editUnitName.value.trim(),
        allows_decimal: units.value.find((unit) => unit.id === id)?.allows_decimal,
      })
    });
    if (res.ok) {
      showToast(localize("Unidad actualizada"), "success");
      editingId.value = null;
      fetchUnits();
    } else {
      showToast(await readApiError(res), "error");
    }
  } catch (e) {
    showToast(localize("Error de red"), "error");
  } finally {
    isProcessing.value = false;
  }
};

const toggleDecimal = async (unit, value) => {
  if (isProcessing.value) return;
  isProcessing.value = true;
  try {
    const res = await apiFetch(`/api/units/${unit.id}`, {
      method: "PUT",
      body: JSON.stringify({ name: unit.name, allows_decimal: value }),
    });
    if (res.ok) {
      const updated = await res.json();
      const index = units.value.findIndex((row) => row.id === unit.id);
      if (index !== -1) units.value[index] = updated;
      showToast(localize("Unidad actualizada"), "success");
    } else {
      showToast(await readApiError(res), "error");
      fetchUnits();
    }
  } catch (e) {
    showToast(localize("Error de red"), "error");
    fetchUnits();
  } finally {
    isProcessing.value = false;
  }
};

const handleDelete = (unit) => {
  askConfirm(
    localize("Eliminar unidad"),
    localizeTemplate('¿Eliminar la unidad "{name}"? Esta acción no se puede deshacer.', { name: unit.name }),
    async () => {
      isProcessing.value = true;
      try {
        const res = await apiFetch(`/api/units/${unit.id}`, { method: "DELETE" });
        if (res.ok) {
          showToast(localize("Unidad eliminada"), "success");
          fetchUnits();
        } else {
          showToast(await readApiError(res), "error");
        }
      } catch (e) {
        showToast(localize("Error de red"), "error");
      } finally {
        isProcessing.value = false;
      }
    }
  );
};

onMounted(fetchUnits);
</script>
