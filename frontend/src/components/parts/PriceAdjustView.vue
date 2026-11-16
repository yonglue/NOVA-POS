<template>
  <div class="space-y-6 max-w-[96rem] mx-auto pb-24 relative">
    <!-- 二级 Tab 切换 -->
    <div class="mb-6 flex items-center gap-3">
      <button @click="activeTab = 'seleccion'" :class="tabClass('seleccion')" class="flex items-center gap-2 px-4 py-2 border rounded-lg font-bold text-sm transition-all">
        <List :size="16" />{{ $tv('Modificar Selección') }}
      </button>
      <button @click="activeTab = 'masivo'" :class="tabClass('masivo')" class="flex items-center gap-2 px-4 py-2 border rounded-lg font-bold text-sm transition-all">
        <Settings :size="16" />{{ $tv('Aplicar Ajuste Masivo') }}
      </button>
    </div>

    <!-- ========================================== -->
    <!-- Tab 1: Excel 极速录入 -->
    <!-- ========================================== -->
    <div v-if="activeTab === 'seleccion'" class="space-y-4">
      <div class="bg-surface rounded-xl border border-line shadow-xs overflow-visible">
        <table class="w-full text-left border-collapse">
          <thead>
            <tr class="text-xs text-muted uppercase">
              <th class="py-3 px-4 w-12 text-center border-r border-line">#</th>
              <th class="py-3 px-4 border-r border-line w-56">OEM</th>
              <th class="py-3 px-4 border-r border-line">{{ $tv('Producto') }}</th>
              <th class="py-3 px-4 text-right border-r border-line w-32">{{ $tv('Precio Actual') }}</th>
              <th class="py-3 px-4 text-right w-40 text-accent">{{ $tv('Nuevo Precio') }}</th>
            </tr>
          </thead>
          <tbody class="divide-y divide-line text-sm">
            <tr v-for="(row, index) in rows" :key="index" :class="index === activeRowIndex ? 'bg-accent/5' : ''">
              <td class="py-1 px-4 text-center font-mono text-muted border-r border-line">{{ index + 1 }}</td>
              
              <!-- OEM 输入框（带下拉预览） -->
              <td class="py-1 px-2 border-r border-line relative">
                <input
                  :ref="el => setOemRef(el, index)"
                  v-model="row.oemQuery"
                  @input="handleInput(index)"
                  @keydown="handleOemKeydown($event, index)"
                  @focus="handleFocus(index)"
                  type="text"
                  :placeholder="$tv('Buscar OEM...')"
                  class="w-full h-10 bg-transparent border-none outline-none focus:ring-0 text-sm font-mono font-bold text-primary placeholder-slate-300"
                />
                
                <div v-if="activeDropdownIndex === index && row.searchResults.length > 0" class="absolute z-50 left-0 right-0 mt-1 bg-surface border border-line rounded-lg shadow-xl overflow-hidden" style="top: 100%;">
                  <ul class="max-h-[200px] overflow-y-auto">
                    <li 
                      v-for="(item, i) in row.searchResults" 
                      :key="item.id"
                      @mousedown.prevent="selectPart(index, item)"
                      :class="['px-3 py-2 cursor-pointer border-b border-line last:border-0 text-xs flex justify-between', row.highlightedIndex === i ? 'bg-accent/10' : 'hover:bg-surface-raised']"
                    >
                      <div>
                        <span class="font-bold text-primary block truncate max-w-[150px]">{{ item.name }}</span>
                        <span class="font-mono text-[10px] text-muted">{{ item.oem }}</span>
                      </div>
                      <span class="text-accent font-mono">${{ Number(item.price).toFixed(2) }}</span>
                    </li>
                  </ul>
                </div>
              </td>
              
              <td class="py-1 px-4 border-r border-line text-secondary truncate max-w-[200px]">
                <span v-if="row.part">{{ row.part.name }}</span>
                <span v-else class="text-slate-300 italic text-xs">{{ $tv('Esperando...') }}</span>
              </td>
              
              <td class="py-1 px-4 text-right font-mono text-muted border-r border-line">
                <span v-if="row.part">${{ Number(row.part.price).toFixed(2) }}</span>
                <span v-else>-</span>
              </td>
              
              <td class="py-1 px-2">
                <input
                  :ref="el => setPriceRef(el, index)"
                  v-model.number="row.newPrice"
                  @keydown="handlePriceKeydown($event, index)"
                  @focus="handleFocus(index)"
                  type="number"
                  placeholder="0.00"
                  class="w-full h-10 bg-transparent border-none outline-none focus:ring-0 text-right text-sm font-mono font-bold text-emerald-600 placeholder-slate-300"
                  :disabled="!row.part"
                />
              </td>
            </tr>
          </tbody>
        </table>
      </div>

      <div class="flex justify-end mt-4">
        <button @click="askConfirm('seleccion')" :disabled="validRowCount === 0 || isProcessing" class="px-8 py-3 bg-accent hover:bg-accent-hover text-white rounded-xl font-bold text-sm shadow-sm transition-all disabled:opacity-50">
          {{ isProcessing ? $tv('Aplicando...') : localizeTemplate('Confirmar y Aplicar Precios ({count})', { count: validRowCount }) }}
        </button>
      </div>
    </div>

    <!-- ========================================== -->
    <!-- Tab 2: 批量分类调价 -->
    <!-- ========================================== -->
    <div v-if="activeTab === 'masivo'" class="space-y-4">
      <div class="bg-surface rounded-xl border border-line shadow-xs overflow-visible">
        <table class="w-full text-left border-collapse">
          <thead>
            <tr class="bg-surface-raised text-xs text-muted uppercase">
              <th class="py-3 px-4 w-12 text-center border-r border-line">#</th>
              <th class="py-3 px-4 border-r border-line w-64">Categoría</th>
              <th class="py-3 px-4 border-r border-line w-48">{{ $tv('Tipo de Ajuste') }}</th>
              <th class="py-3 px-4 border-r border-line w-40 text-accent">{{ $tv('Valor') }}</th>
              <th class="py-3 px-4 text-center">{{ $tv('Afectados') }}</th>
            </tr>
          </thead>
          <tbody class="divide-y divide-line text-sm">
            <tr class="hover:bg-surface-raised/50 transition-colors h-16">
              <td class="py-2 px-4 text-center font-mono text-muted border-r border-line">1</td>
              
              <td class="py-1 px-2 border-r border-line">
                <select v-model="masivoForm.category" class="w-full h-10 bg-transparent border-none outline-none focus:ring-0 text-sm font-bold text-primary">
                  <option v-for="opt in categoryOptions" :key="opt.value" :value="opt.value">{{ opt.label }}</option>
                </select>
              </td>
              
              <td class="py-1 px-2 border-r border-line">
                <select v-model="masivoForm.type" class="w-full h-10 bg-transparent border-none outline-none focus:ring-0 text-sm font-bold text-secondary">
                  <option value="percent">% Porcentaje</option>
                  <option value="fixed">$ Monto Fijo</option>
                </select>
              </td>
              
              <td class="py-1 px-2 border-r border-line">
                <input
                  v-model.number="masivoForm.value"
                  type="number"
                  placeholder="0"
                  class="w-full h-10 bg-transparent border-none outline-none focus:ring-0 text-right text-sm font-mono font-bold text-emerald-600 placeholder-slate-300"
                  style="-moz-appearance: textfield;"
                  @keydown.enter.prevent="askConfirm('masivo')"
                />
              </td>
              
              <td class="py-2 px-4 text-center font-mono font-bold text-primary">
                {{ masivoAffectedCount }} items
              </td>
            </tr>
          </tbody>
        </table>
      </div>

      <div class="flex justify-end mt-4">
        <button @click="askConfirm('masivo')" :disabled="masivoAffectedCount === 0 || masivoForm.value === 0 || isProcessing" class="px-8 py-3 bg-accent hover:bg-accent-hover text-white rounded-xl font-bold text-sm shadow-sm transition-all disabled:opacity-50">
          {{ isProcessing ? 'Aplicando...' : 'Aplicar a toda la Categoría (' + masivoAffectedCount + ')' }}
        </button>
      </div>
    </div>

    <!-- 确认弹窗 -->
    <ConfirmDialog
      :visible="confirmVisible"
      :title="$tv('Confirmar Ajuste de Precios')"
      :message="confirmMessage"
      :cancel-text="$tv('Cancelar')"
      :confirm-text="$tv('Aplicar')"
      :is-danger="true"
      @cancel="confirmVisible = false"
      @confirm="executeAdjustment"
    />
  </div>
