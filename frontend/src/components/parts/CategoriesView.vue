<template>
  <div class="space-y-6 max-w-[96rem] mx-auto pb-24">
    <!-- 顶部操作栏 -->
    <div class="flex flex-wrap items-center bg-surface p-4 rounded-xl border border-line shadow-xs">
      
      
      <!-- 新增分类 -->
      <div class="flex gap-2 items-center">
        <BaseInput v-model="newCategoryName" :placeholder="$tv('Nueva categoría...')" class="w-72" @keyup.enter="handleCreate" />
        <button @click="handleCreate" :disabled="isProcessing" class="h-10 px-5 bg-accent hover:bg-accent-hover text-white rounded-xl font-bold transition-colors whitespace-nowrap shrink-0">{{ $tv('Agregar') }}</button>
      </div>
    </div>

    <!-- 数据表格 -->
    <div class="bg-surface rounded-xl border border-line shadow-xs overflow-hidden">
      <div class="overflow-x-auto">
        <table class="w-full text-left border-collapse min-w-[800px]">
          <thead>
            <tr class="bg-surface-raised border-b border-line text-xs font-bold text-muted uppercase tracking-wider">
              <th class="py-4 px-6">{{ $tv('Nombre de Categoría') }}</th>
              <th class="py-4 px-6 text-center">{{ $tv('Productos Registrados') }}</th>
              <th class="py-4 px-6 text-right">{{ $tv('Acciones') }}</th>
            </tr>
          </thead>
          <tbody class="divide-y divide-line text-sm">
            <tr v-for="cat in categories" :key="cat.id" class="hover:bg-surface-raised transition-colors">
              <td class="py-4 px-6">
                <template v-if="editingId === cat.id">
                  <BaseInput v-model="editCategoryName" @keyup.enter="handleUpdate(cat.id)" class="w-full max-w-xs" />
                </template>
                <template v-else>
                  <span class="font-bold text-primary text-base">{{ cat.name }}</span>
                  <span v-if="cat.name === 'General'" class="ml-2 text-[10px] bg-slate-200 text-slate-600 px-2 py-0.5 rounded-full font-bold">{{ $tv('Default') }}</span>
                </template>
              </td>
              <td class="py-4 px-6 text-center">
                <span class="inline-flex items-center gap-1.5 px-3 py-1 bg-slate-100 text-slate-700 rounded-lg font-mono font-bold">
                  {{ cat.product_count }} <span class="text-xs font-normal">{{ $tv('items') }}</span>
                </span>
              </td>
              <td class="py-4 px-6 text-right">
                <div class="flex justify-end gap-2">
                  <template v-if="editingId === cat.id">
                    <button @click="handleUpdate(cat.id)" class="px-3 py-1.5 text-xs text-emerald-700 bg-emerald-100 font-bold rounded-lg hover:bg-emerald-200 transition-colors">Guardar</button>
                    <button @click="editingId = null" class="px-3 py-1.5 text-xs text-muted bg-surface-muted font-bold rounded-lg hover:bg-slate-200 transition-colors">Cancelar</button>
                  </template>
                  <template v-else>
                    <button v-if="cat.name !== 'General'" @click="startEdit(cat)" class="p-1.5 bg-blue-50 text-blue-600 rounded-lg hover:bg-blue-100 transition-colors" title="Editar">
                      <Edit3 :size="16" />
                    </button>
                    <button v-if="cat.name !== 'General'" @click="handleDelete(cat)" class="p-1.5 bg-rose-50 text-rose-600 rounded-lg hover:bg-rose-100 transition-colors" title="Eliminar">
                      <Trash2 :size="16" />
                    </button>
                  </template>
                </div>
              </td>
            </tr>
            <tr v-if="categories.length === 0">
              <td colspan="3" class="py-12 text-center text-muted">{{ $tv('No hay categorías registradas') }}</td>
            </tr>
          </tbody>
        </table>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, onMounted } from "vue";
import { localizeTemplate } from "../../composables/useI18n";

import { Edit3, Trash2, Tags } from "lucide-vue-next";
import BaseInput from "../ui/BaseInput.vue";
import { apiFetch, readApiError } from "../../utils/api";
import { useNotifications } from "../../composables/useNotifications";

const { showToast } = useNotifications();

const categories = ref([]);
const newCategoryName = ref("");
const editingId = ref(null);
const editCategoryName = ref("");
const isProcessing = ref(false);

const fetchCategories = async () => {
  try {
    const res = await apiFetch("/api/categories");
    if (res.ok) {
      categories.value = await res.json();
    }
  } catch (e) {
    console.error(e);
  }
};

const handleCreate = async () => {
  if (!newCategoryName.value.trim()) return;
  isProcessing.value = true;
  try {
    const res = await apiFetch("/api/categories", {
      method: "POST",
      body: JSON.stringify({ name: newCategoryName.value.trim() })
    });
    if (res.ok) {
      showToast("Categoría creada", "success");
      newCategoryName.value = "";
      fetchCategories();
    } else {
      showToast(await readApiError(res), "error");
    }
  } catch (e) {
    showToast("Error de red", "error");
  } finally {
    isProcessing.value = false;
  }
};

const startEdit = (cat) => {
  editingId.value = cat.id;
  editCategoryName.value = cat.name;
};

const handleUpdate = async (id) => {
  if (!editCategoryName.value.trim()) return;
  isProcessing.value = true;
  try {
    const res = await apiFetch(`/api/categories/${id}`, {
      method: "PUT",
      body: JSON.stringify({ name: editCategoryName.value.trim() })
    });
    if (res.ok) {
      showToast("Categoría actualizada", "success");
      editingId.value = null;
      fetchCategories();
    } else {
      showToast(await readApiError(res), "error");
    }
  } catch (e) {
    showToast("Error de red", "error");
  } finally {
    isProcessing.value = false;
  }
};

const handleDelete = async (cat) => {
  if (!confirm(localizeTemplate('¿Eliminar la categoría "{name}"?', { name: cat.name }))) return;
  isProcessing.value = true;
  try {
    const res = await apiFetch(`/api/categories/${cat.id}`, { method: "DELETE" });
    if (res.ok) {
      showToast("Categoría eliminada", "success");
      fetchCategories();
    } else {
      showToast(await readApiError(res), "error");
    }
  } catch (e) {
    showToast("Error de red", "error");
  } finally {
    isProcessing.value = false;
  }
};

onMounted(fetchCategories);
</script>
