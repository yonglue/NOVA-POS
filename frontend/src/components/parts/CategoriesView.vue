<template>
  <div class="w-full min-w-0" :class="embedded ? '' : 'space-y-5'">
    <!-- 顶部操作栏 -->
    <div
      class="flex flex-wrap items-center"
      :class="embedded ? 'border-b border-line px-4 py-3' : 'bg-surface p-4 rounded-xl border border-line shadow-xs'"
    >
      
      
      <!-- 新增分类 -->
      <div class="flex gap-2 items-center">
        <div class="w-72 shrink-0">
          <BaseInput v-model="newCategoryName" :placeholder="$tv('Nueva categoría...')" @keyup.enter="handleCreate" />
        </div>
        <AppButton variant="primary" write-action :loading="isProcessing" @click="handleCreate">{{ $tv('Agregar') }}</AppButton>
      </div>
    </div>

    <!-- 数据表格 -->
    <div :class="embedded ? '' : 'bg-surface rounded-xl border border-line shadow-xs overflow-hidden'">
      <BaseTable
        :columns="categoryColumns"
        :data="categories"
        embedded
        min-width="min-w-[720px]"
        :empty-text="$tv('No hay categorías registradas')"
        :empty-icon="Tags"
      >
        <template #cell-name="{ row: cat }">
          <template v-if="editingId === cat.id">
            <BaseInput
              v-model="editCategoryName"
              class="w-full max-w-xs"
              @keyup.enter="handleUpdate(cat.id)"
            />
</template>
          <template v-else>
            <span class="font-bold text-primary">{{ cat.name }}</span>
            <span
              v-if="cat.name === 'General'"
              class="ml-2 bg-surface-muted px-2 py-0.5 rounded-full text-[10px] font-bold text-secondary"
            >{{ $tv('Default') }}</span>
          </template>
        </template>

        <template #cell-product_count="{ row: cat }">
          <span
            class="inline-flex items-baseline gap-1.5 bg-surface-muted px-2 py-0.5 rounded-md font-mono text-xs font-bold text-secondary"
          >
            {{ cat.product_count ?? 0 }}
            <span class="font-normal text-muted">{{ $tv('items') }}</span>
          </span>
        </template>

        <template #cell-exchange_rate="{ row: cat }">
          <template v-if="editingId === cat.id">
            <BaseInput
              v-model="editCategoryRate"
              type="number"
              step="0.01"
              min="0"
              class="w-24"
              :placeholder="$tv('BCV')"
            />
          </template>
          <template v-else>
            <span class="font-mono text-xs font-bold text-secondary">{{ rateLabel(cat) }}</span>
          </template>
        </template>

        <template #cell-bs_rounding_step="{ row: cat }">
          <template v-if="editingId === cat.id">
            <BaseSelect
              :model-value="Number(editCategoryStep) || 0"
              size="sm"
              :options="BS_ROUNDING_OPTIONS"
              @update:model-value="editCategoryStep = $event"
            />
          </template>
          <template v-else>
            <span class="font-mono text-xs text-secondary">{{ stepLabel(cat) }}</span>
          </template>
        </template>

        <template #cell-actions="{ row: cat }">
          <div class="flex justify-end gap-1.5">
            <template v-if="editingId === cat.id">
              <AppButton size="xs" variant="success" write-action @click.stop="handleUpdate(cat.id)">
                {{ $tv('Guardar') }}
              </AppButton>
              <AppButton size="xs" variant="ghost" @click.stop="editingId = null">
                {{ $tv('Cancelar') }}
              </AppButton>
            </template>
            <template v-else-if="cat.name !== 'General'">
              <AppButton
                size="xs"
                variant="ghost"
                :icon="Edit3"
                icon-only
                :tooltip="$tv('Editar')"
                @click.stop="startEdit(cat)"
              />
              <AppButton
                size="xs"
                variant="danger-soft"
                :icon="Trash2"
                icon-only
                write-action
                :tooltip="$tv('Eliminar')"
                @click.stop="handleDelete(cat)"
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

import { Edit3, Trash2, Tags } from "lucide-vue-next";
import BaseInput from "../ui/BaseInput.vue";
import BaseTable from "../ui/BaseTable.vue";
import BaseSelect from "../ui/BaseSelect.vue";
import { BS_ROUNDING_OPTIONS } from "../../utils/bsPricing";
import ConfirmDialog from "../ConfirmDialog.vue"
import AppButton from "../ui/AppButton.vue";
import { apiFetch, readApiError } from "../../utils/api";
import { useNotifications } from "../../composables/useNotifications";

const { showToast } = useNotifications();

const categories = ref([]);
const newCategoryName = ref("");
const editingId = ref(null);
const editCategoryName = ref("");
const editCategoryRate = ref("");
const editCategoryStep = ref(0);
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

const categoryColumns = computed(() => [
  { key: "name", label: localizeTemplate("Nombre de Categoría") },
  {
    key: "product_count",
    label: localizeTemplate("Productos Registrados"),
    align: "center",
  },
  { key: "exchange_rate", label: localizeTemplate("Tasa Bs/USD"), align: "center" },
  { key: "bs_rounding_step", label: localizeTemplate("Redondeo Bs"), align: "center" },
  { stickyRight: true, key: "actions", label: localizeTemplate("Acciones"), align: "right" },
]);

const rateLabel = (cat) => {
  const rate = Number(cat.exchange_rate) || 0;
  return rate > 0 ? rate : localize("BCV");
};
const stepLabel = (cat) => {
  const step = Number(cat.bs_rounding_step) || 0;
  if (!(step > 0)) return localize("Al centavo");
  const found = BS_ROUNDING_OPTIONS.find((o) => Math.abs(o.value - step) < 1e-9);
  return found ? found.label : String(step);
};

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
      showToast(localize("Categoría creada"), "success");
      newCategoryName.value = "";
      fetchCategories();
    } else {
      showToast(await readApiError(res), "error");
    }
  } catch (e) {
    showToast(localize("Error de red"), "error");
  } finally {
    isProcessing.value = false;
  }
};

const startEdit = (cat) => {
  editingId.value = cat.id;
  editCategoryName.value = cat.name;
  const rate = Number(cat.exchange_rate) || 0;
  editCategoryRate.value = rate > 0 ? String(rate) : "";
  editCategoryStep.value = Number(cat.bs_rounding_step) || 0;
};

const handleUpdate = async (id) => {
  if (!editCategoryName.value.trim()) return;
  isProcessing.value = true;
  try {
    const res = await apiFetch(`/api/categories/${id}`, {
      method: "PUT",
      body: JSON.stringify({
        name: editCategoryName.value.trim(),
        exchange_rate: Number(editCategoryRate.value) || 0,
        bs_rounding_step: Number(editCategoryStep.value) || 0,
      })
    });
    if (res.ok) {
      showToast(localize("Categoría actualizada"), "success");
      editingId.value = null;
      fetchCategories();
    } else {
      showToast(await readApiError(res), "error");
    }
  } catch (e) {
    showToast(localize("Error de red"), "error");
  } finally {
    isProcessing.value = false;
  }
};

const handleDelete = (cat) => {
  askConfirm(
    localize("Eliminar categoría"),
    localizeTemplate('¿Eliminar la categoría "{name}"? Esta acción no se puede deshacer.', { name: cat.name }),
    async () => {
      isProcessing.value = true;
      try {
        const res = await apiFetch(`/api/categories/${cat.id}`, { method: "DELETE" });
        if (res.ok) {
          showToast(localize("Categoría eliminada"), "success");
          fetchCategories();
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

onMounted(fetchCategories);
</script>
