<template>
  <div data-kb-ignore class="w-full min-w-0 space-y-6 relative">
    <!-- 二级 Tab：与全站二级导航共用 AppSegmented -->
    <div class="mb-6 flex flex-wrap items-center gap-3">
      <AppSegmented
        :model-value="activeTab"
        :items="adjustTabs"
        size="sm"
        :aria-label="$tv('Ajustes de precios')"
        @update:model-value="activeTab = $event"
      />
    </div>

    <p class="text-[11px] text-muted -mt-3 mb-3">
      {{ $tv('Los ajustes de precio solo modifican el precio de lista; mayorista y especial no se recalculan.') }}
    </p>

    <!-- ========================================== -->
    <!-- Tab 1: Excel 极速录入 -->
    <!-- ========================================== -->
    <div v-if="activeTab === 'seleccion'" class="space-y-4">
      <div class="bg-surface rounded-xl border border-line shadow-xs overflow-visible">
        <table class="w-full text-left border-collapse">
          <thead>
            <tr class="text-xs text-muted uppercase">
              <th class=" px-4 w-12 text-center">#</th>
              <th class=" px-4 w-56">{{ $tv('Código') }}</th>
              <th class=" px-4">{{ $tv('Producto') }}</th>
              <th class=" px-4 text-right w-32">{{ $tv('Precio de lista actual') }}</th>
              <th class=" px-4 text-right w-28">{{ $tv('% Ajuste') }}</th>
              <th class=" px-4 text-right w-40 text-accent">{{ $tv('Nuevo precio de lista') }}</th>
            </tr>
          </thead>
          <tbody class="divide-y divide-line text-sm">
            <tr v-for="(row, index) in rows" :key="index" :class="index === activeRowIndex ? 'bg-accent/5' : ''">
              <td class=" px-4 text-center font-mono text-muted">{{ index + 1 }}</td>
              
              <!-- OEM 输入框（带下拉预览） -->
              <td class=" px-2 relative">
                <input
                  :ref="el => setOemRef(el, index)"
                  v-model="row.oemQuery"
                  @input="handleInput(index)"
                  @keydown="handleOemKeydown($event, index)"
                  @focus="handleFocus(index)"
                  type="text"
                  :placeholder="$tv('Buscar código...')"
                  class="w-full h-8 bg-transparent border-none outline-none focus:ring-0 text-sm font-mono font-bold text-primary placeholder-muted placeholder:font-normal"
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
                      <span class="text-accent font-mono">${{ formatMoney(item.price, { withSymbol: false }) }}</span>
                    </li>
                  </ul>
                </div>
              </td>
              
              <td class=" px-4 text-secondary truncate max-w-[200px]">
                <span v-if="row.part">{{ row.part.name }}</span>
                <span v-else class="text-muted italic text-xs">{{ $tv('Esperando...') }}</span>
              </td>
              
              <td class=" px-4 text-right font-mono text-muted">
                <span v-if="row.part">${{ formatMoney(row.part.price, { withSymbol: false }) }}</span>
                <span v-else>-</span>
              </td>

              <td class=" px-2">
                <div class="relative">
                  <input
                    v-model.number="row.percent"
                    type="number"
                    step="0.1"
                    placeholder="0"
                    :disabled="!row.part"
                    class="h-8 w-full appearance-none border-none bg-transparent pr-5 text-right font-mono text-sm font-bold text-accent outline-none placeholder:font-normal placeholder:text-muted focus:ring-0 disabled:opacity-40 [&::-webkit-inner-spin-button]:appearance-none [&::-webkit-outer-spin-button]:appearance-none"
                    @input="applyRowPercent(row)"
                  />
                  <span class="pointer-events-none absolute right-0 top-1/2 -translate-y-1/2 text-[11px] font-bold text-muted">%</span>
                </div>
              </td>

              <td class=" px-2">
                <input
                  :ref="el => setPriceRef(el, index)"
                  v-model.number="row.newPrice"
                  @keydown="handlePriceKeydown($event, index)"
                  @focus="handleFocus(index)"
                  type="number"
                  placeholder="0.00"
                  class="w-full h-8 bg-transparent border-none outline-none focus:ring-0 text-right text-sm font-mono font-bold text-success placeholder-muted placeholder:font-normal"
                  :disabled="!row.part"
                />
              </td>
            </tr>
          </tbody>
        </table>
      </div>

      <div class="flex justify-end mt-4">
        <AppButton variant="primary" size="lg" write-action :loading="isProcessing" :disabled="validRowCount === 0" @click="askConfirm('seleccion')">
          {{ isProcessing ? $tv('Aplicando...') : localizeTemplate('Confirmar y Aplicar Precios ({count})', { count: validRowCount }) }}
        </AppButton>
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
              <th class=" px-4 w-12 text-center">#</th>
              <th class=" px-4 w-64">{{ $tv('Categoría') }}</th>
              <th class=" px-4 w-48">{{ $tv('Tipo de Ajuste') }}</th>
              <th class=" px-4 w-40 text-accent">{{ $tv('Valor') }}</th>
              <th class=" px-4 text-center">{{ $tv('Afectados') }}</th>
            </tr>
          </thead>
          <tbody class="divide-y divide-line text-sm">
            <tr class="hover:bg-surface-raised/50 transition-colors h-16">
              <td class=" px-4 text-center font-mono text-muted">1</td>
              
              <td class=" px-2">
                <select v-model="masivoForm.category" class="w-full h-8 bg-transparent border-none outline-none focus:ring-0 text-sm font-bold text-primary">
                  <option v-for="opt in categoryOptions" :key="opt.value" :value="opt.value">{{ opt.label }}</option>
                </select>
              </td>
              
              <td class=" px-2">
                <select v-model="masivoForm.type" class="w-full h-8 bg-transparent border-none outline-none focus:ring-0 text-sm font-bold text-secondary">
                  <option value="percent">{{ $tv('% Porcentaje') }}</option>
                  <option value="fixed">{{ $tv('$ Monto Fijo') }}</option>
                </select>
              </td>
              
              <td class=" px-2">
                <input
                  v-model.number="masivoForm.value"
                  type="number"
                  placeholder="0"
                  class="w-full h-8 bg-transparent border-none outline-none focus:ring-0 text-right text-sm font-mono font-bold text-success placeholder-muted placeholder:font-normal"
                  style="-moz-appearance: textfield;"
                  @keydown.enter.prevent="askConfirm('masivo')"
                />
              </td>
              
              <td class=" px-4 text-center font-mono font-bold text-primary">
                {{ masivoAffectedCount }} items
              </td>
            </tr>
          </tbody>
        </table>
      </div>

      <div class="flex justify-end mt-4">
        <AppButton variant="primary" size="lg" write-action :loading="isProcessing" :disabled="masivoAffectedCount === 0 || masivoForm.value === 0" @click="askConfirm('masivo')">
          {{ isProcessing ? $tv('Aplicando...') : $tv('Aplicar a toda la Categoría') + ' (' + masivoAffectedCount + ')' }}
        </AppButton>
      </div>
    </div>

    <!-- 确认弹窗 -->
    <ConfirmDialog
      write-action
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
import AppButton from "../ui/AppButton.vue";
import AppSegmented from "../ui/AppSegmented.vue";
import { ref, computed, onMounted, nextTick } from "vue";
import BaseLabel from "../ui/BaseLabel.vue";
import BaseSelect from "../ui/BaseSelect.vue";
import BaseInput from "../ui/BaseInput.vue";
import ConfirmDialog from "../ConfirmDialog.vue";
import BaseModal from "../ui/BaseModal.vue";
import { apiFetch, readApiError } from "../../utils/api";
import { formatMoney } from "../../utils/money";
import { filterBySmartSearch, PRODUCT_SEARCH_FIELDS } from "../../utils/searchUtils";
import { List, Settings } from "lucide-vue-next";
import { useNotifications } from "../../composables/useNotifications";
import { localize, localizeTemplate } from "../../composables/useI18n";

