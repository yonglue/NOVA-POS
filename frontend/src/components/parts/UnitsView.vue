<template>
  <div class="space-y-6 max-w-[96rem] mx-auto pb-24">
    <div class="flex flex-wrap items-center bg-surface p-4 rounded-xl border border-line shadow-xs">
      
      
      <div class="flex gap-2 items-center">
        <BaseInput v-model="newUnitName" :placeholder="$tv('Nueva unidad...')" class="w-72" @keyup.enter="handleCreate" />
        <AppButton variant="primary" write-action :loading="isProcessing" @click="handleCreate">{{ $tv('Agregar') }}</AppButton>
      </div>
    </div>

    <div class="bg-surface rounded-xl border border-line shadow-xs overflow-hidden">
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
      body: JSON.stringify({ name: newUnitName.value.trim() })
    });
    if (res.ok) {
      showToast(localize("Unidad creada"), "success");
      newUnitName.value = "";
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
      body: JSON.stringify({ name: editUnitName.value.trim() })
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
