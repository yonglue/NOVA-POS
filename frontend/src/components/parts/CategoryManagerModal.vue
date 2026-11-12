<template>
  <BaseModal
    :visible="visible"
    title="Gestionar Categorías (Departamentos)"
    size="md"
    @close="$emit('close')"
  >
    <div class="p-6 space-y-4">
      <!-- 新增区域 -->
      <div class="flex gap-2 items-end">
        <div class="flex-1">
          <BaseLabel>Nueva Categoría</BaseLabel>
          <BaseInput v-model="newCategoryName" placeholder="Ej: Bebidas, Ferretería..." @keyup.enter="handleCreate" />
        </div>
        <button @click="handleCreate" :disabled="isProcessing" class="h-10 px-4 bg-accent hover:bg-accent-hover text-white rounded-xl font-bold transition-colors">
          Agregar
        </button>
      </div>

      <!-- 列表区域 -->
      <div class="border border-line rounded-xl overflow-hidden mt-4">
        <table class="w-full text-left">
          <thead>
            <tr class="bg-surface-raised border-b border-line text-xs font-bold text-muted uppercase">
              <th class="py-3 px-4">Nombre</th>
              <th class="py-3 px-4 text-center">Productos</th>
              <th class="py-3 px-4 text-right">Acciones</th>
            </tr>
          </thead>
          <tbody class="divide-y divide-line">
            <tr v-for="cat in categories" :key="cat.id" class="hover:bg-surface-raised transition-colors">
              <td class="py-3 px-4">
                <template v-if="editingId === cat.id">
                  <BaseInput v-model="editCategoryName" @keyup.enter="handleUpdate(cat.id)" />
                </template>
                <template v-else>
                  <span class="font-bold text-primary">{{ cat.name }}</span>
                  <span v-if="cat.name === 'General'" class="ml-2 text-[10px] bg-slate-200 text-slate-600 px-2 py-0.5 rounded-full">Default</span>
                </template>
              </td>
              <td class="py-3 px-4 text-center font-mono font-bold text-secondary">
                {{ cat.product_count }}
              </td>
              <td class="py-3 px-4 text-right">
                <div class="flex justify-end gap-2">
                  <template v-if="editingId === cat.id">
                    <button @click="handleUpdate(cat.id)" class="text-xs text-emerald-600 font-bold hover:underline">Guardar</button>
                    <button @click="editingId = null" class="text-xs text-muted font-bold hover:underline">Cancelar</button>
                  </template>
                  <template v-else>
                    <button v-if="cat.name !== 'General'" @click="startEdit(cat)" class="p-1.5 bg-blue-50 text-blue-600 rounded-lg hover:bg-blue-100">
                      <Edit3 :size="14" />
                    </button>
                    <button v-if="cat.name !== 'General'" @click="handleDelete(cat)" class="p-1.5 bg-rose-50 text-rose-600 rounded-lg hover:bg-rose-100">
                      <Trash2 :size="14" />
                    </button>
                  </template>
                </div>
              </td>
            </tr>
          </tbody>
        </table>
      </div>
    </div>
  </BaseModal>
</template>

<script setup>
import { ref, onMounted } from "vue";
import { Edit3, Trash2 } from "lucide-vue-next";
import BaseModal from "../ui/BaseModal.vue";
import BaseInput from "../ui/BaseInput.vue";
import BaseLabel from "../ui/BaseLabel.vue";
import { apiFetch, readApiError } from "../../utils/api";
import { useNotifications } from "../../composables/useNotifications";

const props = defineProps({
  visible: Boolean
});
const emit = defineEmits(["close", "refresh"]);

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
      emit("refresh"); // 通知父组件刷新商品列表（因为分类名字变了）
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
  if (!confirm(`¿Eliminar la categoría "${cat.name}"?`)) return;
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