const props = defineProps({
  partsList: { type: Array, default: () => [] },
});

const { showToast } = useNotifications();

const activeTab = ref("seleccion");
const adjustTabs = computed(() => [
  { value: "seleccion", label: localize("Modificar Selección"), icon: List },
  { value: "masivo", label: localize("Aplicar Ajuste Masivo"), icon: Settings },
]);

const isProcessing = ref(false);


const MAX_ROWS = 12;
const activeRowIndex = ref(0);
const activeDropdownIndex = ref(-1);

const initRows = () => {
  const arr = [];
  for (let i = 0; i < MAX_ROWS; i++) {
    arr.push({ oemQuery: "", part: null, newPrice: null, percent: null, searchResults: [], highlightedIndex: 0 });
  }
  return arr;
};
const rows = ref(initRows());

const oemRefs = ref([]);
const priceRefs = ref([]);

const setOemRef = (el, index) => { if (el) oemRefs.value[index] = el; };
const setPriceRef = (el, index) => { if (el) priceRefs.value[index] = el; };

const applyRowPercent = (row) => {
  if (!row.part || row.percent === "" || row.percent === null) return;
  const pct = Number(row.percent);
  if (!Number.isFinite(pct)) return;
  row.newPrice = Math.round((Number(row.part.price) || 0) * (1 + pct / 100) * 100) / 100;
};

const handleInput = (index) => {
  activeDropdownIndex.value = index;
  rows.value[index].highlightedIndex = 0;
  
  const q = rows.value[index].oemQuery.trim().toLowerCase();
  if (!q) {
    rows.value[index].searchResults = [];
    return;
  }
  
  rows.value[index].searchResults = filterBySmartSearch(
    props.partsList,
    q,
    PRODUCT_SEARCH_FIELDS,
    5,
  );
};

const handleFocus = (index) => {
  activeRowIndex.value = index;
};

const selectPart = (index, part) => {
  const isDuplicate = rows.value.some((r, i) => i !== index && r.part?.id === part.id);
  if (isDuplicate) {
    showToast(localize("Este producto ya está en la lista"), "warning");
    return;
  }
  rows.value[index].part = part;
  rows.value[index].oemQuery = part.oem;
  rows.value[index].percent = null;
  rows.value[index].newPrice = null;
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
  return [{ label: localize("Todas las Categorías"), value: "ALL" }, ...cats.map(c => ({ label: c, value: c }))];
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

    const res = await apiFetch("/api/products/batch-price", {
      method: "POST",
      body: JSON.stringify(payload)
    });

    if (res.ok) {
      const data = await res.json();
      showToast(localizeTemplate("Ajuste aplicado a {n} productos", { n: data.updated }), "success");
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
    showToast(localize("Error de red"), "error");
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