</template>

<script setup>
import { ref, computed, onMounted, nextTick } from "vue";
import BaseLabel from "../ui/BaseLabel.vue";
import BaseSelect from "../ui/BaseSelect.vue";
import BaseInput from "../ui/BaseInput.vue";
import ConfirmDialog from "../ConfirmDialog.vue";
import BaseModal from "../ui/BaseModal.vue";
import { apiFetch, readApiError } from "../../utils/api";
import { List, Settings } from "lucide-vue-next";
import { useNotifications } from "../../composables/useNotifications";
import { localizeTemplate } from "../../composables/useI18n";

const props = defineProps({
  partsList: { type: Array, default: () => [] },
});

const { showToast } = useNotifications();

const activeTab = ref("seleccion");
const tabClass = (tab) => [
  'flex items-center gap-2 px-4 py-2 border rounded-lg font-bold text-sm transition-all cursor-pointer',
  activeTab.value === tab
    ? 'border-accent text-accent bg-accent/5 shadow-sm'
    : 'border-transparent text-muted hover:text-primary hover:bg-surface-raised'
];

const isProcessing = ref(false);


const MAX_ROWS = 12;
const activeRowIndex = ref(0);
const activeDropdownIndex = ref(-1);

const initRows = () => {
  const arr = [];
  for (let i = 0; i < MAX_ROWS; i++) {
    arr.push({ oemQuery: "", part: null, newPrice: null, searchResults: [], highlightedIndex: 0 });
  }
  return arr;
};
const rows = ref(initRows());

