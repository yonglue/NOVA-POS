<template>
  <div class="space-y-6 max-w-[96rem] mx-auto pb-24">
    <div class="flex flex-wrap items-center justify-between gap-3 bg-surface p-4 rounded-xl border border-line shadow-xs">
      <h2 class="text-xl font-black text-primary flex items-center gap-2">
        <Ruler :size="20" class="text-accent" />
        Gestión de Unidades
      </h2>
      
      <div class="flex gap-2 items-center">
        <BaseInput v-model="newUnitName" placeholder="Nueva unidad..." class="w-64" @keyup.enter="handleCreate" />
        <button @click="handleCreate" :disabled="isProcessing" class="h-10 px-4 bg-accent hover:bg-accent-hover text-white rounded-xl font-bold transition-colors">
          Agregar
        </button>
      </div>
    </div>

    <div class="bg-surface rounded-xl border border-line shadow-xs overflow-hidden">
      <div class="overflow-x-auto">
        <table class="w-full text-left border-collapse min-w-[800px]">
          <thead>
            <tr class="bg-surface-raised border-b border-line text-xs font-bold text-muted uppercase tracking-wider">
              <th class="py-4 px-6">Nombre de Unidad</th>
              <th class="py-4 px-6 text-right">Acciones</th>
            </tr>
          </thead>
          <tbody class="divide-y divide-line text-sm">
            <tr v-for="unit in units" :key="unit.id" class="hover:bg-surface-raised transition-colors">
              <td class="py-4 px-6">
                <template v-if="editingId === unit.id">
                  <BaseInput v-model="editUnitName" @keyup.enter="handleUpdate(unit.id)" class="w-full max-w-xs" />
                </template>
                <template v-else>
                  <span class="font-bold text-primary text-base">{{ unit.name }}</span>
                </template>
              </td>
              <td class="py-4 px-6 text-right">
                <div class="flex justify-end gap-2">
                  <template v-if="editingId === unit.id">
                    <button @click="handleUpdate(unit.id)" class="px-3 py-1.5 text-xs text-emerald-700 bg-emerald-100 font-bold rounded-lg hover:bg-emerald-200 transition-colors">Guardar</button>
                    <button @click="editingId = null" class="px-3 py-1.5 text-xs text-muted bg-surface-muted font-bold rounded-lg hover:bg-slate-200 transition-colors">Cancelar</button>
                  </template>
                  <template v-else>
                    <button @click="startEdit(unit)" class="p-1.5 bg-blue-50 text-blue-600 rounded-lg hover:bg-blue-100 transition-colors" title="Editar">
                      <Edit3 :size="16" />
                    </button>
                    <button @click="handleDelete(unit)" class="p-1.5 bg-rose-50 text-rose-600 rounded-lg hover:bg-rose-100 transition-colors" title="Eliminar">
                      <Trash2 :size="16" />
                    </button>
                  </template>
                </div>
              </td>
            </tr>
            <tr v-if="units.length === 0">
              <td colspan="2" class="py-12 text-center text-muted">No hay unidades registradas</td>
            </tr>
          </tbody>
        </table>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, onMounted } from "vue";
import { Edit3, Trash2, Ruler } from "lucide-vue-next";
import BaseInput from "../ui/BaseInput.vue";
import { apiFetch, readApiError } from "../../utils/api";
import { useNotifications } from "../../composables/useNotifications";

const { showToast } = useNotifications();

const units = ref([]);
const newUnitName = ref("");
const editingId = ref(null);
const editUnitName = ref("");
const isProcessing = ref(false);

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
      showToast("Unidad creada", "success");
      newUnitName.value = "";
      fetchUnits();
    } else {
      showToast(await readApiError(res), "error");
    }
  } catch (e) {
    showToast("Error de red", "error");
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
      showToast("Unidad actualizada", "success");
      editingId.value = null;
      fetchUnits();
    } else {
      showToast(await readApiError(res), "error");
    }
  } catch (e) {
    showToast("Error de red", "error");
  } finally {
    isProcessing.value = false;
  }
};

const handleDelete = async (unit) => {
  if (!confirm(`¿Eliminar la unidad "${unit.name}"?`)) return;
  isProcessing.value = true;
  try {
    const res = await apiFetch(`/api/units/${unit.id}`, { method: "DELETE" });
    if (res.ok) {
      showToast("Unidad eliminada", "success");
      fetchUnits();
    } else {
      showToast(await readApiError(res), "error");
    }
  } catch (e) {
    showToast("Error de red", "error");
  } finally {
    isProcessing.value = false;
  }
};

onMounted(fetchUnits);
</script>