const oemRefs = ref([]);
const priceRefs = ref([]);

const setOemRef = (el, index) => { if (el) oemRefs.value[index] = el; };
const setPriceRef = (el, index) => { if (el) priceRefs.value[index] = el; };

const handleInput = (index) => {
  activeDropdownIndex.value = index;
  rows.value[index].highlightedIndex = 0;
  
  const q = rows.value[index].oemQuery.trim().toLowerCase();
  if (!q) {
    rows.value[index].searchResults = [];
    return;
  }
  
  rows.value[index].searchResults = props.partsList.filter(p => 
    (p.oem && p.oem.toLowerCase().includes(q)) || 
    (p.name && p.name.toLowerCase().includes(q))
  ).slice(0, 5);
};

const handleFocus = (index) => {
  activeRowIndex.value = index;
};

const selectPart = (index, part) => {
  const isDuplicate = rows.value.some((r, i) => i !== index && r.part?.id === part.id);
  if (isDuplicate) {
    showToast("Este producto ya está en la lista", "warning");
    return;
  }
  rows.value[index].part = part;
  rows.value[index].oemQuery = part.oem;
  rows.value[index].searchResults = [];
  activeDropdownIndex.value = -1;
  
  nextTick(() => {
    priceRefs.value[index]?.focus();
    priceRefs.value[index]?.select();
  });
};

const handleOemKeydown = (e, index) => {
  const hasResults = rows.value[index].searchResults.length > 0;
  const isDropdownOpen = activeDropdownIndex.value === index;

  if (e.key === "Enter") {
    e.preventDefault();
    if (isDropdownOpen && hasResults) {
      selectPart(index, rows.value[index].searchResults[rows.value[index].highlightedIndex]);
    } else if (rows.value[index].part) {
      priceRefs.value[index]?.focus();
      priceRefs.value[index]?.select();
    }
  } else if (e.key === "ArrowDown") {
    if (isDropdownOpen && hasResults) {
      e.preventDefault();
      if (rows.value[index].highlightedIndex < rows.value[index].searchResults.length - 1) rows.value[index].highlightedIndex++;
    } else {
      e.preventDefault();
      if (index < MAX_ROWS - 1) oemRefs.value[index + 1]?.focus();
    }
  } else if (e.key === "ArrowUp") {
    if (isDropdownOpen && hasResults) {
      e.preventDefault();
      if (rows.value[index].highlightedIndex > 0) rows.value[index].highlightedIndex--;
    } else {
      e.preventDefault();
      if (index > 0) oemRefs.value[index - 1]?.focus();
    }
  } else if (e.key === "ArrowRight") {
    e.preventDefault();
    if (rows.value[index].part) {
      priceRefs.value[index]?.focus();
      priceRefs.value[index]?.select();
    }
  } else if (e.key === "Escape") {
    activeDropdownIndex.value = -1;
  }
};

const handlePriceKeydown = (e, index) => {
  if (["ArrowUp", "ArrowDown"].includes(e.key)) {
    e.preventDefault();
    if (e.key === "ArrowUp" && index > 0) {
      priceRefs.value[index - 1]?.focus();
      priceRefs.value[index - 1]?.select();
    } else if (e.key === "ArrowDown" && index < MAX_ROWS - 1) {
      priceRefs.value[index + 1]?.focus();
      priceRefs.value[index + 1]?.select();
    }
  } else if (e.key === "ArrowLeft") {
    e.preventDefault();
    oemRefs.value[index]?.focus();
    oemRefs.value[index]?.select();
  } else if (e.key === "Enter") {
    e.preventDefault();
    // 回车自动跳下一行 OEM
    if (index < MAX_ROWS - 1) oemRefs.value[index + 1]?.focus();
  }
};

const validRowCount = computed(() => {
  return rows.value.filter(r => r.part && r.newPrice !== null && r.newPrice !== "" && Number(r.newPrice) >= 0).length;
});

const masivoForm = ref({ category: "ALL", type: "percent", value: 0 });
const categoryOptions = computed(() => {
  const cats = Array.from(new Set(props.partsList.map(p => p.category || "General")));
  return [{ label: "Todas las Categorías", value: "ALL" }, ...cats.map(c => ({ label: c, value: c }))];
});

const masivoAffectedCount = computed(() => {
  if (masivoForm.value.category === "ALL") return props.partsList.length;
  return props.partsList.filter(p => (p.category || "General") === masivoForm.value.category).length;
});

const getAdjustmentText = (formObj) => {
  if (formObj.value === 0) return "";
  return formObj.type === "percent" ? `${formObj.value > 0 ? '+' : ''}${formObj.value}%` : `${formObj.value > 0 ? '+' : ''}$${formObj.value}`;
};

const confirmVisible = ref(false);
const confirmMode = ref("");
const confirmMessage = computed(() => {
  if (confirmMode.value === "masivo") {
    return `¿Está seguro de aplicar un ajuste de ${getAdjustmentText(masivoForm.value)} a los ${masivoAffectedCount.value} productos de la categoría "${masivoForm.value.category}"?`;
  } else {
    return `¿Está seguro de guardar los nuevos precios para los ${validRowCount.value} productos seleccionados?`;
  }
});

const askConfirm = (mode) => {
  confirmMode.value = mode;
  confirmVisible.value = true;
};


const executeAdjustment = async () => {
  confirmVisible.value = false;
  isProcessing.value = true;
  const mode = confirmMode.value;
  
  try {
    let payload = {};
    if (mode === "masivo") {
      payload = { category: masivoForm.value.category, type: masivoForm.value.type, value: masivoForm.value.value };
    } else {
      const finalCustomPrices = {};
      rows.value.forEach(row => {
        if (row.part && row.newPrice !== null && row.newPrice !== "") {
          finalCustomPrices[row.part.id] = row.newPrice;
        }
      });
      payload = { custom_prices: finalCustomPrices, type: "custom", value: 0 };
    }

    const res = await apiFetch("/api/parts/batch-price", {
      method: "POST",
      body: JSON.stringify(payload)
    });

    if (res.ok) {
      const data = await res.json();
      showToast(`Ajuste aplicado a ${data.updated} productos`, "success");
      if (mode === "masivo") {
        masivoForm.value.value = 0;
      } else {
        rows.value = initRows();
        activeRowIndex.value = 0;
        activeDropdownIndex.value = -1;
        nextTick(() => oemRefs.value[0]?.focus());
      }
        } else {
      showToast(await readApiError(res), "error");
    }
  } catch (e) {
    showToast("Error de red", "error");
  } finally {
    isProcessing.value = false;
  }
};

onMounted(() => {
  nextTick(() => oemRefs.value[0]?.focus());
});
</script>
<style scoped>
input[type="number"]::-webkit-inner-spin-button,
input[type="number"]::-webkit-outer-spin-button {
  -webkit-appearance: none;
  margin: 0;
}
input[type="number"] {
  -moz-appearance: textfield;
}
</style>
